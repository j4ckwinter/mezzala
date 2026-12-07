from datetime import date
from types import SimpleNamespace
from typing import cast

import fmsave

from mezzala.core.players import DealStage, PendingDeal
from mezzala.save.transfer_bids import bids_by_player, with_bids

PLAYER = 77
JULY = date(2027, 7, 1)


def offer(status, buyer=8, fee=1_500_000):
    coded = SimpleNamespace(label=status, raw=int(status))
    return cast(
        fmsave.TransferOffer,
        SimpleNamespace(
            player_uid=PLAYER, buyer_club_uid=buyer, buyer_club_name=f"Club {buyer}", transfer_date=JULY,
            fee=fee, status=coded,
        ),
    )  # fmt: skip


def test_a_submitted_bid_is_pending_and_an_accepted_one_has_its_fee_agreed():
    bids = bids_by_player([offer(fmsave.TransferOfferStatus.SUBMITTED), offer(fmsave.TransferOfferStatus.CONTRACT, 9)])
    assert [(bid.club_uid, bid.stage, bid.fee) for bid in bids[PLAYER]] == [
        (8, DealStage.BID_SUBMITTED, 1_500_000),
        (9, DealStage.FEE_AGREED, 1_500_000),
    ]


def test_a_bid_gives_its_stage_and_fee_to_the_contract_record_at_the_same_club():
    record = PendingDeal(8, "Club 8", JULY, date(2030, 6, 30), 4_000, DealStage.SIGNED)
    bids = bids_by_player([offer(fmsave.TransferOfferStatus.CONTRACT)])[PLAYER]
    (merged,) = with_bids((record,), bids)
    assert (merged.stage, merged.fee, merged.wage, merged.ends) == (
        DealStage.FEE_AGREED,
        1_500_000,
        4_000,
        date(2030, 6, 30),
    )


def test_a_bid_with_no_contract_record_is_added_as_its_own_move():
    bids = bids_by_player([offer(fmsave.TransferOfferStatus.SUBMITTED)])[PLAYER]
    assert [(move.club_uid, move.stage) for move in with_bids((), bids)] == [(8, DealStage.BID_SUBMITTED)]
