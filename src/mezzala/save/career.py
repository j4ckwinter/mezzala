import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import fmsave

from mezzala.core.budget import MoneyNow, money_now, record_end, snapshot_at_record
from mezzala.core.last_contracts import with_last_contracts
from mezzala.core.players import PastPlayers, Snapshot
from mezzala.save.reader import UnreadableSave
from mezzala.save.store import FileStamp, SnapshotStore

CACHED_SNAPSHOTS = 3
MAX_HISTORY_SNAPSHOTS = 12
LAST_CONTRACT_LOOKBACK_SNAPSHOTS = 3
SAVE_READ_ATTEMPTS = 4
SAVE_SETTLE_SECONDS = 2.0
SIGNS_OF_A_SAVE_BEING_WRITTEN = (fmsave.CorruptSaveError, fmsave.SaveChangedError, OSError)


@dataclass(frozen=True)
class Current:
    save_path: Path
    career: str
    snapshot: Snapshot
    snapshot_count: int
    notes: list[str]
    written: FileStamp | None
    at_record: Snapshot | None
    money: MoneyNow


def spread(dates: list[date], count: int) -> list[date]:
    if len(dates) <= count:
        return dates
    last = len(dates) - 1
    return sorted({dates[round(step * last / (count - 1))] for step in range(count)})


def fallback_note(error: Exception, latest: date) -> str:
    if isinstance(error, SIGNS_OF_A_SAVE_BEING_WRITTEN):
        return (
            f"FM may still be writing the save, so mezzala is using the snapshot from {latest.isoformat()}; "
            "ask again once the game has finished saving."
        )
    return f"Could not read the save ({error}); using the snapshot from {latest.isoformat()}."


def file_stamp(path: Path) -> FileStamp:
    stat = path.stat()
    return FileStamp(stat.st_mtime_ns, stat.st_size)


class Career:
    def __init__(
        self,
        locate: Callable[[], Path],
        store: SnapshotStore,
        read: Callable[[Path], Snapshot],
        stamp: Callable[[Path], FileStamp] = file_stamp,
        wait: Callable[[float], None] = time.sleep,
    ) -> None:
        self._locate = locate
        self._store = store
        self._read = read
        self._stamp = stamp
        self._wait = wait
        self._loaded: dict[int, Snapshot] = {}
        self._money: tuple[Snapshot, Snapshot | None, MoneyNow] | None = None
        self._last_path: Path | None = None
        self._lock = threading.Lock()

    def _remember(self, stored: int, snapshot: Snapshot) -> Snapshot:
        self._loaded.pop(stored, None)
        self._loaded[stored] = snapshot
        while len(self._loaded) > CACHED_SNAPSHOTS:
            del self._loaded[next(iter(self._loaded))]
        return snapshot

    def _load(self, career: str, game_date: date) -> Snapshot:
        stored = self._store.snapshot_id(career, game_date)
        cached = self._loaded.get(stored)
        return self._remember(stored, cached or self._store.load(career, game_date))

    def _newest_before(self, career: str, game_date: date) -> Iterator[Snapshot]:
        earlier = [day for day in self._store.dates(career) if day < game_date]
        for day in reversed(earlier[-LAST_CONTRACT_LOOKBACK_SNAPSHOTS:]):
            yield self._store.load(career, day)

    def _refresh(self, path: Path, career: str, stamp: FileStamp) -> Snapshot:
        read = self._read(path)
        snapshot = with_last_contracts(read, self._newest_before(career, read.game_date))
        self._store.put(career, snapshot, stamp)
        return self._remember(self._store.snapshot_id(career, snapshot.game_date), snapshot)

    def current(self) -> Current:
        with self._lock:
            return self._current()

    def _is_missing(self, path: Path) -> bool:
        try:
            self._stamp(path)
        except OSError:
            return True
        return False

    def _choose_save(self) -> Path:
        last = self._last_path
        try:
            located = self._locate()
        except OSError:
            if last is None:
                raise
            return last
        if last is not None and located != last and self._is_missing(last):
            return last
        return located

    def _read_once(self, path: Path, career: str, latest: date | None) -> tuple[Snapshot, FileStamp]:
        stamp = self._stamp(path)
        if latest is not None and self._store.latest_stamp(career) == stamp:
            return self._load(career, latest), stamp
        return self._refresh(path, career, stamp), stamp

    def _read_settled(self, path: Path, career: str, latest: date | None) -> tuple[Snapshot, FileStamp]:
        for _ in range(SAVE_READ_ATTEMPTS - 1):
            try:
                return self._read_once(path, career, latest)
            except SIGNS_OF_A_SAVE_BEING_WRITTEN:
                self._wait(SAVE_SETTLE_SECONDS)
        return self._read_once(path, career, latest)

    def _current(self) -> Current:
        path = self._choose_save()
        career = str(path.resolve())
        notes: list[str] = []
        latest = self._store.latest_date(career)
        written: FileStamp | None = None
        try:
            snapshot, written = self._read_settled(path, career, latest)
        except (fmsave.FmsaveError, UnreadableSave, OSError) as error:
            if latest is None:
                raise
            snapshot = self._load(career, latest)
            notes.append(fallback_note(error, latest))
        self._last_path = path
        earlier = [day for day in self._store.dates(career) if day < snapshot.game_date]
        record_day = snapshot_at_record(earlier, snapshot.game_date, record_end(snapshot.budget))
        at_record = None if record_day is None else self._load(career, record_day)
        money = self._money_at(snapshot, at_record)
        return Current(path, career, snapshot, len(earlier) + 1, notes, written, at_record, money)

    def _money_at(self, snapshot: Snapshot, at_record: Snapshot | None) -> MoneyNow:
        known = self._money
        if known is not None and known[0] is snapshot and known[1] is at_record:
            return known[2]
        money = money_now(snapshot, at_record)
        self._money = (snapshot, at_record, money)
        return money

    def earlier_dates(self, current: Current) -> list[date]:
        with self._lock:
            return self._earlier_dates(current)

    def _earlier_dates(self, current: Current) -> list[date]:
        return [day for day in self._store.dates(current.career) if day < current.snapshot.game_date]

    def baseline(self, current: Current, since: date | None) -> Snapshot | None:
        with self._lock:
            dates = self._earlier_dates(current)
            if since is not None:
                dates = [day for day in dates if day <= since] or dates[:1]
            if not dates:
                return None
            return self._load(current.career, dates[-1] if since is not None else dates[0])

    def previous(self, current: Current) -> Snapshot | None:
        with self._lock:
            dates = self._earlier_dates(current)
            return self._load(current.career, dates[-1]) if dates else None

    def past_players(self, current: Current, uids: set[int]) -> list[PastPlayers]:
        with self._lock:
            found: list[PastPlayers] = []
            for day in spread(self._earlier_dates(current), MAX_HISTORY_SNAPSHOTS):
                players = self._store.load(current.career, day).players
                found.append(PastPlayers(day, {p.uid: p for p in players if p.uid in uids}))
            return found
