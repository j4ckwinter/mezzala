from dataclasses import dataclass
from enum import StrEnum

from mezzala.core.leagues import club_league
from mezzala.core.players import Player, Snapshot
from mezzala.core.reach import REPUTATION_REACH
from mezzala.core.squad import is_outside_club

STEP_DOWN_REPUTATION = 500
BIG_STEP_DOWN_REPUTATION = 1_500
STRONGER_LEAGUE_CA = 5
AMBITIOUS_FROM = 15
STARTER_STATUSES = frozenset({"star player", "important player", "regular starter", "first choice goalkeeper"})
MINOR = 1
DECISIVE = 2


class Verdict(StrEnum):
    LIKELY = "likely"
    POSSIBLE = "possible"
    UNLIKELY = "unlikely"


@dataclass(frozen=True)
class Willingness:
    verdict: Verdict
    reasons: list[str]

    def short(self) -> str:
        return self.verdict.value if not self.reasons else f"{self.verdict.value}: {self.reasons[0]}"


@dataclass(frozen=True)
class Pull:
    club_uid: int
    club_reputation: int
    league_level: float | None
    league_levels: dict[int, float]


def pull_of(snapshot: Snapshot, league_levels: dict[int, float]) -> Pull:
    own = club_league(snapshot)
    return Pull(
        snapshot.club_uid, snapshot.club_reputation, league_levels.get(own) if own is not None else None, league_levels
    )


def step_down(player: Player, pull: Pull) -> tuple[int, str] | None:
    gap = (player.club_reputation or 0) - pull.club_reputation
    club = player.club_name or "his club"
    if gap >= BIG_STEP_DOWN_REPUTATION:
        return DECISIVE, f"a big step down from {club} (club reputation {player.club_reputation})"
    if gap >= STEP_DOWN_REPUTATION:
        return MINOR, f"a step down from {club} (club reputation {player.club_reputation})"
    return None


def stronger_league(player: Player, pull: Pull) -> tuple[int, str] | None:
    his = pull.league_levels.get(player.league_id) if player.league_id is not None else None
    if his is None or pull.league_level is None or his - pull.league_level < STRONGER_LEAGUE_CA:
        return None
    return MINOR, "he plays in a stronger league than yours"


def ambition(player: Player, pull: Pull) -> tuple[int, str] | None:
    if player.ambition < AMBITIOUS_FROM or (player.club_reputation or 0) < pull.club_reputation:
        return None
    return MINOR, "he is ambitious, and your club is no bigger than his"


def starter(player: Player, pull: Pull) -> tuple[int, str] | None:
    if player.squad_status not in STARTER_STATUSES or (player.club_reputation or 0) < pull.club_reputation:
        return None
    return MINOR, f"he is {player.squad_status} at {player.club_name or 'his club'}"


def reputation(player: Player, pull: Pull) -> tuple[int, str] | None:
    if player.reputation <= pull.club_reputation + REPUTATION_REACH:
        return None
    return DECISIVE, f"his reputation ({player.reputation}) is well above your club's ({pull.club_reputation})"


def objections(player: Player, pull: Pull) -> list[tuple[int, str]]:
    checks = (reputation,) if player.is_free_agent else (reputation, step_down, stronger_league, ambition, starter)
    return [found for check in checks if (found := check(player, pull)) is not None]


def willingness(player: Player, pull: Pull) -> Willingness | None:
    if not is_outside_club(player, pull.club_uid):
        return None
    found = sorted(objections(player, pull), key=lambda objection: objection[0], reverse=True)
    weight = sum(points for points, _ in found)
    if weight == 0:
        verdict = Verdict.LIKELY
    elif weight < DECISIVE:
        verdict = Verdict.POSSIBLE
    else:
        verdict = Verdict.UNLIKELY
    return Willingness(verdict, [reason for _, reason in found])
