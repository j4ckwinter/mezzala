from factory import eleven, player, snapshot


def loan_market():
    return snapshot([
        *eleven(),
        player("Prospect", ca=105, squad_status="breakthrough prospect"),
        player("Weak Prospect", ca=85, squad_status="breakthrough prospect"),
        player("Youngster", ca=92, squad_status="youngster"),
        player("Key Man", ca=110, squad_status="regular starter"),
        player("Spare", ca=70, squad_status="fringe player"),
        player("Free", ca=100, club=None, value=None),
        player("Already Loaned", ca=100, squad_status="youngster", on_loan=True, loan_parent_club_uid=9),
    ])  # fmt: skip


def test_a_loan_search_keeps_players_whose_clubs_would_accept_the_playing_time_you_can_offer(mezzala):
    found = mezzala(loan_market()).result("find_players", loan_realistic=True)["players"]
    assert [f["player"]["name"] for f in found] == ["Prospect", "Youngster", "Spare"]


def test_loan_terms_show_the_promise_needed_and_where_he_would_be_with_you(mezzala):
    found = mezzala(loan_market()).result("find_players", loan_realistic=True)["players"]
    assert found[0]["loan_terms"] == {
        "available": True,
        "promise_needed": "regular starter",
        "he_would_be_with_you": "regular starter",
        "realistic": True,
    }


def test_a_prospect_who_would_not_start_for_you_is_a_near_miss_on_loan_terms(mezzala):
    squad = [*eleven(), player("Weak Prospect", ca=85, squad_status="breakthrough prospect")]
    result = mezzala(snapshot(squad)).result("find_players", loan_realistic=True)
    assert result["near_misses"][0]["missed_only"] == "loan_realistic"
    assert result["near_misses"][0]["closest"] == ["Weak Prospect (Club 2)"]


def test_compact_loan_rows_explain_the_terms_in_one_line(mezzala):
    rows = mezzala(loan_market()).result("find_players", loan_realistic=True, compact=True)["compact_players"]
    assert rows[1]["loan_terms"] == "realistic: his club would want rotation, he would be rotation with you"


def test_loan_terms_are_left_out_of_ordinary_searches(mezzala):
    found = mezzala(loan_market()).result("find_players")["players"]
    assert {f["loan_terms"] for f in found} == {None}
