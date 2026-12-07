from dataclasses import replace
from datetime import date
from pathlib import Path

from factory import MY_CLUB, eleven, mine, player, snapshot

from mezzala.core.players import Budget, DealStage, PendingDeal

SEASON_END = date(2026, 6, 30)
APRIL = date(2026, 4, 1)


def season_with_moves():
    leaver = mine("Leaver", contract_end=SEASON_END, wage=2_000)
    offered = mine(
        "Offered",
        contract_end=SEASON_END,
        wage=1_000,
        renewal_offer=PendingDeal(MY_CLUB, "Paisley", date(2026, 6, 1), date(2028, 6, 30), 1_200),
    )
    joiner = player("Joiner", moves_lined_up=(signed(MY_CLUB, "Paisley", 3_000),))
    return snapshot([*eleven(), leaver, offered, joiner])


def signed(club, name, wage):
    return PendingDeal(club, name, date(2026, 7, 1), None, wage, DealStage.SIGNED)


def test_the_budget_shows_the_wage_bill_and_room_now_and_after_the_season_ends(mezzala):
    picture = mezzala(season_with_moves()).result("budget")
    assert (picture["wage_budget"], picture["wage_bill"], picture["wage_room_in_finance_record"]) == (
        "£60,000 p/w",
        "£55,000 p/w",
        "£5,000 p/w",
    )
    assert picture["wage_room"] == "£2,000 p/w"
    assert picture["after"] == "2026-06-30"
    assert [(m["name"], m["reason"]) for m in picture["leaving"]] == [
        ("Leaver", "contract ends 2026-06-30"),
        ("Offered", "contract ends 2026-06-30, unless he signs the new deal offered"),
    ]
    assert [(m["name"], m["weekly_wage"], m["reason"]) for m in picture["arriving"]] == [
        ("Joiner", "£3,000 p/w", "signed: joins Paisley on 2026-07-01")
    ]
    assert (picture["wage_bill_after"], picture["wage_room_after"]) == ("£55,000 p/w", "£5,000 p/w")


def test_a_zero_budget_warns_on_every_answer_that_the_board_may_have_set_one_since(mezzala):
    broke = replace(snapshot(eleven()), budget=Budget(0, 60_000, 55_000, APRIL))
    notes = mezzala(broke).call("squad").data["context"]["notes"]
    assert notes == [
        "The transfer budget read £0. mezzala reads budgets from FM's monthly finance records, and this save's is "
        "the one for April 2026, so if the board has set a budget since then, it does not show yet. Check FM's "
        "finances screen before relying on it."
    ]


def test_a_budget_with_money_left_carries_no_warning(mezzala):
    assert mezzala(snapshot(eleven())).call("squad").data["context"]["notes"] == []


def test_the_finance_month_survives_a_restart(mezzala):
    from mezzala.save.store import SnapshotStore

    first = replace(snapshot(eleven()), budget=Budget(100_000, 60_000, 55_000, APRIL))
    app = mezzala(first)
    app.call("snapshot")
    stored = SnapshotStore(app.database).load(str(Path("career.fm").resolve()), first.game_date)
    assert stored.budget == first.budget


def test_in_the_close_season_the_outlook_is_still_this_summer(mezzala):
    june = replace(season_with_moves(), game_date=date(2026, 7, 20))
    assert mezzala(june).result("budget")["after"] == "2026-06-30"


MAY = date(2026, 5, 1)


def with_record(save, month=MAY):
    return replace(save, budget=replace(save.budget, month=month))


def test_every_answer_says_which_finance_record_the_budgets_come_from(mezzala):
    context = mezzala(with_record(snapshot(eleven()))).call("squad").data["context"]
    assert context["budget_as_of"] == "FM's finance record at the end of May 2026 (2026-05-31)"


def test_the_budget_lists_moves_since_the_finance_record_and_the_wage_room_after_them(mezzala):
    squad, seller = eleven(), mine("Sold", wage=2_000)
    app = mezzala(with_record(snapshot([*squad, seller], game_date=date(2026, 5, 25))))
    app.call("snapshot")
    signing = mine("Signing", wage=3_000)
    sold = replace(seller, club_uid=9, club_name="Buyers")
    app.play_to(with_record(snapshot([*squad, signing, sold])))
    picture = app.result("budget")
    assert [(m["name"], m["reason"]) for m in picture["joined_since_record"]] == [
        ("Signing", "joined since the record")
    ]
    assert [(m["name"], m["reason"]) for m in picture["left_since_record"]] == [
        ("Sold", "left since the record, now at Buyers")
    ]
    assert (picture["wage_room_in_finance_record"], picture["wage_room"]) == ("£5,000 p/w", "£4,000 p/w")
    assert picture["notes"][1].startswith("2 players have joined or left since")


def test_without_a_snapshot_near_the_record_the_budget_says_it_cannot_tell_what_was_missed(mezzala):
    picture = mezzala(with_record(snapshot(eleven()))).result("budget")
    assert "has no snapshot from the month before it" in picture["notes"][1]


