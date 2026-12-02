from factory import eleven, mine, player, snapshot


def found(app, name, **arguments):
    return {f["player"]["name"]: f for f in app.result("find_players", **arguments)["players"]}[name]


def test_a_youngster_at_a_much_bigger_club_is_unlikely_to_drop_down(mezzala):
    joni = player("Joni", age=21, club_reputation=9_000, squad_status="youngster", first_team=False)
    willing = found(mezzala(snapshot([*eleven(), joni])), "Joni")["willingness"]
    assert willing == {"verdict": "unlikely", "reasons": ["a big step down from Club 2 (club reputation 9000)"]}


def test_a_squad_player_at_a_club_like_yours_is_likely_to_come(mezzala):
    fringe = player("Fringe", squad_status="squad player")
    assert found(mezzala(snapshot([*eleven(), fringe])), "Fringe")["willingness"] == {
        "verdict": "likely",
        "reasons": [],
    }


def test_a_starter_at_a_club_like_yours_might_not_want_to_move(mezzala):
    starter = player("Starter", squad_status="regular starter")
    willing = found(mezzala(snapshot([*eleven(), starter])), "Starter")["willingness"]
    assert willing == {"verdict": "possible", "reasons": ["he is regular starter at Club 2"]}


def test_ambition_a_starting_place_and_a_step_down_add_up(mezzala):
    star = player("Star", squad_status="star player", ambition=17, club_reputation=5_600)
    willing = found(mezzala(snapshot([*eleven(), star])), "Star")["willingness"]
    assert willing["verdict"] == "unlikely"
    assert willing["reasons"] == [
        "a step down from Club 2 (club reputation 5600)",
        "he is ambitious, and your club is no bigger than his",
        "he is star player at Club 2",
    ]


def test_a_player_in_a_stronger_league_is_less_keen(mezzala):
    ours = [mine(f"Ours {n}", ca=80) for n in range(50)]
    theirs = [player(f"Theirs {n}", ca=120, league_id=7) for n in range(50)]
    target = player("Target", league_id=7, ca=100)
    willing = found(mezzala(snapshot([*ours, *theirs, target])), "Target", max_ca=100)["willingness"]
    assert willing == {"verdict": "possible", "reasons": ["he plays in a stronger league than yours"]}


def test_a_free_agent_with_a_modest_reputation_is_likely_to_come(mezzala):
    free = player("Free", club=None, value=None, ambition=20)
    assert found(mezzala(snapshot([*eleven(), free])), "Free")["willingness"]["verdict"] == "likely"


def test_your_own_players_have_no_willingness_verdict(mezzala):
    assert found(mezzala(snapshot(eleven())), "Starter 0", scope="own")["willingness"] is None


def test_compact_rows_give_the_verdict_and_the_main_reason(mezzala):
    joni = player("Joni", club_reputation=9_000)
    row = mezzala(snapshot([joni])).result("find_players", compact=True)["compact_players"][0]
    assert row["willingness"] == "unlikely: a big step down from Club 2 (club reputation 9000)"


def test_recruitment_plan_says_why_a_player_might_refuse_to_join(mezzala):
    squad = [p for p in eleven() if p.position_ratings["stc"] != 20]
    squad += [mine("Weak Striker", positions=("stc",), ca=70)]
    squad.append(player("Starting Striker", positions=("stc",), ca=120, squad_status="regular starter"))
    plans = {plan["position"]: plan for plan in mezzala(snapshot(squad)).result("recruitment_plan")["positions"]}
    assert "he is regular starter at Club 2" in plans["striker"]["pick"]["warnings"]


def test_replacement_candidates_carry_the_willingness_verdict(mezzala):
    squad = [*eleven(), mine("Leaving Mid", positions=("mc",), ca=100)]
    squad.append(player("Big Club Mid", positions=("mc",), ca=100, club_reputation=9_000))
    candidates = mezzala(snapshot(squad)).result("find_replacement", player="Leaving Mid", on_our_wages=False)[
        "candidates"
    ]
    assert candidates[0]["willingness"] == "unlikely: a big step down from Club 2 (club reputation 9000)"
