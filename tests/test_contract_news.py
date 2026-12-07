from datetime import date

from factory import eleven, player, snapshot

from mezzala.core.players import DealStage, PendingDeal


def profile_of(app, name):
    return app.result("player_profile", player=name)["profiles"][0]


def test_a_renewal_offer_is_shown_as_an_offer_not_a_contract(mezzala):
    offered = player(
        "Will Ferry",
        contract_end=date(2027, 5, 31),
        renewal_offer=PendingDeal(2, "Club 2", date(2027, 5, 20), date(2030, 5, 31), 2_975),
    )
    summary = profile_of(mezzala(snapshot([*eleven(), offered])), "Will Ferry")["player"]
    assert summary["contract_end"] == "2027-05-31"
    assert summary["contract_news"] == ["Club 2 have offered a new deal until 2030-05-31 at £2,975 p/w, not signed yet"]


def test_each_move_says_what_stage_the_deal_is_at(mezzala):
    starts = date(2027, 7, 1)
    moves = (
        PendingDeal(8, "Rival FC", starts, None, 3_400, DealStage.SIGNED),
        PendingDeal(9, "Bidders", None, None, None, DealStage.FEE_AGREED, 2_000_000),
        PendingDeal(10, "Hopefuls", None, None, None, DealStage.BID_SUBMITTED, 750_000),
        PendingDeal(11, "Suitors", starts, None, 2_000, DealStage.OFFERED),
    )
    courted = player("Courted", moves_lined_up=moves)
    news = profile_of(mezzala(snapshot([*eleven(), courted])), "Courted")["player"]["contract_news"]
    assert news == [
        "signed: joins Rival FC on 2027-07-01",
        "pending: Bidders agreed a fee of £2.0m, contract talks under way",
        "pending: Hopefuls bid £750k, awaiting an answer",
        "pending: Suitors offered a contract from 2027-07-01, competing with other offers",
    ]


def test_a_player_with_nothing_pending_has_no_contract_news(mezzala):
    settled = player("Settled")
    assert profile_of(mezzala(snapshot([*eleven(), settled])), "Settled")["player"]["contract_news"] == []
