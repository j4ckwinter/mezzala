from dataclasses import replace
from datetime import date

from mezzala.core.nationality import EU_EEA_NATIONS, holds_eu_eea_nationality, is_compatriot
from mezzala.core.players import Player, Snapshot
from mezzala.core.squad import belongs_to_club

ADULT_AGE = 18
EU_MINOR_AGE = 16
NEAR_ELIGIBLE_DAYS = 183


def home_country(snapshot: Snapshot) -> str | None:
    return next((p.club_country for p in snapshot.players if p.club_uid == snapshot.club_uid and p.club_country), None)


def birthday_at(player: Player, age: int) -> date | None:
    born = player.birth_date
    if born is None:
        return None
    try:
        return born.replace(year=born.year + age)
    except ValueError:
        return date(born.year + age, 3, 1)


def may_move_abroad_as_minor(player: Player, country: str) -> bool:
    leaves_from_eu = player.club_country is None or player.club_country in EU_EEA_NATIONS
    within_eu = country in EU_EEA_NATIONS and leaves_from_eu and holds_eu_eea_nationality(player)
    return within_eu and player.age >= EU_MINOR_AGE


def eligible_from(player: Player, country: str | None, today: date) -> date | None:
    if country is None or player.age >= ADULT_AGE or is_compatriot(player, country):
        return None
    if player.club_country == country or may_move_abroad_as_minor(player, country):
        return None
    adult = birthday_at(player, ADULT_AGE)
    return adult if adult is not None and adult > today else None


def ineligibility_warning(player: Player, snapshot: Snapshot) -> str | None:
    return ineligibility_note(player, home_country(snapshot), snapshot.game_date)


def ineligibility_note(player: Player, country: str | None, today: date) -> str | None:
    eligible = eligible_from(player, country, today)
    if eligible is None:
        return None
    return (
        f"under {ADULT_AGE} and not eligible to move to {country} yet (FIFA's rule on minors); he can join from "
        f"his {ADULT_AGE}th birthday on {eligible.isoformat()}"
    )


def without_ineligible(snapshot: Snapshot) -> Snapshot:
    country, today = home_country(snapshot), snapshot.game_date
    kept = tuple(
        player
        for player in snapshot.players
        if belongs_to_club(player, snapshot.club_uid)
        or (eligible := eligible_from(player, country, today)) is None
        or (eligible - today).days <= NEAR_ELIGIBLE_DAYS
    )
    return replace(snapshot, players=kept)
