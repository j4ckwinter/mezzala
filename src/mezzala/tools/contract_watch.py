from dataclasses import dataclass

from mezzala.core.bids import development_compensation
from mezzala.core.formations import Shape
from mezzala.core.lineup import Bar, describe_bar, level_in, weakest_starters
from mezzala.core.players import Player, Snapshot
from mezzala.core.positions import PositionGroup, covers
from mezzala.core.reach import within_reach
from mezzala.core.signing import (
    Route,
    can_sign_on_pre_contract,
    pre_contract_status,
    signing_route,
    signing_warnings,
)
from mezzala.core.squad import (
    available_squad,
    contract_ends_within,
    is_outside_club,
    leaves_within,
    owned_players,
)
from mezzala.core.summary import PlayerSummary, summarize
from mezzala.core.view import View
from mezzala.core.wages import WageGuide, describe_wage, wage_guide, with_wage_warning

KEY_PLAYER_MARGIN = 5


@dataclass(frozen=True)
class ExpiringOwnPlayer:
    player: PlayerSummary
    leaves: str
    advice: str


@dataclass(frozen=True)
class Target:
    player: PlayerSummary
    position: str
    improves_on: str
    reason: str
    expected_wage: str
    warnings: list[str]


@dataclass(frozen=True)
class ContractWatch:
    within_months: int
    own_expiring: list[ExpiringOwnPlayer]
    free_agents: list[Target]
    pre_contract_targets: list[Target]


def own_advice(player: Player, snapshot: Snapshot, bars: dict[PositionGroup, Bar | None]) -> str:
    margins = [level_in(player, group) - bar.level for group, bar in bars.items() if bar and covers(player, group)]
    if player.on_loan and player.club_uid == snapshot.club_uid:
        return "loan player returning to his parent club; replace or extend the loan"
    if margins and max(margins) >= -KEY_PLAYER_MARGIN:
        return "first-team level: renew, or sell before he can leave for free"
    return "squad player: let him run down or sell for what you can get"


def best_improvement(
    player: Player, bars: dict[PositionGroup, Bar | None], view: View
) -> tuple[PositionGroup, str] | None:
    options: list[tuple[int, PositionGroup, str]] = []
    for group, bar in bars.items():
        if not covers(player, group):
            continue
        level = level_in(player, group)
        if bar is None:
            options.append((level, group, "nobody (a gap)"))
        elif level > bar.level:
            options.append((level - bar.level, group, describe_bar(bar, view)))
    if not options:
        return None
    _, group, improves_on = max(options, key=lambda option: option[0])
    return group, improves_on


def compensation_owed(player: Player, route: Route) -> list[str]:
    owed = development_compensation(player, route)
    return [] if owed is None else [owed]


def target(
    player: Player,
    snapshot: Snapshot,
    bars: dict[PositionGroup, Bar | None],
    route: Route,
    why: str,
    wages: WageGuide,
    view: View,
) -> Target | None:
    improvement = best_improvement(player, bars, view)
    if improvement is None:
        return None
    group, improves_on = improvement
    return Target(
        summarize(player, view),
        group.value,
        improves_on,
        why,
        describe_wage(wages.expected(player)),
        with_wage_warning(
            [*signing_warnings(player, snapshot, route), *compensation_owed(player, route)], player, wages
        ),
    )


Ranking = tuple[bool, int]


def best_first(found: list[tuple[Ranking, Target]], limit: int) -> list[Target]:
    return [entry for _, entry in sorted(found, key=lambda item: item[0], reverse=True)[:limit]]


def contract_watch(
    snapshot: Snapshot,
    shape: Shape,
    within_months: int,
    max_age: int | None,
    reachable_only: bool,
    limit: int,
    view: View,
) -> ContractWatch:
    bars = weakest_starters(available_squad(snapshot), shape)
    wages = wage_guide(snapshot)
    free: list[tuple[Ranking, Target]] = []
    pre_contract: list[tuple[Ranking, Target]] = []
    loaned_in = [player for player in available_squad(snapshot) if player.on_loan]
    own = [
        ExpiringOwnPlayer(summarize(player, view), leaving.isoformat(), own_advice(player, snapshot, bars))
        for player in sorted([*owned_players(snapshot), *loaned_in], key=lambda p: p.current_ability, reverse=True)
        if (leaving := leaves_within(player, snapshot.club_uid, snapshot.game_date, within_months)) is not None
    ]
    for player in snapshot.players:
        if max_age is not None and player.age > max_age:
            continue
        if reachable_only and not within_reach(player, snapshot):
            continue
        if player.is_free_agent:
            found = target(player, snapshot, bars, Route.FREE_AGENT, "free agent: wages only, no fee", wages, view)
            if found is not None:
                free.append(((True, player.current_ability), found))
            continue
        if not is_outside_club(player, snapshot.club_uid):
            continue
        if contract_ends_within(player, snapshot.game_date, within_months) is not None:
            why = pre_contract_status(player, snapshot.game_date)
            route = signing_route(player, snapshot.game_date)
            found = target(player, snapshot, bars, route, why, wages, view)
            if found is not None:
                pre_contract.append(
                    ((can_sign_on_pre_contract(player, snapshot.game_date), player.current_ability), found)
                )
    return ContractWatch(within_months, own[:limit], best_first(free, limit), best_first(pre_contract, limit))
