from dataclasses import replace
from datetime import timedelta

from mezzala.core.money import format_weekly_wage
from mezzala.core.players import Player, RejectedPlayer, RejectionReason, Snapshot, is_same_person
from mezzala.core.signing import can_sign_on_pre_contract
from mezzala.core.squad import is_outside_club

REPUTATION_RISE_WORTH_ANOTHER_TRY = 250
NEXT_WINDOW = timedelta(days=120)
WAGE_BUDGET_RISE_WORTH_ANOTHER_TRY = 1.1
WAGE_REJECTIONS_BEFORE_TIGHTENING = 3


def outlook(reason: RejectionReason) -> str:
    match reason:
        case RejectionReason.WONT_MOVE:
            return "never again, unless something changes (worth_another_try says what has)"
        case RejectionReason.FEE | RejectionReason.LOAN_TERMS:
            return "try again next window"
        case RejectionReason.WAGE:
            return "try again if your wages can stretch further"
        case RejectionReason.OTHER:
            return "depends on the note"


def joined_club(entries: list[RejectedPlayer], snapshot: Snapshot) -> list[RejectedPlayer]:
    joined: list[RejectedPlayer] = []
    for entry in entries:
        player = player_in(snapshot, entry)
        if player is not None and not is_outside_club(player, snapshot.club_uid):
            joined.append(entry)
    return joined


def tightened_wage_cap(entries: list[RejectedPlayer], top_wage: int | None) -> int | None:
    refused_over_wages = sum(1 for entry in entries if entry.reason is RejectionReason.WAGE)
    if top_wage is None or refused_over_wages < WAGE_REJECTIONS_BEFORE_TIGHTENING:
        return None
    return top_wage


def is_rejected(player: Player, rejected: list[RejectedPlayer]) -> bool:
    return any(entry.uid == player.uid and entry.birth_date == player.birth_date for entry in rejected)


def without_rejected(snapshot: Snapshot, rejected: list[RejectedPlayer]) -> Snapshot:
    if not rejected:
        return snapshot
    kept = (
        player
        for player in snapshot.players
        if not (is_outside_club(player, snapshot.club_uid) and is_rejected(player, rejected))
    )
    return replace(snapshot, players=tuple(kept))


def player_in(snapshot: Snapshot, entry: RejectedPlayer) -> Player | None:
    return next(
        (player for player in snapshot.players if player.uid == entry.uid and player.birth_date == entry.birth_date),
        None,
    )


def reasons_to_try_again(entry: RejectedPlayer, then: Snapshot, now: Snapshot) -> list[str]:
    before, after = player_in(then, entry), player_in(now, entry)
    if before is None or after is None or not is_same_person(before, after):
        return []
    reasons: list[str] = []
    if after.is_free_agent and not before.is_free_agent:
        reasons.append("he is a free agent now")
    elif after.club_uid != before.club_uid and not (before.is_free_agent or before.on_loan or after.on_loan):
        reasons.append(f"he has moved from {before.club_name or 'no club'} to {after.club_name or 'no club'}")
    if can_sign_on_pre_contract(after, now.game_date) and not can_sign_on_pre_contract(before, then.game_date):
        end = after.contract_end.isoformat() if after.contract_end else "soon"
        reasons.append(f"his contract ends {end}, so you can agree a pre-contract now")
    if now.club_reputation - then.club_reputation >= REPUTATION_RISE_WORTH_ANOTHER_TRY:
        reasons.append(
            f"your club's reputation has risen from {then.club_reputation} to {now.club_reputation} since he said no"
        )
    return reasons + reason_specific(entry, then, now)


def reason_specific(entry: RejectedPlayer, then: Snapshot, now: Snapshot) -> list[str]:
    match entry.reason:
        case RejectionReason.FEE | RejectionReason.LOAN_TERMS:
            if now.game_date - entry.added_on >= NEXT_WINDOW:
                return [f"a new transfer window has probably opened since the {entry.reason.value} stopped the deal"]
            return []
        case RejectionReason.WAGE:
            before, after = then.budget.wage_budget_weekly, now.budget.wage_budget_weekly
            if before and after and after >= before * WAGE_BUDGET_RISE_WORTH_ANOTHER_TRY:
                return [f"your wage budget has risen from {format_weekly_wage(before)} to {format_weekly_wage(after)}"]
            return []
        case RejectionReason.WONT_MOVE | RejectionReason.OTHER:
            return []
