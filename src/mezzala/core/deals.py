from mezzala.core.money import format_money
from mezzala.core.players import DealStage, PendingDeal


def optional_day(deal: PendingDeal) -> str:
    return deal.starts.isoformat() if deal.starts else "an unknown date"


def is_settled(deal: PendingDeal) -> bool:
    match deal.stage:
        case DealStage.SIGNED:
            return True
        case DealStage.FEE_AGREED | DealStage.BID_SUBMITTED | DealStage.OFFERED | DealStage.UNKNOWN:
            return False


def describe_move(deal: PendingDeal) -> str:
    club = deal.club_name or "another club"
    fee = format_money(deal.fee)
    match deal.stage:
        case DealStage.SIGNED:
            return f"signed: joins {club} on {optional_day(deal)}"
        case DealStage.FEE_AGREED:
            return f"pending: {club} agreed a fee of {fee}, contract talks under way"
        case DealStage.BID_SUBMITTED:
            return f"pending: {club} bid {fee}, awaiting an answer"
        case DealStage.OFFERED:
            return f"pending: {club} offered a contract from {optional_day(deal)}, competing with other offers"
        case DealStage.UNKNOWN:
            return f"a move to {club} from {optional_day(deal)} (stage not kept in this older snapshot)"
