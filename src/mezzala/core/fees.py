from dataclasses import dataclass

from mezzala.core.players import PendingDeal, Player


@dataclass(frozen=True)
class Fee:
    amount: int
    estimated: bool


NO_FEE = Fee(0, estimated=False)


def value_estimate(player: Player) -> Fee:
    return Fee(player.value or 0, estimated=True)


def deal_fee(player: Player, deal: PendingDeal) -> Fee:
    if deal.fee is not None:
        return Fee(deal.fee, estimated=False)
    if player.is_free_agent:
        return NO_FEE
    if player.contract_end is not None and deal.starts is not None and player.contract_end < deal.starts:
        return NO_FEE
    return value_estimate(player)


def arrival_fee(before: Player | None, club_uid: int) -> Fee:
    if before is None or before.is_free_agent:
        return NO_FEE
    agreed = [deal for deal in before.moves_lined_up if deal.club_uid == club_uid]
    if agreed:
        return deal_fee(before, agreed[0])
    return value_estimate(before)
