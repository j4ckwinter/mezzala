from factory import OTHER_CLUB, eleven, mine, player, snapshot

PASSER = {"passing": 18, "vision": 17, "technique": 16, "tackling": 6, "heading": 5}
DESTROYER = {"tackling": 18, "heading": 17, "strength": 16, "passing": 5, "vision": 6}


def names(app, **arguments):
    found = app.result("find_replacement", **({"on_our_wages": False} | arguments))["candidates"]
    return [candidate["player"]["name"] for candidate in found]


def test_a_player_who_plays_like_the_target_ranks_first(mezzala):
    target = mine("Old Regista", positions=("dm",), age=33, ca=110, attributes=PASSER)
    alike = player("Young Regista", positions=("dm",), ca=110, attributes=PASSER)
    unlike = player("Enforcer", positions=("dm",), ca=110, attributes=DESTROYER)
    app = mezzala(snapshot([*eleven(), target, unlike, alike]))
    assert names(app, player="Old Regista") == ["Young Regista", "Enforcer"]


def test_reasons_name_the_candidates_strongest_attributes_in_words(mezzala):
    target = mine("Old Regista", positions=("dm",), ca=110, attributes=PASSER)
    alike = player("Set Piece Man", positions=("dm",), ca=110, attributes=PASSER | {"free_kick_taking": 19})
    reasons = mezzala(snapshot([target, alike])).result("find_replacement", player="Old Regista", on_our_wages=False)[
        "candidates"
    ][0]
    assert "strongest in free kick taking, passing, vision, technique" in reasons["reasons"][0]


def test_players_at_the_club_or_too_weak_are_left_out(mezzala):
    target = mine("Captain", positions=("dc",), ca=120)
    teammate = mine("Teammate", positions=("dc",), ca=125)
    weak = player("Weak", positions=("dc",), ca=100, age=28)
    young = player("Prospect", positions=("dc",), ca=100, pa=130, age=19)
    app = mezzala(snapshot([target, teammate, weak, young]))
    assert names(app, player="Captain") == ["Prospect"]


def test_the_fee_defaults_to_the_transfer_budget_but_free_agents_always_fit(mezzala):
    target = mine("Captain", positions=("dc",), ca=120)
    cheap = player("Cheap", positions=("dc",), ca=120, value=400_000)
    dear = player("Dear", positions=("dc",), ca=120, value=3_000_000)
    free = player("Free", positions=("dc",), ca=120, club=None, value=None)
    app = mezzala(snapshot([target, cheap, dear, free], transfer_budget=500_000))
    assert sorted(names(app, player="Captain")) == ["Cheap", "Free"]
    assert sorted(names(app, player="Captain", max_fee=5_000_000)) == ["Cheap", "Dear", "Free"]


def test_players_too_famous_to_join_are_left_out_unless_asked(mezzala):
    target = mine("Captain", positions=("dc",), ca=120)
    star = player("Star", positions=("dc",), ca=150, reputation=8_000)
    app = mezzala(snapshot([target, star], club_reputation=5_000))
    assert names(app, player="Captain") == []
    assert names(app, player="Captain", within_reach=False) == ["Star"]


def test_a_name_is_matched_without_accents_and_prefers_the_club(mezzala):
    ours = mine("Alex Gogić", positions=("dc",), ca=120)
    namesake = player("Alex Gogic Jr", positions=("dc",), ca=121, club=OTHER_CLUB)
    report = mezzala(snapshot([ours, namesake])).result("find_replacement", player="alex gogic")
    assert report["target"]["name"] == "Alex Gogić"
    assert report["target"]["club"] == "Paisley"


def test_an_ambiguous_name_lists_the_matches(mezzala):
    app = mezzala(snapshot([player("John Smith", age=24), player("John Smithson", age=29)]))
    outcome = app.call("find_replacement", player="John Smi")
    assert outcome.is_error
    assert "John Smith (24, Club 2)" in outcome.text and "John Smithson (29, Club 2)" in outcome.text


def test_an_unknown_name_is_an_error(mezzala):
    outcome = mezzala(snapshot(eleven())).call("find_replacement", player="Nobody")
    assert outcome.is_error and "No player called 'Nobody'" in outcome.text


def test_a_target_at_another_club_is_not_his_own_replacement(mezzala):
    elsewhere = player("Their Defender", positions=("dc",), ca=120)
    alike = player("Lookalike", positions=("dc",), ca=120)
    app = mezzala(snapshot([*eleven(), elsewhere, alike]))
    assert names(app, player="Their Defender") == ["Lookalike"]


def test_a_player_valued_at_zero_fits_any_budget(mezzala):
    target = mine("Captain", positions=("dc",), ca=120)
    amateur = player("Amateur", positions=("dc",), ca=118, value=0)
    app = mezzala(snapshot([target, amateur], transfer_budget=0))
    report = app.result("find_replacement", player="Captain", on_our_wages=False)
    assert [(c["player"]["name"], c["player"]["value"]) for c in report["candidates"]] == [
        ("Amateur", "£0 (FM's estimate)")
    ]


def test_a_player_valued_at_zero_still_fits_an_overspent_budget(mezzala):
    target = mine("Captain", positions=("dc",), ca=120)
    amateur = player("Amateur", positions=("dc",), ca=118, value=0)
    app = mezzala(snapshot([target, amateur], transfer_budget=-500_000))
    assert names(app, player="Captain") == ["Amateur"]


def test_a_namesake_is_picked_out_by_club(mezzala):
    ours = mine("John Smith", positions=("dc",), ca=120)
    theirs = player("John Smith", positions=("stc",), ca=120, club=OTHER_CLUB)
    alike = player("Lookalike Striker", positions=("stc",), ca=120)
    report = mezzala(snapshot([ours, theirs, alike])).result("find_replacement", player="John Smith", club="Club 2")
    assert report["position"] == "striker"


def test_replacements_stay_within_your_wage_structure_by_default(mezzala):
    squad = [*eleven(wage=3_000), mine("Leaving Mid", positions=("mc",), ca=100, wage=3_000)]
    squad += [player("Affordable Mid", positions=("mc",), ca=100, wage=2_000),
              player("Dear Mid", positions=("mc",), ca=100, wage=6_000)]  # fmt: skip
    app = mezzala(snapshot(squad))
    result = app.result("find_replacement", player="Leaving Mid")
    assert [c["player"]["name"] for c in result["candidates"]] == ["Affordable Mid"]
    assert result["max_expected_wage"] == "£3,000 p/w (your top earner's wage)"
    wider = app.result("find_replacement", player="Leaving Mid", on_our_wages=False)
    assert {c["player"]["name"] for c in wider["candidates"]} == {"Affordable Mid", "Dear Mid"}
