from dataclasses import dataclass

from mezzala.core.bids import Listing, development_compensation, fee_estimate, instalments, sell_on
from mezzala.core.metrics import league_levels, release_clause_for
from mezzala.core.money import format_estimate, format_firm, format_money
from mezzala.core.players import ClubFinances, Player, Snapshot
from mezzala.core.signing import Route, pre_contract_status, signing_route
from mezzala.core.summary import PlayerSummary, summarize
from mezzala.core.view import View
from mezzala.core.wages import describe_wage, wage_guide
from mezzala.core.willingness import Willingness, pull_of, willingness

ESTIMATE_NOTE = (
    "FM does not store asking prices. These are estimates from his transfer value, contract, squad status, his "
    "club's finances and any listing you give; the save does not record transfer listing or not-for-sale status, "
    "so pass listed when FM shows one."
)


@dataclass(frozen=True)
class Fee:
    value: str
    asking_price: str
    opening_bid: str
    walk_away: str
    why: list[str]


@dataclass(frozen=True)
class BidAdvice:
    player: PlayerSummary
    route: str
    how: str
    fee: Fee | None
    release_clause: str | None
    instalments: str | None
    sell_on_clause: str | None
    development_compensation: str | None
    expected_wage: str
    wage_warning: str | None
    willingness: Willingness | None
    notes: list[str]


def how_to_sign(player: Player, route: Route, snapshot: Snapshot) -> str:
    match route:
        case Route.FREE_AGENT:
            return "free agent: no fee, wages only"
        case Route.PRE_CONTRACT:
            return pre_contract_status(player, snapshot.game_date) + ", or bid now"
        case Route.TRANSFER:
            return "transfer: his club will want a fee"


def selling_club(player: Player, snapshot: Snapshot) -> tuple[str, ClubFinances | None]:
    uid = player.loan_parent_club_uid if player.on_loan else player.club_uid
    if uid is None:
        return "his club", None
    if not player.on_loan:
        return player.club_name or "his club", snapshot.club_finances.get(uid)
    name = next((p.club_name for p in snapshot.players if p.club_uid == uid and p.club_name), None)
    return name or "his parent club", snapshot.club_finances.get(uid)


def fee_for(player: Player, snapshot: Snapshot, listing: Listing) -> Fee | None:
    if player.is_free_agent or player.value is None:
        return None
    seller, finances = selling_club(player, snapshot)
    estimate = fee_estimate(player, player.value, snapshot.game_date, seller, finances, listing)
    return Fee(
        format_estimate(player.value),
        format_money(estimate.asking_price),
        format_money(estimate.opening_bid),
        format_money(estimate.walk_away),
        estimate.reasons or ["no reason to move far from his value"],
    )


def bid_advice(player: Player, snapshot: Snapshot, listing: Listing, view: View) -> BidAdvice:
    route = signing_route(player, snapshot.game_date)
    clause = release_clause_for(player, snapshot.club_nation_id, snapshot.game_date)
    club, finances = selling_club(player, snapshot)
    wages = wage_guide(snapshot)
    at_club = not player.is_free_agent
    return BidAdvice(
        summarize(player, view),
        route.value,
        how_to_sign(player, route, snapshot),
        fee_for(player, snapshot, listing),
        None if clause is None else f"{format_firm(clause)}: bid this and his club must let him talk to you",
        instalments(club, finances) if at_club else None,
        sell_on(player) if at_club else None,
        development_compensation(player, route),
        describe_wage(wages.expected(player)),
        wages.wage_warning(player),
        willingness(player, pull_of(snapshot, league_levels(snapshot.players))),
        [ESTIMATE_NOTE],
    )
