from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from mezzala.core.loans import COUNTED_ON, WANTS_REGULAR_FOOTBALL
from mezzala.core.money import format_money
from mezzala.core.players import ClubFinances, Player
from mezzala.core.signing import Route
from mezzala.core.squad import NOT_COUNTED_ON, months_until

OPENING_BID_SHARE = 0.75
WALK_AWAY_SHARE = 1.2
CONTRACT_RUNNING_DOWN_MONTHS = 6
LAST_YEAR_MONTHS = 12
LONG_CONTRACT_MONTHS = 36
RUNNING_DOWN_FACTOR = 0.5
LAST_YEAR_FACTOR = 0.8
LONG_CONTRACT_FACTOR = 1.3
COUNTED_ON_FACTOR = 1.5
PROSPECT_FACTOR = 1.3
NOT_COUNTED_ON_FACTOR = 0.7
NEEDS_MONEY_FACTOR = 0.85
TRANSFER_LISTED_FACTOR = 0.75
NOT_FOR_SALE_FACTOR = 2.0
SELL_ON_MAX_AGE = 23
DEVELOPMENT_COMPENSATION_UNDER_AGE = 24
DEVELOPMENT_COMPENSATION_COUNTRY = "England"


class Listing(StrEnum):
    UNKNOWN = "unknown"
    TRANSFER_LISTED = "transfer listed"
    NOT_FOR_SALE = "not for sale"


@dataclass(frozen=True)
class Factor:
    multiplier: float
    reason: str


@dataclass(frozen=True)
class FeeEstimate:
    asking_price: int
    opening_bid: int
    walk_away: int
    reasons: list[str]


def contract_factor(player: Player, today: date) -> Factor | None:
    if player.contract_end is None:
        return None
    months = months_until(today, player.contract_end)
    ends = player.contract_end.isoformat()
    if months <= CONTRACT_RUNNING_DOWN_MONTHS:
        return Factor(RUNNING_DOWN_FACTOR, f"his contract ends {ends}, so his club must sell now or lose him free")
    if months <= LAST_YEAR_MONTHS:
        return Factor(LAST_YEAR_FACTOR, f"his contract ends {ends}, inside a year")
    if months > LONG_CONTRACT_MONTHS:
        return Factor(LONG_CONTRACT_FACTOR, f"his contract runs to {ends}, so his club is in no hurry")
    return None


def status_factor(player: Player) -> Factor | None:
    status = player.squad_status
    if status in COUNTED_ON:
        return Factor(COUNTED_ON_FACTOR, f"he is {status}, so his club will want a premium")
    if status in WANTS_REGULAR_FOOTBALL:
        return Factor(PROSPECT_FACTOR, f"he is a {status}, valued for his future")
    if status in NOT_COUNTED_ON:
        return Factor(NOT_COUNTED_ON_FACTOR, f"he is {status}, so his club should let him go cheaply")
    return None


def need_factor(club: str, finances: ClubFinances | None) -> Factor | None:
    if finances is None or not finances.needs_money:
        return None
    return Factor(NEEDS_MONEY_FACTOR, f"{club} need the money (balance {format_money(finances.balance)})")


def listing_factor(listing: Listing) -> Factor | None:
    match listing:
        case Listing.UNKNOWN:
            return None
        case Listing.TRANSFER_LISTED:
            return Factor(TRANSFER_LISTED_FACTOR, "he is transfer listed")
        case Listing.NOT_FOR_SALE:
            return Factor(NOT_FOR_SALE_FACTOR, "he is not for sale: expect bids near his value to be rejected")


def fee_estimate(
    player: Player, value: int, today: date, finances: ClubFinances | None, listing: Listing
) -> FeeEstimate:
    club = player.club_name or "his club"
    factors = [
        found
        for found in (
            contract_factor(player, today),
            status_factor(player),
            need_factor(club, finances),
            listing_factor(listing),
        )
        if found is not None
    ]
    asking = value
    for factor in factors:
        asking *= factor.multiplier
    return FeeEstimate(
        round(asking),
        round(asking * OPENING_BID_SHARE),
        round(asking * WALK_AWAY_SHARE),
        [factor.reason for factor in factors],
    )


def instalments(club: str, finances: ClubFinances | None) -> str:
    if finances is None:
        return f"unknown: the save holds no finances for {club}"
    if finances.needs_money:
        return f"unlikely: {club} need the money now (balance {format_money(finances.balance)})"
    return f"realistic: {club} are not short of money (balance {format_money(finances.balance)})"


def sell_on(player: Player) -> str:
    if player.age <= SELL_ON_MAX_AGE:
        return "realistic: offering a sell-on percentage can bring the fee down for a player this young"
    return f"of little use: at {player.age} his resale value is limited, so it will not lower the fee much"


def development_compensation(player: Player, route: Route) -> str | None:
    if route is Route.TRANSFER or player.age >= DEVELOPMENT_COMPENSATION_UNDER_AGE:
        return None
    country = player.last_club_country if player.is_free_agent else player.club_country
    if country != DEVELOPMENT_COMPENSATION_COUNTRY:
        return None
    club = (player.last_club_name if player.is_free_agent else player.club_name) or "his English club"
    return (
        f"he is under {DEVELOPMENT_COMPENSATION_UNDER_AGE} and leaving {club} at the end of his contract, so they "
        "can claim development compensation, set by a tribunal if you cannot agree: this signing is not free"
    )
