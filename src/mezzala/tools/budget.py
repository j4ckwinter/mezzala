from dataclasses import dataclass

from mezzala.core.budget import (
    FeeChange,
    MoneyNow,
    SinceRecord,
    WageChange,
    arrivals,
    departures,
    describe_record,
    fees_since_record,
    incoming_fees,
    loan_contributions,
    record_end,
    since_record,
    wage_outlook,
)
from mezzala.core.money import format_fee, format_money, format_weekly_wage
from mezzala.core.players import Snapshot

FEES_NOTE = (
    "transfer_budget is the finance record's figure less the fees for players who joined since it and for signed "
    "deals. A fee marked estimated is FM's transfer value, not the fee paid; the rest are bid fees from the save. "
    "Sales since the record are not added back, because the board decides what share of a sale reaches the budget."
)


@dataclass(frozen=True)
class WageMove:
    name: str
    club: str
    weekly_wage: str
    reason: str


@dataclass(frozen=True)
class FeeMove:
    name: str
    fee: str
    estimated: bool
    reason: str


@dataclass(frozen=True)
class BudgetPicture:
    finance_month: str
    transfer_budget: str
    transfer_budget_in_finance_record: str
    transfer_budget_if_pending_deals_complete: str
    fees_since_record: list[FeeMove]
    fees_for_signed_deals: list[FeeMove]
    fees_for_pending_deals: list[FeeMove]
    wage_budget: str
    wage_bill: str
    wage_room: str
    wage_room_in_finance_record: str
    wage_room_if_pending_deals_complete: str
    after: str | None
    leaving: list[WageMove]
    arriving: list[WageMove]
    wage_bill_after: str
    wage_room_after: str
    record: str
    joined_since_record: list[WageMove]
    left_since_record: list[WageMove]
    moving_out: list[WageMove]
    pending_arrivals: list[WageMove]
    pending_departures: list[WageMove]
    loaned_out_wages_paid_by_other_clubs: str
    notes: list[str]


def wage_move(change: WageChange) -> WageMove:
    player = change.player
    return WageMove(
        player.name, player.club_name or "free agent", format_weekly_wage(change.weekly_wage), change.reason
    )


def fee_move(change: FeeChange) -> FeeMove:
    return FeeMove(
        change.player.name, format_fee(change.fee.amount, change.fee.estimated), change.fee.estimated, change.reason
    )


def record_notes(snapshot: Snapshot, since: SinceRecord | None) -> list[str]:
    end = record_end(snapshot.budget)
    if end is None or snapshot.game_date <= end:
        return []
    if since is None:
        return [
            f"The budgets are from {describe_record(snapshot.budget)}. mezzala has no snapshot from the month "
            "before it, so it cannot tell which deals since then the budgets miss; check FM's finances screen."
        ]
    if not since.joined and not since.left:
        return []
    moves = len(since.joined) + len(since.left)
    return [
        f"{moves} players have joined or left since {describe_record(snapshot.budget)}. transfer_budget and "
        "wage_room allow for their fees and wages; the figures in the finance record do not."
    ]


def budget_picture(snapshot: Snapshot, at_record: Snapshot | None, money: MoneyNow) -> BudgetPicture:
    budget = snapshot.budget
    outlook = wage_outlook(snapshot)
    since = None if at_record is None else since_record(snapshot, at_record)
    notes = [FEES_NOTE, *record_notes(snapshot, since)]
    if outlook is not None:
        notes.append(
            f"The wage room after {outlook.after.isoformat()} assumes the board keeps the wage budget at "
            f"{format_weekly_wage(budget.wage_budget_weekly)}; it may set a new one for next season."
        )
    return BudgetPicture(
        finance_month=f"{budget.month:%B %Y}" if budget.month else "unknown",
        transfer_budget=format_money(money.transfer_budget),
        transfer_budget_in_finance_record=format_money(budget.transfer_remaining),
        transfer_budget_if_pending_deals_complete=format_money(money.transfer_budget_if_pending_complete),
        fees_since_record=[fee_move(change) for change in fees_since_record(snapshot, at_record)] if at_record else [],
        fees_for_signed_deals=[fee_move(change) for change in incoming_fees(snapshot, settled=True)],
        fees_for_pending_deals=[fee_move(change) for change in incoming_fees(snapshot, settled=False)],
        wage_budget=format_weekly_wage(budget.wage_budget_weekly),
        wage_bill=format_weekly_wage(budget.wage_payroll_weekly),
        wage_room=format_weekly_wage(money.wage_room),
        wage_room_in_finance_record=format_weekly_wage(budget.wage_headroom_weekly),
        wage_room_if_pending_deals_complete=format_weekly_wage(money.wage_room_if_pending_complete),
        after=outlook.after.isoformat() if outlook else None,
        leaving=[wage_move(change) for change in outlook.leaving] if outlook else [],
        arriving=[wage_move(change) for change in outlook.arriving] if outlook else [],
        wage_bill_after=format_weekly_wage(outlook.bill if outlook else None),
        wage_room_after=format_weekly_wage(outlook.room if outlook else None),
        record=describe_record(budget),
        joined_since_record=[wage_move(change) for change in since.joined] if since else [],
        left_since_record=[wage_move(change) for change in since.left] if since else [],
        moving_out=[wage_move(change) for change in departures(snapshot, settled=True)],
        pending_arrivals=[wage_move(change) for change in arrivals(snapshot, settled=False)],
        pending_departures=[wage_move(change) for change in departures(snapshot, settled=False)],
        loaned_out_wages_paid_by_other_clubs=format_weekly_wage(loan_contributions(snapshot)),
        notes=notes,
    )
