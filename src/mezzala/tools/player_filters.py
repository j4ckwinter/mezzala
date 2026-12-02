from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from mezzala.core.loans import loan_terms
from mezzala.core.money import format_money, format_weekly_wage
from mezzala.core.nationality import holds_nationality, needs_no_work_permit
from mezzala.core.players import Player, Snapshot
from mezzala.core.positions import Fit, PositionGroup, covers, fit
from mezzala.core.reach import within_reach
from mezzala.core.signing import can_sign_on_pre_contract
from mezzala.core.squad import (
    belongs_to_club,
    contract_ends_within,
    is_outside_club,
    leaves_within,
    not_counted_on,
    plays_for_club,
)
from mezzala.core.wages import amount
from mezzala.tools.player_search import Measures, PlayerSearch, SearchScope, wage_for


def unmeasured(_: Player) -> int | None:
    return None


def plain(amount: int) -> str:
    return str(amount)


@dataclass(frozen=True)
class Filter:
    name: str
    passes: Callable[[Player], bool]
    missed_by: Callable[[Player], int | None] = unmeasured
    describe: Callable[[int], str] = plain


def over(amount: int | None, limit: int) -> int | None:
    return None if amount is None else amount - limit


def under(amount: int | None, limit: int) -> int | None:
    return None if amount is None else limit - amount


def years(amount: int) -> str:
    return f"{amount} year" if amount == 1 else f"{amount} years"


def ca_points(amount: int) -> str:
    return f"{amount} CA"


def pa_points(amount: int) -> str:
    return f"{amount} PA"


def in_scope(player: Player, snapshot: Snapshot, scope: SearchScope) -> bool:
    match scope:
        case SearchScope.ELSEWHERE:
            return is_outside_club(player, snapshot.club_uid)
        case SearchScope.OWN:
            return plays_for_club(player, snapshot.club_uid) or belongs_to_club(player, snapshot.club_uid)
        case SearchScope.EVERYONE:
            return True


def plays_there(player: Player, group: PositionGroup, natural_only: bool) -> bool:
    return fit(player, group) is Fit.NATURAL if natural_only else covers(player, group)


def at_most(amount: int | None, limit: int | None) -> bool:
    return limit is None or (amount is not None and amount <= limit)


def at_least(amount: int | None, limit: int | None) -> bool:
    return limit is None or (amount is not None and amount >= limit)


def ending(player: Player, snapshot: Snapshot, months: int) -> date | None:
    if is_outside_club(player, snapshot.club_uid):
        return contract_ends_within(player, snapshot.game_date, months)
    return leaves_within(player, snapshot.club_uid, snapshot.game_date, months)


def same_words(text: str | None, wanted: str) -> bool:
    return text is not None and text.casefold() == wanted.strip().casefold()


def profile_filters(search: PlayerSearch) -> list[Filter]:
    found: list[Filter] = []
    if (group := search.position) is not None:
        found.append(Filter("position", lambda p: plays_there(p, group, search.natural_only)))
    if (second := search.natural_or_accomplished_at) is not None:
        found.append(Filter("natural_or_accomplished_at", lambda p: covers(p, second)))
    if (youngest := search.min_age) is not None:
        found.append(Filter("min_age", lambda p: p.age >= youngest, lambda p: under(p.age, youngest), years))
    if (oldest := search.max_age) is not None:
        found.append(Filter("max_age", lambda p: p.age <= oldest, lambda p: over(p.age, oldest), years))
    if (lowest := search.min_ca) is not None:
        found.append(
            Filter(
                "min_ca", lambda p: p.current_ability >= lowest, lambda p: under(p.current_ability, lowest), ca_points
            )
        )
    if (highest := search.max_ca) is not None:
        found.append(
            Filter(
                "max_ca", lambda p: p.current_ability <= highest, lambda p: over(p.current_ability, highest), ca_points
            )
        )
    if (potential := search.min_pa) is not None:
        found.append(
            Filter(
                "min_pa",
                lambda p: p.potential_ability >= potential,
                lambda p: under(p.potential_ability, potential),
                pa_points,
            )
        )
    if (nationality := search.nationality) is not None:
        found.append(Filter("nationality", lambda p: holds_nationality(p, nationality)))
    if search.work_permit_free_only:
        found.append(Filter("work_permit_free", needs_no_work_permit))
    return found


