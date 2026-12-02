from dataclasses import replace
from datetime import date

from factory import eleven, mine, player, snapshot

GOING_RATE = "about £2,000 p/w (the going rate at clubs like yours in your country)"


def save():
    free = player("Free Agent", positions=("mc",), club=None, value=None, wage=None)
    paid = player("Well Paid", positions=("mc",), wage=9_000)
    return snapshot([*eleven(), free, paid])


def test_find_players_gives_free_agents_the_going_rate(mezzala):
    found = {
        f["player"]["name"]: f for f in mezzala(save()).result("find_players", position="central midfield")["players"]
    }
    assert found["Free Agent"]["expected_wage"] == GOING_RATE


def paid_at_clubs_like_yours(other):
    mids = [mine(f"Mid {wage}", positions=("mc",), wage=wage) for wage in (1_000, 2_000, 3_000, 4_000, 5_000)]
    return snapshot([*eleven(ca=60), *mids, other])


def expected_wage(app, name):
    return {f["player"]["name"]: f for f in app.result("find_players")["players"]}[name]["expected_wage"]


def test_a_player_under_contract_is_expected_to_want_a_raise_on_his_wage_to_move(mezzala):
    app = mezzala(paid_at_clubs_like_yours(player("Well Paid", positions=("mc",), wage=4_000)))
    assert expected_wage(app, "Well Paid") == "about £5,000 p/w (his £4,000 p/w now plus the raise a move takes)"


def test_dropping_to_a_smaller_club_takes_a_bigger_raise(mezzala):
    app = mezzala(paid_at_clubs_like_yours(player("Big Club", positions=("mc",), wage=20_000, club_reputation=9_000)))
    assert expected_wage(app, "Big Club") == (
        "about £45,000 p/w (his £20,000 p/w now plus the raise a move takes, more to drop to a smaller club than "
        "Club 2)"
    )


def test_a_player_paid_below_the_going_rate_is_expected_to_ask_for_it(mezzala):
    app = mezzala(paid_at_clubs_like_yours(player("Cheap", positions=("mc",), wage=500, club_nation_id=999)))
    assert expected_wage(app, "Cheap") == "about £3,000 p/w (the going rate at clubs like yours in your country)"


def test_your_own_player_is_expected_to_cost_what_he_earns(mezzala):
    app = mezzala(paid_at_clubs_like_yours(player("Someone", positions=("mc",))))
    found = {f["player"]["name"]: f for f in app.result("find_players", scope="own")["players"]}
    assert found["Mid 5000"]["expected_wage"] == "£5,000 p/w"


def test_a_free_agent_is_expected_to_ask_for_a_share_of_what_he_last_earned(mezzala):
    star = player("Released Star", positions=("mc",), wage=35_000, reputation=5_500)
    app = mezzala(paid_at_clubs_like_yours(star))
    app.call("snapshot")
    released = replace(star, club_uid=None, club_name=None, club_reputation=None, club_nation_id=None, wage=None)
    app.play_to(replace(paid_at_clubs_like_yours(released), game_date=date(2026, 7, 2)))
    assert expected_wage(app, "Released Star") == (
        "about £21,000 p/w (60% of the £35,000 p/w he earned at Club 2: free agents ask less than they earned, but "
        "their demands follow it)"
    )


def test_a_free_agents_last_contract_is_kept_while_he_stays_unattached(mezzala):
    star = player("Released Star", positions=("mc",), wage=35_000)
    app = mezzala(paid_at_clubs_like_yours(star))
    app.call("snapshot")
    released = replace(star, club_uid=None, club_name=None, club_reputation=None, club_nation_id=None, wage=None)
    app.play_to(replace(paid_at_clubs_like_yours(released), game_date=date(2026, 7, 2)))
    app.play_to(replace(paid_at_clubs_like_yours(released), game_date=date(2026, 8, 2)))
    assert expected_wage(app, "Released Star").startswith("about £21,000 p/w (60% of the £35,000 p/w")


def test_contract_watch_free_agents_carry_the_estimate_too(mezzala):
    squad = [p for p in eleven() if p.position_ratings["mc"] != 20]
    squad += [mine("Weak Mid", positions=("mc",), ca=60), mine("Weak Mid 2", positions=("mc",), ca=60)]
    squad.append(player("Free Agent", positions=("mc",), club=None, value=None, wage=None))
    free = mezzala(snapshot([*squad, *eleven()[:5]])).result("contract_watch")["free_agents"]
    assert free[0]["expected_wage"] == GOING_RATE


def test_replacement_candidates_carry_the_estimate(mezzala):
    squad = [*eleven(), mine("Leaving Mid", positions=("mc",), ca=100)]
    squad.append(player("Free Agent", positions=("mc",), club=None, value=None, wage=None))
    candidates = mezzala(snapshot(squad)).result("find_replacement", player="Leaving Mid")["candidates"]
    assert candidates[0]["expected_wage"] == GOING_RATE


def wage_warning(app, name, **arguments):
    return {f["player"]["name"]: f for f in app.result("find_players", **arguments)["players"]}[name]["wage_warning"]


def test_a_player_paid_more_than_your_top_earner_is_flagged_as_likely_unaffordable(mezzala):
    app = mezzala(paid_at_clubs_like_yours(player("Dear", positions=("mc",), wage=9_000)))
    assert (
        wage_warning(app, "Dear") == "likely unaffordable: he earns £9,000 p/w, more than your top earner's £5,000 p/w"
    )


def test_a_player_paid_within_your_wage_structure_is_not_flagged(mezzala):
    app = mezzala(paid_at_clubs_like_yours(player("Fine", positions=("mc",), wage=4_500)))
    assert wage_warning(app, "Fine") is None


def test_a_free_agent_whose_last_wage_was_above_your_top_earner_is_flagged(mezzala):
    star = player("Released Star", positions=("mc",), wage=35_000)
    app = mezzala(paid_at_clubs_like_yours(star))
    app.call("snapshot")
    released = replace(star, club_uid=None, club_name=None, club_reputation=None, club_nation_id=None, wage=None)
    app.play_to(replace(paid_at_clubs_like_yours(released), game_date=date(2026, 7, 2)))
    assert wage_warning(app, "Released Star") == (
        "likely unaffordable: he earned £35,000 p/w and should ask about £21,000 p/w, more than your top earner's "
        "£5,000 p/w"
    )


def test_recruitment_plan_options_carry_the_wage_warning(mezzala):
    squad = [p for p in eleven() if p.position_ratings["stc"] != 20]
    squad += [mine("Weak Striker", positions=("stc",), ca=70, wage=3_000)]
    squad.append(player("Dear Striker", positions=("stc",), ca=120, wage=9_000, value=100_000))
    plans = {
        plan["position"]: plan
        for plan in mezzala(snapshot(squad)).result("recruitment_plan", weekly_wage_budget=50_000)["positions"]
    }
    assert plans["striker"]["pick"]["warnings"][0] == (
        "likely unaffordable: he earns £9,000 p/w, more than your top earner's £3,000 p/w"
    )


def test_a_free_agent_whose_share_of_his_last_wage_fits_is_not_flagged(mezzala):
    star = player("Released", positions=("mc",), wage=7_000)
    app = mezzala(paid_at_clubs_like_yours(star))
    app.call("snapshot")
    released = replace(star, club_uid=None, club_name=None, club_reputation=None, club_nation_id=None, wage=None)
    app.play_to(replace(paid_at_clubs_like_yours(released), game_date=date(2026, 7, 2)))
    assert wage_warning(app, "Released") is None
