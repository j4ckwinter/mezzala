from collections.abc import Callable
from dataclasses import dataclass

from mezzala.core.availability import major_injuries
from mezzala.core.loans import LoanTerms, loan_terms
from mezzala.core.metrics import above_league
from mezzala.core.money import format_money
from mezzala.core.nationality import needs_no_work_permit
from mezzala.core.players import Player, Snapshot
from mezzala.core.positions import PositionGroup, primary_group
from mezzala.core.profile import position_score
from mezzala.core.roles import role_score
from mezzala.core.summary import PlayerSummary, summarize
from mezzala.core.view import Measure, Rating, View, measure_change, shows_hidden_information
from mezzala.core.wages import describe_wage
from mezzala.core.willingness import Willingness, willingness
from mezzala.tools.player_filters import Filter, in_scope, search_filters
from mezzala.tools.player_search import Measures, PlayerSearch, SortBy, measures_for

NEAR_MISSES_BELOW = 3
NEAR_MISS_NAMES_SHOWN = 3


@dataclass(frozen=True)
class FoundPlayer:
    player: PlayerSummary
    team: str
    reputation: int
    club_reputation: int | None
    squad_status: str | None
    league: str | None
    country: str | None
    division_level: int | None
    value_vs_similar_players: str
    wage_vs_similar_players: str
    expected_wage: str
    wage_warning: str | None
    above_league_level: Measure | None
    position: str
    position_attribute_score: float
    role_score: float | None
    release_clause: str
    needs_no_work_permit: bool
    eligibility: str | None
    injury_proneness: int | None
    major_injuries: int
    willingness: Willingness | None
    loan_terms: LoanTerms | None


@dataclass(frozen=True)
class CompactPlayer:
    name: str
    age: int
    club: str
    nationality: str
    positions: str
    current_ability: Rating
    potential_ability: Rating
    value: str
    expected_wage: str
    wage_warning: str | None
    eligibility: str | None
    injury_proneness: int | None
    major_injuries: int
    willingness: str | None
    loan_terms: str | None


@dataclass(frozen=True)
class NearMiss:
    missed_only: str
    players: int
    missed_by_at_most: str | None
    closest: list[str]


@dataclass(frozen=True)
class FoundPlayers:
    matched: int
    sorted_by: str
    players: list[FoundPlayer]
    compact_players: list[CompactPlayer]
    near_misses: list[NearMiss]


def group_for(player: Player, search: PlayerSearch) -> PositionGroup:
    return search.position or primary_group(player)


def sort_key(sort_by: SortBy, search: PlayerSearch, measures: Measures) -> Callable[[Player], tuple[bool, float]]:
    def missing_last(amount: float | None, highest_first: bool) -> tuple[bool, float]:
        if amount is None:
            return (True, 0.0)
        return (False, -amount if highest_first else amount)

    def key(player: Player) -> tuple[bool, float]:
        match sort_by:
            case SortBy.CURRENT_ABILITY:
                return missing_last(player.current_ability, True)
            case SortBy.POTENTIAL_ABILITY:
                return missing_last(player.potential_ability, True)
            case SortBy.HEADROOM:
                return missing_last(player.headroom, True)
            case SortBy.VALUE_FOR_MONEY:
                return missing_last(measures.value_ratio(player), False)
            case SortBy.ABOVE_LEAGUE:
                return missing_last(above_league(player, measures.leagues), True)
            case SortBy.POSITION_ATTRIBUTES:
                return missing_last(position_score(player, group_for(player, search)), True)
            case SortBy.CHEAPEST:
                return missing_last(0 if player.costs_no_fee else player.value, False)
            case SortBy.LOWEST_RELEASE_CLAUSE:
                return missing_last(measures.release_clause(player), False)
            case SortBy.YOUNGEST:
                return missing_last(player.age, False)
            case SortBy.MOST_OVERPAID:
                return missing_last(measures.wage_ratio(player), True)
            case SortBy.ROLE_FIT:
                return missing_last(role_fit(player, search), True)

    return key


def role_fit(player: Player, search: PlayerSearch) -> float | None:
    return None if search.role is None else role_score(player, search.role, search.side)


def injury_proneness(player: Player, view: View) -> int | None:
    return player.attributes["injury_proneness"] if shows_hidden_information(view) else None


def short_willingness(player: Player, measures: Measures) -> str | None:
    found = willingness(player, measures.pull)
    return None if found is None else found.short()


