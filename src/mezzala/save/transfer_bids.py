from collections.abc import Iterable
from dataclasses import replace

import fmsave

from mezzala.core.players import DealStage, PendingDeal


def bid_stage(status: fmsave.TransferOfferStatus) -> DealStage:
    match status:
        case fmsave.TransferOfferStatus.SUBMITTED:
            return DealStage.BID_SUBMITTED
        case fmsave.TransferOfferStatus.CONTRACT:
            return DealStage.FEE_AGREED
        case fmsave.TransferOfferStatus.UNKNOWN:
            return DealStage.UNKNOWN


def bid_deal(offer: fmsave.TransferOffer) -> PendingDeal:
    stage = bid_stage(offer.status.label)
    return PendingDeal(offer.buyer_club_uid, offer.buyer_club_name, offer.transfer_date, None, None, stage, offer.fee)


def bids_by_player(offers: Iterable[fmsave.TransferOffer]) -> dict[int, list[PendingDeal]]:
    found: dict[int, list[PendingDeal]] = {}
    for offer in offers:
        if offer.buyer_club_uid is not None:
            found.setdefault(offer.player_uid, []).append(bid_deal(offer))
    return found


def with_bids(moves: tuple[PendingDeal, ...], bids: list[PendingDeal]) -> tuple[PendingDeal, ...]:
    by_club = {bid.club_uid: bid for bid in bids}
    merged = [
        replace(move, stage=by_club[move.club_uid].stage, fee=by_club[move.club_uid].fee)
        if move.club_uid in by_club
        else move
        for move in moves
    ]
    recorded = {move.club_uid for move in moves}
    return (*merged, *(bid for bid in bids if bid.club_uid not in recorded))