def test_the_wage_room_allows_for_signed_moves_in_and_out(mezzala):
    leaving = mine("Leaving", wage=1_500, moves_lined_up=(signed(9, "Buyers", 2_000),))
    joiner = player("Joiner", moves_lined_up=(signed(MY_CLUB, "Paisley", 3_000),))
    picture = mezzala(snapshot([*eleven(), leaving, joiner])).result("budget")
    assert [(m["name"], m["reason"]) for m in picture["moving_out"]] == [
        ("Leaving", "signed: joins Buyers on 2026-07-01")
    ]
    assert picture["wage_room"] == "£3,500 p/w"


def test_pending_deals_are_listed_apart_and_change_only_the_wage_room_if_they_complete(mezzala):
    bid = PendingDeal(MY_CLUB, "Paisley", date(2026, 7, 1), None, 3_000, DealStage.BID_SUBMITTED, 400_000)
    target = player("Target", moves_lined_up=(bid,))
    offers = tuple(
        PendingDeal(club, f"Club {club}", date(2026, 7, 1), None, 1_000, DealStage.OFFERED) for club in (8, 9)
    )
    courted = mine("Courted", wage=1_500, moves_lined_up=offers)
    picture = mezzala(snapshot([*eleven(), target, courted])).result("budget")
    assert [(m["name"], m["reason"]) for m in picture["pending_arrivals"]] == [
        ("Target", "pending: Paisley bid £400k, awaiting an answer")
    ]
    assert [m["name"] for m in picture["pending_departures"]] == ["Courted"]
    assert picture["arriving"] == [] and picture["moving_out"] == []
    assert picture["wage_room"] == "£5,000 p/w"
    assert picture["wage_room_if_pending_deals_complete"] == "£3,500 p/w"


def test_the_budget_shows_what_other_clubs_pay_of_your_loaned_out_players_wages(mezzala):
    loaned = mine("Loaned Out", wage=2_000, on_loan=True, club_uid=9, club_name="Borrowers",
                  loan_parent_club_uid=MY_CLUB, loan_wage=1_500)  # fmt: skip
    picture = mezzala(snapshot([*eleven(), loaned])).result("budget")
    assert picture["loaned_out_wages_paid_by_other_clubs"] == "£1,500 p/w"


def test_the_transfer_budget_takes_off_fees_for_signings_since_the_record_and_marks_estimates(mezzala):
    squad = eleven()
    bought, free = player("Bought", value=300_000), player("Free", club=None, value=None)
    app = mezzala(with_record(snapshot([*squad, bought, free], game_date=date(2026, 5, 25))))
    app.call("snapshot")
    joined = [replace(bought, club_uid=MY_CLUB, club_name="Paisley"), replace(free, club_uid=MY_CLUB)]
    app.play_to(with_record(snapshot([*squad, *joined])))
    picture = app.result("budget")
    assert [(f["name"], f["fee"], f["estimated"]) for f in picture["fees_since_record"]] == [
        ("Bought", "£300k (FM's estimate)", True),
        ("Free", "£0", False),
    ]
    assert (picture["transfer_budget_in_finance_record"], picture["transfer_budget"]) == ("£1.0m", "£700k")
    assert app.call("squad").data["context"]["transfer_budget"] == "£700k"


def test_signed_and_pending_deals_take_their_bid_fee_and_a_pre_contract_costs_nothing(mezzala):
    july = date(2026, 7, 1)
    agreed = player(
        "Agreed", moves_lined_up=(PendingDeal(MY_CLUB, "Paisley", july, None, 1_000, DealStage.SIGNED, 250_000),)
    )
    bosman = player("Bosman", contract_end=date(2026, 6, 30), moves_lined_up=(signed(MY_CLUB, "Paisley", 1_000),))
    bid = PendingDeal(MY_CLUB, "Paisley", july, None, None, DealStage.BID_SUBMITTED, 150_000)
    target = player("Target", moves_lined_up=(bid,))
    picture = mezzala(snapshot([*eleven(), agreed, bosman, target])).result("budget")
    assert [(f["name"], f["fee"], f["estimated"]) for f in picture["fees_for_signed_deals"]] == [
        ("Agreed", "£250k", False),
        ("Bosman", "£0", False),
    ]
    assert [(f["name"], f["fee"]) for f in picture["fees_for_pending_deals"]] == [("Target", "£150k")]
    assert (picture["transfer_budget"], picture["transfer_budget_if_pending_deals_complete"]) == ("£750k", "£600k")


def test_a_signing_loaned_straight_back_out_still_costs_his_fee(mezzala):
    squad = eleven()
    bought = player("Bought", value=300_000)
    app = mezzala(with_record(snapshot([*squad, bought], game_date=date(2026, 5, 25))))
    app.call("snapshot")
    loaned_out = replace(bought, club_uid=9, club_name="Borrowers", on_loan=True, loan_parent_club_uid=MY_CLUB)
    app.play_to(with_record(snapshot([*squad, loaned_out])))
    assert [f["name"] for f in app.result("budget")["fees_since_record"]] == ["Bought"]
