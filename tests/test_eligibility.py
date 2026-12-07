from dataclasses import replace
from datetime import date

from factory import MY_CLUB, eleven, player, snapshot


def minor(name, nation, club_country, turns_18):
    born = date(turns_18.year - 18, turns_18.month, turns_18.day)
    return player(name, age=17, birth_date=born, nationalities=(nation,), club_country=club_country, ca=60, pa=160)


LATER = date(2027, 6, 1)
SOON = date(2026, 9, 1)


def search(mezzala, squad, **arguments):
    found = mezzala(snapshot(squad)).result("find_players", limit=50, **arguments)["players"]
    return {entry["player"]["name"]: entry for entry in found}


def in_spain(squad):
    return [replace(p, club_country="Spain") for p in squad]


def test_a_foreign_minor_who_cannot_move_for_months_is_left_out_of_searches(mezzala):
    found = search(mezzala, [*eleven(), minor("Wonderkid", "Brazil", "Brazil", LATER)])
    assert "Wonderkid" not in found


def test_a_foreign_minor_close_to_eighteen_is_kept_and_says_when_he_can_join(mezzala):
    found = search(mezzala, [*eleven(), minor("Nearly", "Brazil", "Brazil", SOON)])
    assert found["Nearly"]["eligibility"] == (
        "under 18 and not eligible to move to Scotland yet (FIFA's rule on minors); he can join from his 18th "
        "birthday on 2026-09-01"
    )


def test_a_british_minor_can_join_a_uk_club(mezzala):
    found = search(mezzala, [*eleven(), minor("Local", "England", "England", LATER)])
    assert found["Local"]["eligibility"] is None


def test_a_foreign_minor_already_playing_in_your_country_can_move_within_it(mezzala):
    found = search(mezzala, [*eleven(), minor("Settled", "Brazil", "Scotland", LATER)])
    assert found["Settled"]["eligibility"] is None


def test_an_eu_club_can_sign_an_eu_minor_of_sixteen_or_more_but_not_a_younger_one(mezzala):
    young = replace(minor("Fifteen", "Portugal", "Portugal", LATER), age=15)
    squad = [*in_spain(eleven()), minor("Portuguese", "Portugal", "Portugal", LATER), young]
    found = search(mezzala, squad)
    assert found["Portuguese"]["eligibility"] is None
    assert "Fifteen" not in found


def test_a_uk_club_gets_no_eu_exception(mezzala):
    found = search(mezzala, [*eleven(), minor("Portuguese", "Portugal", "Portugal", LATER)])
    assert "Portuguese" not in found


def test_the_eu_exception_needs_the_selling_club_in_the_eu_too(mezzala):
    found = search(mezzala, [*in_spain(eleven()), minor("Abroad", "Germany", "Brazil", LATER)])
    assert "Abroad" not in found


def test_your_own_foreign_minor_out_on_loan_stays_in_your_answers(mezzala):
    loaned = replace(
        minor("Loanee", "Brazil", "Brazil", LATER),
        club_uid=9,
        on_loan=True,
        loan_parent_club_uid=MY_CLUB,
        contract_end=date(2026, 12, 31),
    )
    own = mezzala(snapshot([*eleven(), loaned])).result("contract_watch")["own_expiring"]
    assert [entry["player"]["name"] for entry in own] == ["Loanee"]
