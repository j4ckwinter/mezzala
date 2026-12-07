from dataclasses import dataclass

from mezzala.core.budget import (
    SinceRecord,
    WageChange,
    arrivals,
    departures,
    describe_record,
    loan_contributions,
    record_end,
    room_after_deals,
    since_record,
    wage_outlook,
)
from mezzala.core.money import format_money, format_weekly_wage
from mezzala.core.players import Snapshot


@dataclass(frozen=True)
class WageMove:
    name: str
    club: str
    weekly_wage: str
    reason: str


@dataclass(frozen=True)
class BudgetPicture:
    finance_month: str
    transfer_budget: str
    wage_budget: str
    wage_bill: str
    wage_room: str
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
    wage_room_after_signed_deals: str
    wage_room_if_pending_deals_complete: str
    loaned_out_wages_paid_by_other_clubs: str
    notes: list[str]


def wage_move(change: WageChange) -> WageMove:
    player = change.player
    return WageMove(
        player.name, player.club_name or "free agent", format_weekly_wage(change.weekly_wage), change.reason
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
        f"The budgets are out of date: {moves} players have joined or left since {describe_record(snapshot.budget)}. "
        "wage_room_after_signed_deals allows for their wages, but the transfer budget does not include their fees."
    ]


def budget_picture(snapshot: Snapshot, at_record: Snapshot | None) -> BudgetPicture:
    budget = snapshot.budget
    outlook = wage_outlook(snapshot)
    since = None if at_record is None else since_record(snapshot, at_record)
    notes = record_notes(snapshot, since)
    if outlook is not None:
        notes.append(
            f"The wage room after {outlook.after.isoformat()} assumes the board keeps the wage budget at "
            f"{format_weekly_wage(budget.wage_budget_weekly)}; it may set a new one for next season."
        )
    return BudgetPicture(
        finance_month=f"{budget.month:%B %Y}" if budget.month else "unknown",
        transfer_budget=format_money(budget.transfer_remaining),
        wage_budget=format_weekly_wage(budget.wage_budget_weekly),
        wage_bill=format_weekly_wage(budget.wage_payroll_weekly),
        wage_room=format_weekly_wage(budget.wage_headroom_weekly),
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
        wage_room_after_signed_deals=format_weekly_wage(room_after_deals(snapshot, since, with_pending=False)),
        wage_room_if_pending_deals_complete=format_weekly_wage(room_after_deals(snapshot, since, with_pending=True)),
        loaned_out_wages_paid_by_other_clubs=format_weekly_wage(loan_contributions(snapshot)),
        notes=notes,
    )