def describe_ratio(ratio: float | None) -> str:
    return "unknown" if ratio is None else f"{ratio:.2f}x"


def team_label(player: Player) -> str:
    if player.first_team is None:
        return "unknown"
    return "first team" if player.first_team else "reserves or youth"


def found(player: Player, search: PlayerSearch, measures: Measures, view: View) -> FoundPlayer:
    group = group_for(player, search)
    excess = above_league(player, measures.leagues)
    clause = measures.release_clause(player)
    return FoundPlayer(
        player=summarize(player, view),
        team=team_label(player),
        reputation=player.reputation,
        club_reputation=player.club_reputation,
        squad_status=player.squad_status,
        league=league.name if (league := measures.league_of(player)) else None,
        country=player.club_country,
        division_level=league.division_level if league else None,
        value_vs_similar_players=describe_ratio(measures.value_ratio(player)),
        wage_vs_similar_players=describe_ratio(measures.wage_ratio(player)),
        expected_wage=describe_wage(measures.wage_guide.expected(player)),
        wage_warning=measures.wage_guide.wage_warning(player),
        above_league_level=None if excess is None else measure_change(view, round(excess, 1)),
        position=group.value,
        position_attribute_score=position_score(player, group),
        role_score=role_fit(player, search),
        release_clause="none" if clause is None else format_money(clause),
        needs_no_work_permit=needs_no_work_permit(player),
        eligibility=measures.eligibility(player),
        injury_proneness=injury_proneness(player, view),
        major_injuries=major_injuries(player),
        willingness=willingness(player, measures.pull),
        loan_terms=loan_terms(player, measures.squad_level) if search.loan_realistic else None,
    )


def compact(player: Player, search: PlayerSearch, measures: Measures, view: View) -> CompactPlayer:
    summary = summarize(player, view)
    return CompactPlayer(
        summary.name, summary.age, summary.club, summary.nationality, summary.positions, summary.current_ability,
        summary.potential_ability, summary.value, describe_wage(measures.wage_guide.expected(player)),
        measures.wage_guide.wage_warning(player), measures.eligibility(player), injury_proneness(player, view),
        major_injuries(player), short_willingness(player, measures),
        loan_terms(player, measures.squad_level).short() if search.loan_realistic else None,
    )  # fmt: skip


def only_failed(player: Player, filters: list[Filter]) -> Filter | None:
    failed = [check for check in filters if not check.passes(player)]
    return failed[0] if len(failed) == 1 else None


def closest_label(player: Player, check: Filter) -> str:
    margin = check.missed_by(player)
    club = player.club_name or "free agent"
    return f"{player.name} ({club})" if margin is None else f"{player.name} ({club}): {check.describe(margin)} out"


def near_miss(check: Filter, players: list[Player]) -> NearMiss:
    margins = [check.missed_by(player) for player in players]
    known = [margin for margin in margins if margin is not None]
    closest = sorted(players, key=lambda player: (check.missed_by(player) is None, check.missed_by(player) or 0))
    return NearMiss(
        check.name,
        len(players),
        check.describe(max(known)) if known and len(known) == len(margins) else None,
        [closest_label(player, check) for player in closest[:NEAR_MISS_NAMES_SHOWN]],
    )


def near_misses(candidates: list[Player], filters: list[Filter]) -> list[NearMiss]:
    by_filter: dict[str, tuple[Filter, list[Player]]] = {}
    for player in candidates:
        check = only_failed(player, filters)
        if check is not None:
            by_filter.setdefault(check.name, (check, []))[1].append(player)
    found = [near_miss(check, players) for check, players in by_filter.values()]
    return sorted(found, key=lambda miss: miss.players, reverse=True)


def find_players(snapshot: Snapshot, search: PlayerSearch, view: View) -> FoundPlayers:
    measures = measures_for(snapshot)
    filters = search_filters(search, measures)
    candidates = [player for player in snapshot.players if in_scope(player, snapshot, search.scope)]
    matched = [player for player in candidates if all(check.passes(player) for check in filters)]
    matched.sort(key=sort_key(search.sort_by, search, measures))
    misses = near_misses(candidates, filters) if len(matched) < NEAR_MISSES_BELOW else []
    shown = matched[: search.limit]
    if search.compact:
        rows = [compact(p, search, measures, view) for p in shown]
        return FoundPlayers(len(matched), search.sort_by.value, [], rows, misses)
    full = [found(p, search, measures, view) for p in shown]
    return FoundPlayers(len(matched), search.sort_by.value, full, [], misses)
