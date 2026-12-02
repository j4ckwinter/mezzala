from dataclasses import dataclass
from datetime import date, timedelta

from mezzala.core.budget import season_end
from mezzala.core.leagues import club_league
from mezzala.core.players import PastPlayers, Player, Snapshot, is_same_person
from mezzala.core.signing import months_before
from mezzala.core.squad import owned_players, plays_for_club
from mezzala.core.summary import PlayerSummary, summarize
from mezzala.core.view import Rating, View, ability_moved, rating_change

SEASON_LOOKBACK = timedelta(days=300)
MONTHS_IN_SEASON = 12
FULL_MATCH_MINUTES = 90
REGULAR_SHARE = 0.6
SOME_GAMES_SHARE = 0.25
DOING_WELL_RATING = 7.0
STRUGGLING_RATING = 6.6


@dataclass(frozen=True)
class LoanReport:
    player: PlayerSummary
    loan_club: str
    loan_ends: str
    minutes: int
    starts: int
    substitute_appearances: int
    average_rating: float | None
    goals: int
    assists: int
    playing_time: str
    form: str
    ability_change: Rating | None
    since: str | None
    verdict: str


@dataclass(frozen=True)
class LoanWatch:
    season_games: int
    loans: list[LoanReport]
    notes: list[str]


def loaned_out(snapshot: Snapshot) -> list[Player]:
    return [
        player for player in owned_players(snapshot) if player.on_loan and not plays_for_club(player, snapshot.club_uid)
    ]


def season_started(snapshot: Snapshot) -> date:
    end = season_end(snapshot)
    if end is None:
        return snapshot.game_date - SEASON_LOOKBACK
    last_end = end if end < snapshot.game_date else months_before(end, MONTHS_IN_SEASON)
    return last_end + timedelta(days=1)


def season_games(snapshot: Snapshot) -> int:
    started, league = season_started(snapshot), club_league(snapshot)
    return sum(
        1
        for match in snapshot.matches
        if match.played
        and match.competition_id == league
        and snapshot.club_uid in (match.home_club_uid, match.away_club_uid)
        and started <= match.day <= snapshot.game_date
    )


def playing_time(minutes: int, games: int) -> str:
    if games == 0:
        return "the season has not started"
    share = minutes / (games * FULL_MATCH_MINUTES)
    if share >= REGULAR_SHARE:
        return "playing regularly"
    if share >= SOME_GAMES_SHARE:
        return "in and out of the side"
    return "barely playing"


def form(average: float | None) -> str:
    if average is None:
        return "no rated games yet"
    if average >= DOING_WELL_RATING:
        return f"doing well (average rating {average:.2f})"
    if average < STRUGGLING_RATING:
        return f"struggling (average rating {average:.2f})"
    return f"holding his own (average rating {average:.2f})"


def loan_started(player: Player, history: list[PastPlayers]) -> PastPlayers | None:
    earliest: PastPlayers | None = None
    for past in reversed(history):
        then = past.by_uid.get(player.uid)
        if then is None or not is_same_person(then, player) or then.club_uid != player.club_uid or not then.on_loan:
            break
        earliest = past
    return earliest


def verdict(time_on_pitch: str, fell: bool, grew: bool) -> str:
    if time_on_pitch == "barely playing":
        return "not working: he is barely playing, so think about recalling him"
    if fell:
        return "not working: his ability has fallen since the loan began"
    if time_on_pitch == "playing regularly":
        return "working: he is getting regular football"
    if grew:
        return "working: he is growing, though not a regular"
    return "too early to say"


def loan_report(player: Player, history: list[PastPlayers], games: int, view: View) -> LoanReport:
    stats = player.season
    minutes = stats.minutes if stats else 0
    began = loan_started(player, history)
    then = began.by_uid.get(player.uid) if began else None
    gain = None if then is None else player.current_ability - then.current_ability
    time_on_pitch = playing_time(minutes, games)
    return LoanReport(
        summarize(player, view),
        player.club_name or "unknown",
        player.loan_end.isoformat() if player.loan_end else "unknown",
        minutes,
        stats.starts if stats else 0,
        stats.substitute_appearances if stats else 0,
        stats.average_rating if stats else None,
        stats.goals if stats else 0,
        stats.assists if stats else 0,
        time_on_pitch,
        form(stats.average_rating if stats else None),
        None if gain is None else rating_change(view, gain),
        began.game_date.isoformat() if began else None,
        verdict(
            time_on_pitch, visible_change(gain, then, player, view) < 0, visible_change(gain, then, player, view) > 0
        ),
    )


def visible_change(gain: int | None, then: Player | None, now: Player, view: View) -> int:
    if gain is None or then is None or not ability_moved(view, then.current_ability, now.current_ability):
        return 0
    return gain


def loan_watch(snapshot: Snapshot, history: list[PastPlayers], view: View) -> LoanWatch:
    games = season_games(snapshot)
    loans = sorted(loaned_out(snapshot), key=lambda player: player.current_ability, reverse=True)
    notes = [
        f"Playing time compares his minutes this season, in every competition, with your first team's {games} "
        "league games, as a guide to how many his club has played. Ability change is since the first snapshot "
        "that has him at the loan club."
    ]
    if not history:
        notes.append("There is only one snapshot, so ability changes show once the save has been read again later.")
    return LoanWatch(games, [loan_report(player, history, games, view) for player in loans], notes)


def loaned_out_uids(snapshot: Snapshot) -> set[int]:
    return {player.uid for player in loaned_out(snapshot)}


def any_still_on_loan(past: PastPlayers, snapshot: Snapshot) -> bool:
    now = snapshot.by_uid()
    return any(
        then.on_loan and (player := now.get(uid)) is not None and then.club_uid == player.club_uid
        for uid, then in past.by_uid.items()
    )
