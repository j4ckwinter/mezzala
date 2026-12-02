from dataclasses import dataclass, field
from enum import StrEnum
from statistics import median

from mezzala.core.metrics import PeerMedians, weekly_wage
from mezzala.core.money import format_weekly_wage
from mezzala.core.players import Player, Snapshot
from mezzala.core.reach import REPUTATION_REACH
from mezzala.core.squad import is_outside_club, owned_players

GOING_RATE_ABILITY_BAND = 5
WIDER_GOING_RATE_ABILITY_BAND = 10
MIN_GOING_RATE_PLAYERS = 5
MOVE_RAISE = 1.25
STEP_DOWN_RAISE_PER_REPUTATION_STEP = 0.25
REPUTATION_STEP = 1_000
FREE_AGENT_SHARE_OF_LAST_WAGE = 0.6


class GoingRateSource(StrEnum):
    DOMESTIC = "the going rate at clubs like yours in your country"
    SIMILAR_CLUBS = "the going rate at clubs like yours"
    WORLDWIDE = "similar players worldwide"


@dataclass(frozen=True)
class WageEstimate:
    amount: int
    basis: str | None


@dataclass(frozen=True)
class GoingRate:
    typical: int
    source: GoingRateSource


def move_raise(player: Player, club_reputation: int) -> float:
    step_down = max((player.club_reputation or 0) - club_reputation, 0)
    return MOVE_RAISE + STEP_DOWN_RAISE_PER_REPUTATION_STEP * step_down / REPUTATION_STEP


def asked_under_contract(player: Player, club_reputation: int) -> WageEstimate | None:
    if not player.wage:
        return None
    basis = f"his {format_weekly_wage(player.wage)} now plus the raise a move takes"
    if (player.club_reputation or 0) > club_reputation:
        basis += f", more to drop to a smaller club than {player.club_name or 'his'}"
    return WageEstimate(round(player.wage * move_raise(player, club_reputation)), basis)


def asked_as_free_agent(player: Player) -> WageEstimate | None:
    last = last_or_current_wage(player)
    if not last:
        return None
    where = f"at {player.last_club_name}" if player.last_club_name else "on his last contract"
    basis = (
        f"{FREE_AGENT_SHARE_OF_LAST_WAGE:.0%} of the {format_weekly_wage(last)} he earned {where}: "
        "free agents ask less than they earned, but their demands follow it"
    )
    return WageEstimate(round(last * FREE_AGENT_SHARE_OF_LAST_WAGE), basis)


def last_or_current_wage(player: Player) -> int | None:
    return (player.wage or player.last_wage) if player.is_free_agent else player.wage


@dataclass(frozen=True)
class WageGuide:
    club_uid: int
    club_reputation: int
    top_wage: int | None
    domestic: list[tuple[int, int]]
    similar_clubs: list[tuple[int, int]]
    peers: PeerMedians
    rates_by_ability: dict[int, GoingRate | None] = field(default_factory=dict[int, GoingRate | None])

    def going_rate(self, player: Player) -> GoingRate | None:
        ability = player.current_ability
        if ability not in self.rates_by_ability:
            self.rates_by_ability[ability] = self.rate_at_clubs_like_yours(ability)
        found = self.rates_by_ability[ability]
        if found is not None:
            return found
        estimate = self.peers.of(player)
        return None if estimate is None else GoingRate(round(estimate), GoingRateSource.WORLDWIDE)

    def rate_at_clubs_like_yours(self, ability: int) -> GoingRate | None:
        searches = (
            (self.domestic, GOING_RATE_ABILITY_BAND, GoingRateSource.DOMESTIC),
            (self.domestic, WIDER_GOING_RATE_ABILITY_BAND, GoingRateSource.DOMESTIC),
            (self.similar_clubs, GOING_RATE_ABILITY_BAND, GoingRateSource.SIMILAR_CLUBS),
        )
        for wages, band, source in searches:
            nearby = [wage for other, wage in wages if abs(other - ability) <= band]
            if len(nearby) >= MIN_GOING_RATE_PLAYERS:
                return GoingRate(round(median(nearby)), source)
        return None

    def asked_from_pay(self, player: Player) -> WageEstimate | None:
        if player.is_free_agent:
            return asked_as_free_agent(player)
        return asked_under_contract(player, self.club_reputation)

    def expected(self, player: Player) -> WageEstimate | None:
        if not is_outside_club(player, self.club_uid):
            return WageEstimate(player.wage, None) if player.wage else None
        asked = self.asked_from_pay(player)
        rate = self.going_rate(player)
        if rate is not None and (asked is None or asked.amount < rate.typical):
            return WageEstimate(rate.typical, rate.source.value)
        return asked

    def wage_warning(self, player: Player) -> str | None:
        if not is_outside_club(player, self.club_uid) or self.top_wage is None:
            return None
        top = format_weekly_wage(self.top_wage)
        if player.is_free_agent:
            asked = asked_as_free_agent(player)
            if asked is None or asked.amount <= self.top_wage:
                return None
            return (
                f"likely unaffordable: he earned {format_weekly_wage(last_or_current_wage(player))} and should ask "
                f"about {format_weekly_wage(asked.amount)}, more than your top earner's {top}"
            )
        if player.wage is None or player.wage <= self.top_wage:
            return None
        return f"likely unaffordable: he earns {format_weekly_wage(player.wage)}, more than your top earner's {top}"


def with_wage_warning(warnings: list[str], player: Player, guide: WageGuide) -> list[str]:
    warning = guide.wage_warning(player)
    return warnings if warning is None else [warning, *warnings]


def top_wage(snapshot: Snapshot) -> int | None:
    return max((player.wage for player in owned_players(snapshot) if player.wage), default=None)


def at_similar_club(player: Player, snapshot: Snapshot) -> bool:
    if player.club_reputation is None:
        return False
    return abs(player.club_reputation - snapshot.club_reputation) <= REPUTATION_REACH


def wage_guide(snapshot: Snapshot) -> WageGuide:
    similar = [
        player for player in snapshot.players if player.first_team and player.wage and at_similar_club(player, snapshot)
    ]
    return WageGuide(
        snapshot.club_uid,
        snapshot.club_reputation,
        top_wage(snapshot),
        [(p.current_ability, p.wage or 0) for p in similar if p.club_nation_id == snapshot.club_nation_id],
        [(p.current_ability, p.wage or 0) for p in similar],
        PeerMedians(snapshot.players, weekly_wage),
    )


def describe_wage(estimate: WageEstimate | None) -> str:
    if estimate is None:
        return "unknown"
    if estimate.basis is None:
        return format_weekly_wage(estimate.amount)
    return f"about {format_weekly_wage(estimate.amount)} ({estimate.basis})"


def amount(estimate: WageEstimate | None) -> int | None:
    return None if estimate is None else estimate.amount
