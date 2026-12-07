from dataclasses import dataclass
from enum import StrEnum

from mezzala.core.eligibility import home_country, ineligibility_note
from mezzala.core.leagues import League, leagues
from mezzala.core.metrics import (
    PeerMedians,
    league_levels,
    market_value,
    release_clause_for,
    transfer_value,
    weekly_wage,
)
from mezzala.core.players import Player, Snapshot
from mezzala.core.positions import PositionGroup
from mezzala.core.roles import Role, Side
from mezzala.core.squad import is_outside_club, squad_level, wage_paid_by_club
from mezzala.core.wages import WageGuide, wage_guide
from mezzala.core.willingness import Pull, pull_of


class SearchScope(StrEnum):
    ELSEWHERE = "elsewhere"
    OWN = "own"
    EVERYONE = "everyone"


class SortBy(StrEnum):
    CURRENT_ABILITY = "current ability"
    POTENTIAL_ABILITY = "potential ability"
    HEADROOM = "headroom"
    VALUE_FOR_MONEY = "value for money"
    ABOVE_LEAGUE = "above league level"
    POSITION_ATTRIBUTES = "position attributes"
    CHEAPEST = "cheapest"
    LOWEST_RELEASE_CLAUSE = "lowest release clause"
    YOUNGEST = "youngest"
    MOST_OVERPAID = "most overpaid"
    ROLE_FIT = "role fit"


@dataclass(frozen=True)
class PlayerSearch:
    scope: SearchScope
    position: PositionGroup | None
    natural_only: bool
    natural_or_accomplished_at: PositionGroup | None
    min_age: int | None
    max_age: int | None
    min_ca: int | None
    max_ca: int | None
    min_pa: int | None
    max_fee: int | None
    max_wage: int | None
    max_expected_wage: int | None
    free_agents_only: bool
    clubs_only: bool
    contract_ending_within_months: int | None
    pre_contract_only: bool
    max_release_clause: int | None
    youth_contract_only: bool
    nationality: str | None
    work_permit_free_only: bool
    country: str | None
    division_level: int | None
    league: str | None
    fringe_only: bool
    reserves_only: bool
    bigger_clubs_only: bool
    within_reach: bool
    loan_realistic: bool
    sort_by: SortBy
    limit: int
    compact: bool
    role: Role | None
    side: Side | None


def wage_for(player: Player, snapshot: Snapshot) -> int | None:
    if is_outside_club(player, snapshot.club_uid):
        return player.wage
    return wage_paid_by_club(player, snapshot.club_uid)


@dataclass(frozen=True)
class Measures:
    snapshot: Snapshot
    values: PeerMedians
    wages: PeerMedians
    leagues: dict[int, float]
    named_leagues: dict[int, League]
    wage_guide: WageGuide
    pull: Pull
    squad_level: float
    home_country: str | None

    def league_of(self, player: Player) -> League | None:
        return self.named_leagues.get(player.league_id) if player.league_id is not None else None

    def value_ratio(self, player: Player) -> float | None:
        return self.values.ratio_of(market_value(player), player)

    def wage_ratio(self, player: Player) -> float | None:
        return self.wages.ratio_of(wage_for(player, self.snapshot), player)

    def eligibility(self, player: Player) -> str | None:
        return ineligibility_note(player, self.home_country, self.snapshot.game_date)

    def release_clause(self, player: Player) -> int | None:
        return release_clause_for(player, self.snapshot.club_nation_id, self.snapshot.game_date)


def measures_for(snapshot: Snapshot) -> Measures:
    levels = league_levels(snapshot.players)
    return Measures(
        snapshot,
        PeerMedians(snapshot.players, transfer_value),
        PeerMedians(snapshot.players, weekly_wage),
        levels,
        leagues(snapshot.players),
        wage_guide(snapshot),
        pull_of(snapshot, levels),
        squad_level(snapshot),
        home_country(snapshot),
    )
