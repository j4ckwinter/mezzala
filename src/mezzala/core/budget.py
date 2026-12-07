import calendar
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from mezzala.core.deals import describe_move, is_settled
from mezzala.core.fees import Fee, arrival_fee, deal_fee
from mezzala.core.players import Budget, Player, Snapshot, is_same_person
from mezzala.core.squad import belongs_to_club, everyone_paid, leaving_date, owned_players, wage_paid_by_club

CLOSE_SEASON = timedelta(days=92)
RECORD_SNAPSHOT_GAP = timedelta(days=31)


@dataclass(frozen=True)
class WageChange:
    player: Player
    weekly_wage: int | None
    reason: str


@dataclass(frozen=True)
class WageOutlook:
    after: date
    leaving: list[WageChange]
    arriving: list[WageChange]
    bill: int | None
    room: int | None


def on_or_after(today: date, month: int, day: int) -> date:
    for year in (today.year, today.year + 1):
        candidate = date(year, month, min(day, calendar.monthrange(year, month)[1]))
        if candidate >= today:
            return candidate
    raise ValueError("a date a year on is always on or after today")


def season_end(snapshot: Snapshot) -> date | None:
    ends = Counter(
        (player.contract_end.month, player.contract_end.day)
        for player in owned_players(snapshot)
        if player.contract_end is not None
    )
    if not ends:
        return None
    month, day = ends.most_common(1)[0][0]
    return on_or_after(snapshot.game_date - CLOSE_SEASON, month, day)


def leaving_reason(player: Player, snapshot: Snapshot, by: date) -> str | None:
    leaving = leaving_date(player, snapshot.club_uid)
    if leaving is not None and leaving <= by:
        kind = "contract" if belongs_to_club(player, snapshot.club_uid) else "loan"
        unless = ", unless he signs the new deal offered" if player.renewal_offer else ""
        return f"{kind} ends {leaving.isoformat()}{unless}"
    away = [move for move in player.moves_lined_up if move.club_uid != snapshot.club_uid and is_settled(move)]
    if away:
        return describe_move(away[0])
    return None


def leavers(snapshot: Snapshot, by: date) -> list[WageChange]:
    found: list[WageChange] = []
    for player in everyone_paid(snapshot):
        reason = leaving_reason(player, snapshot, by)
        if reason is not None:
            found.append(WageChange(player, wage_paid_by_club(player, snapshot.club_uid), reason))
    return found


def arrivals(snapshot: Snapshot, *, settled: bool) -> list[WageChange]:
    return [
        WageChange(player, move.wage, describe_move(move))
        for player in snapshot.players
        if not belongs_to_club(player, snapshot.club_uid)
        for move in player.moves_lined_up
        if move.club_uid == snapshot.club_uid and is_settled(move) == settled
    ]


def total(changes: list[WageChange]) -> int:
    return sum(change.weekly_wage or 0 for change in changes)


def wage_outlook(snapshot: Snapshot) -> WageOutlook | None:
    after = season_end(snapshot)
    if after is None:
        return None
    leaving = leavers(snapshot, after)
    arriving = arrivals(snapshot, settled=True)
    payroll = snapshot.budget.wage_payroll_weekly
    bill = None if payroll is None else payroll - total(leaving) + total(arriving)
    wage_budget = snapshot.budget.wage_budget_weekly
    room = None if bill is None or wage_budget is None else wage_budget - bill
    return WageOutlook(after, leaving, arriving, bill, room)


def budget_warnings(budget: Budget) -> list[str]:
    zero = [
        name
        for name, amount in (("transfer budget", budget.transfer_remaining), ("wage budget", budget.wage_budget_weekly))
        if amount == 0
    ]
    if not zero:
        return []
    record = f"the one for {budget.month:%B %Y}" if budget.month else "the latest"
    return [
        f"The {' and '.join(zero)} read £0. mezzala reads budgets from FM's monthly finance records, and this save's "
        f"is {record}, so if the board has set a budget since then, it does not show yet. Check FM's finances "
        "screen before relying on it."
    ]


def record_end(budget: Budget) -> date | None:
    if budget.month is None:
        return None
    return date(budget.month.year, budget.month.month, calendar.monthrange(budget.month.year, budget.month.month)[1])


def describe_record(budget: Budget) -> str:
    end = record_end(budget)
    return "unknown" if end is None else f"FM's finance record at the end of {end:%B %Y} ({end.isoformat()})"


def snapshot_at_record(earlier: list[date], today: date, end: date | None) -> date | None:
    if end is None or today <= end:
        return None
    candidates = [day for day in earlier if end - RECORD_SNAPSHOT_GAP <= day <= end]
    return max(candidates, default=None)