def money_filters(search: PlayerSearch, measures: Measures) -> list[Filter]:
    snapshot = measures.snapshot
    found: list[Filter] = []
    if search.free_agents_only:
        found.append(Filter("free_agents_only", lambda p: p.is_free_agent))
    if search.clubs_only:
        found.append(Filter("clubs_only", lambda p: not p.is_free_agent))
    if (fee := search.max_fee) is not None:
        found.append(
            Filter(
                "max_fee", lambda p: p.costs_no_fee or at_most(p.value, fee), lambda p: over(p.value, fee), format_money
            )
        )
    if (wage := search.max_wage) is not None:
        found.append(
            Filter(
                "max_wage",
                lambda p: p.is_free_agent or at_most(wage_for(p, snapshot), wage),
                lambda p: over(wage_for(p, snapshot), wage),
                format_weekly_wage,
            )
        )
    if (asked := search.max_expected_wage) is not None:
        found.append(
            Filter(
                "max_expected_wage",
                lambda p: at_most(amount(measures.wage_guide.expected(p)), asked),
                lambda p: over(amount(measures.wage_guide.expected(p)), asked),
                format_weekly_wage,
            )
        )
    if (clause := search.max_release_clause) is not None:
        found.append(
            Filter(
                "max_release_clause",
                lambda p: at_most(measures.release_clause(p), clause),
                lambda p: over(measures.release_clause(p), clause),
                format_money,
            )
        )
    return found


def contract_filters(search: PlayerSearch, snapshot: Snapshot) -> list[Filter]:
    found: list[Filter] = []
    if (months := search.contract_ending_within_months) is not None:
        found.append(
            Filter(
                "contract_ending_within_months",
                lambda p: not p.is_free_agent and ending(p, snapshot, months) is not None,
            )
        )
    if search.pre_contract_only:
        found.append(Filter("pre_contract_only", lambda p: can_sign_on_pre_contract(p, snapshot.game_date)))
    if search.youth_contract_only:
        found.append(Filter("youth_contract_only", lambda p: p.youth_contract is True))
    return found


def league_filters(search: PlayerSearch, measures: Measures) -> list[Filter]:
    found: list[Filter] = []
    if (country := search.country) is not None:
        found.append(Filter("country", lambda p: same_words(p.club_country, country)))
    if (level := search.division_level) is not None:
        found.append(
            Filter(
                "division_level",
                lambda p: (league := measures.league_of(p)) is not None and league.division_level == level,
            )
        )
    if (name := search.league) is not None:
        found.append(
            Filter(
                "league",
                lambda p: (league := measures.league_of(p)) is not None and name.casefold() in league.name.casefold(),
            )
        )
    return found


def club_filters(search: PlayerSearch, snapshot: Snapshot, squad_level: float) -> list[Filter]:
    found: list[Filter] = []
    if search.fringe_only:
        found.append(Filter("fringe_only", not_counted_on))
    if search.reserves_only:
        found.append(Filter("reserves_only", lambda p: p.first_team is False))
    if search.bigger_clubs_only:
        found.append(Filter("bigger_clubs_only", lambda p: at_least(p.club_reputation, snapshot.club_reputation + 1)))
    if search.loan_realistic:
        found.append(
            Filter(
                "loan_realistic",
                lambda p: is_outside_club(p, snapshot.club_uid) and loan_terms(p, squad_level).realistic,
            )
        )
    if search.within_reach and search.scope is not SearchScope.OWN:
        found.append(Filter("within_reach", lambda p: within_reach(p, snapshot)))
    return found


def search_filters(search: PlayerSearch, measures: Measures) -> list[Filter]:
    snapshot = measures.snapshot
    return [
        *profile_filters(search),
        *money_filters(search, measures),
        *contract_filters(search, snapshot),
        *league_filters(search, measures),
        *club_filters(search, snapshot, measures.squad_level),
    ]
