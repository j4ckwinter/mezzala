from dataclasses import replace
from datetime import date

from factory import MY_CLUB, MY_LEAGUE, eleven, mine, snapshot

from mezzala.core.players import Match, SeasonStats
from mezzala.core.view import View


def stats(minutes, starts, rating):
    return SeasonStats(minutes, starts, 0, rating, 2, 1, 1.5, 0.8, 10, 5, 20, 3, 4, 6, 7, 0)


def played(count):
    return tuple(
        Match(date(2026, 8, 1 + n), MY_LEAGUE, MY_CLUB, "Paisley", 9, "Rivals", True, 1, 0, False, 0, 0)
        for n in range(count)
    )


def loaned(name, **fields):
    return mine(name, age=19, on_loan=True, club_uid=9, club_name="Motherwell", loan_parent_club_uid=MY_CLUB,
                loan_end=date(2027, 5, 31), **fields)  # fmt: skip


def season(players, game_date=date(2026, 9, 1)):
    return snapshot([*eleven(), *players], game_date=game_date, matches=played(10))


def test_a_loanee_playing_every_week_and_growing_is_working(mezzala):
    regular = loaned("Regular", ca=90)
    app = mezzala(season([regular], game_date=date(2026, 8, 1)))
    app.call("snapshot")
    app.play_to(season([replace(regular, current_ability=94, season=stats(810, 9, 7.21))]))
    report = app.result("loan_watch")["loans"][0]
    assert (report["loan_club"], report["minutes"], report["playing_time"]) == ("Motherwell", 810, "playing regularly")
    assert (report["ability_change"], report["since"]) == (4, "2026-08-01")
    assert report["form"] == "doing well (average rating 7.21)"
    assert report["verdict"] == "working: he is getting regular football"


def test_a_loanee_who_barely_plays_is_not_working(mezzala):
    benched = loaned("Benched", season=stats(90, 1, 6.5))
    report = mezzala(season([benched])).result("loan_watch")["loans"][0]
    assert report["playing_time"] == "barely playing"
    assert report["verdict"] == "not working: he is barely playing, so think about recalling him"


def test_last_seasons_games_do_not_count_against_a_loanee(mezzala):
    last_season = tuple(
        Match(date(2026, 3, 1 + n), MY_LEAGUE, MY_CLUB, "Paisley", 9, "Rivals", True, 1, 0, False, 0, 0)
        for n in range(20)
    )
    friendlies = tuple(
        Match(date(2026, 7, 1 + n), 77, MY_CLUB, "Paisley", 9, "Rivals", True, 1, 0, False, 0, 0) for n in range(5)
    )
    others = tuple(Match(date(2026, 8, 1 + n), MY_LEAGUE, 8, "A", 9, "B", True, 1, 0, False, 0, 0) for n in range(5))
    save = snapshot([*eleven(), loaned("Regular", season=stats(810, 9, 7.0))], game_date=date(2026, 9, 1),
                    matches=(*last_season, *friendlies, *others, *played(10)))  # fmt: skip
    result = mezzala(save).result("loan_watch")
    assert (result["season_games"], result["loans"][0]["playing_time"]) == (10, "playing regularly")


def test_a_loanee_growing_while_in_and_out_of_the_side_is_working(mezzala):
    rotation = loaned("Rotation", ca=90)
    app = mezzala(season([rotation], game_date=date(2026, 8, 1)))
    app.call("snapshot")
    app.play_to(season([replace(rotation, current_ability=95, season=stats(400, 4, 6.8))]))
    assert app.result("loan_watch")["loans"][0]["verdict"] == "working: he is growing, though not a regular"


def test_a_loanee_in_and_out_of_the_side_is_too_early_to_call(mezzala):
    report = mezzala(season([loaned("Rotation", season=stats(400, 4, 6.8))])).result("loan_watch")["loans"][0]
    assert (report["playing_time"], report["verdict"]) == ("in and out of the side", "too early to say")


def test_loan_watch_leaves_out_players_on_loan_to_you(mezzala):
    borrowed = mine("Borrowed", on_loan=True, loan_parent_club_uid=9)
    assert mezzala(season([borrowed])).result("loan_watch")["loans"] == []


def test_fog_of_war_shows_ability_change_in_stars(mezzala):
    regular = loaned("Regular", ca=90)
    app = mezzala(season([regular], game_date=date(2026, 8, 1)), view=View.SPOILER_FREE)
    app.call("snapshot")
    app.play_to(season([replace(regular, current_ability=110, season=stats(810, 9, 7.21))]))
    assert app.result("loan_watch")["loans"][0]["ability_change"] == "+0.5 stars"


def test_fog_of_war_does_not_reveal_a_fall_too_small_to_show_in_stars(mezzala):
    regular = loaned("Regular", ca=95)
    app = mezzala(season([regular], game_date=date(2026, 8, 1)), view=View.SPOILER_FREE)
    app.call("snapshot")
    app.play_to(season([replace(regular, current_ability=93, season=stats(400, 4, 6.8))]))
    assert app.result("loan_watch")["loans"][0]["verdict"] == "too early to say"