@dataclass(frozen=True)
class SinceRecord:
    compared_with: date
    joined: list[WageChange]
    left: list[WageChange]

    @property
    def wage_change(self) -> int:
        return total(self.joined) - total(self.left)


def paid_by_club(snapshot: Snapshot) -> dict[int, Player]:
    return {player.uid: player for player in everyone_paid(snapshot)}


def since_record(snapshot: Snapshot, at_record: Snapshot) -> SinceRecord:
    now, then = paid_by_club(snapshot), paid_by_club(at_record)
    everyone = snapshot.by_uid()
    joined = [
        WageChange(player, wage_paid_by_club(player, snapshot.club_uid), "joined since the record")
        for uid, player in now.items()
        if uid not in then or not is_same_person(then[uid], player)
    ]
    left: list[WageChange] = []
    for uid, player in then.items():
        if uid in now and is_same_person(player, now[uid]):
            continue
        where = everyone.get(uid)
        club = where.club_name if where is not None and is_same_person(player, where) else None
        reason = f"left since the record, now at {club}" if club else "left since the record"
        left.append(WageChange(player, wage_paid_by_club(player, at_record.club_uid), reason))
    return SinceRecord(at_record.game_date, joined, left)


def departures(snapshot: Snapshot, *, settled: bool) -> list[WageChange]:
    found: list[WageChange] = []
    for player in everyone_paid(snapshot):
        away = [move for move in player.moves_lined_up if move.club_uid != snapshot.club_uid]
        if any(is_settled(move) for move in away) != settled:
            continue
        reasons = "; ".join(describe_move(move) for move in away if is_settled(move) == settled)
        if reasons:
            found.append(WageChange(player, wage_paid_by_club(player, snapshot.club_uid), reasons))
    return found


def loan_contributions(snapshot: Snapshot) -> int:
    return sum(
        (player.wage or 0) - (wage_paid_by_club(player, snapshot.club_uid) or 0)
        for player in owned_players(snapshot)
        if player.on_loan and player.club_uid != snapshot.club_uid
    )


def room_after_deals(snapshot: Snapshot, since: SinceRecord | None, *, with_pending: bool) -> int | None:
    room = snapshot.budget.wage_headroom_weekly
    if room is None:
        return None
    missed = since.wage_change if since is not None else 0
    room = room - missed - total(arrivals(snapshot, settled=True)) + total(departures(snapshot, settled=True))
    if not with_pending:
        return room
    return room - total(arrivals(snapshot, settled=False)) + total(departures(snapshot, settled=False))


@dataclass(frozen=True)
class FeeChange:
    player: Player
    fee: Fee
    reason: str


def fees_since_record(snapshot: Snapshot, at_record: Snapshot) -> list[FeeChange]:
    before = at_record.by_uid()
    found: list[FeeChange] = []
    for change in since_record(snapshot, at_record).joined:
        if not belongs_to_club(change.player, snapshot.club_uid):
            continue
        earlier = before.get(change.player.uid)
        known = earlier if earlier is not None and is_same_person(earlier, change.player) else None
        found.append(FeeChange(change.player, arrival_fee(known, snapshot.club_uid), "joined since the record"))
    return found


def incoming_fees(snapshot: Snapshot, *, settled: bool) -> list[FeeChange]:
    return [
        FeeChange(player, deal_fee(player, move), describe_move(move))
        for player in snapshot.players
        if not belongs_to_club(player, snapshot.club_uid)
        for move in player.moves_lined_up
        if move.club_uid == snapshot.club_uid and is_settled(move) == settled
    ]


def total_fees(changes: list[FeeChange]) -> int:
    return sum(change.fee.amount for change in changes)


@dataclass(frozen=True)
class MoneyNow:
    transfer_budget: int | None
    wage_room: int | None
    transfer_budget_if_pending_complete: int | None
    wage_room_if_pending_complete: int | None


def money_now(snapshot: Snapshot, at_record: Snapshot | None) -> MoneyNow:
    since = None if at_record is None else since_record(snapshot, at_record)
    remaining = snapshot.budget.transfer_remaining
    spent = total_fees(incoming_fees(snapshot, settled=True))
    if at_record is not None:
        spent += total_fees(fees_since_record(snapshot, at_record))
    transfer = None if remaining is None else remaining - spent
    pending = total_fees(incoming_fees(snapshot, settled=False))
    return MoneyNow(
        transfer,
        room_after_deals(snapshot, since, with_pending=False),
        None if transfer is None else transfer - pending,
        room_after_deals(snapshot, since, with_pending=True),
    )
