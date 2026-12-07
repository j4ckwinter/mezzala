from datetime import date

from factory import MY_NATION, OTHER_CLUB, eleven, mine, player, snapshot

from mezzala.core.players import Injury, ReleaseClause, ReleaseScope
from mezzala.core.view import View

OTHER_NATION = 139


def names(app, **arguments):
    return [found["player"]["name"] for found in app.result("find_players", **arguments)["players"]]


def peers(count, **fields):
    return [player(f"Peer {n}", **fields) for n in range(count)]


def test_the_best_players_elsewhere_come_first_and_the_club_is_left_out(mezzala):
    squad = [*eleven(), mine("Our Star", ca=170), player("Their Star", ca=160), player("Decent", ca=130)]
    assert names(mezzala(snapshot(squad)), limit=2) == ["Their Star", "Decent"]


def test_own_scope_searches_the_club(mezzala):
    squad = [*eleven(), mine("Our Star", ca=170), player("Their Star", ca=160)]
    assert names(mezzala(snapshot(squad)), scope="own", limit=1) == ["Our Star"]


def test_free_agents_only(mezzala):
    squad = [*eleven(), player("Free", club=None, value=None), player("Signed")]
    assert names(mezzala(snapshot(squad)), free_agents_only=True) == ["Free"]


def test_a_fee_cap_keeps_free_and_zero_valued_players(mezzala):
    squad = [player("Dear", value=3_000_000), player("Cheap", value=400_000), player("Free", club=None, value=None),
             player("Amateur", value=0)]  # fmt: skip
    assert sorted(names(mezzala(snapshot(squad)), max_fee=500_000)) == ["Amateur", "Cheap", "Free"]


def test_value_for_money_puts_the_undervalued_first(mezzala):
    squad = [*peers(25, ca=120, age=24, value=1_000_000), player("Bargain", ca=120, age=24, value=200_000)]
    found = mezzala(snapshot(squad)).result("find_players", sort_by="value for money")["players"][0]
    assert (found["player"]["name"], found["value_vs_similar_players"]) == ("Bargain", "0.20x")


def test_above_league_level_finds_players_too_good_for_their_division(mezzala):
    lower = [player(f"Lower {n}", ca=100, league_id=7) for n in range(50)]
    upper = [player(f"Upper {n}", ca=150, league_id=8) for n in range(50)]
    squad = [*lower, *upper, player("Big Fish", ca=140, league_id=7), player("Upper Star", ca=155, league_id=8)]
    found = mezzala(snapshot(squad)).result("find_players", sort_by="above league level", limit=1)["players"][0]
    assert (found["player"]["name"], found["above_league_level"]) == ("Big Fish", 40.0)


def test_position_attributes_find_strong_attributes_behind_low_ability(mezzala):
    finisher = {"finishing": 18, "off_the_ball": 17, "composure": 16, "first_touch": 16, "anticipation": 16}
    squad = [
        player("Raw Finisher", positions=("stc",), ca=95, attributes=finisher),
        player("Average Striker", positions=("stc",), ca=95),
        player("Good Striker", positions=("stc",), ca=150),
    ]
    found = names(mezzala(snapshot(squad)), position="striker", max_ca=100, sort_by="position attributes")
    assert found == ["Raw Finisher", "Average Striker"]


def clause(scope, fee):
    return (ReleaseClause(scope, fee, None),)


def test_only_release_clauses_that_apply_to_the_club_count(mezzala):
    squad = [
        player("Domestic Clause", club_nation_id=MY_NATION, release_clauses=clause(ReleaseScope.DOMESTIC, 300_000)),
        player(
            "Foreign Clause Abroad", club_nation_id=OTHER_NATION, release_clauses=clause(ReleaseScope.FOREIGN, 400_000)
        ),
        player(
            "Foreign Clause At Home", club_nation_id=MY_NATION, release_clauses=clause(ReleaseScope.FOREIGN, 100_000)
        ),
        player("Big Clause", release_clauses=clause(ReleaseScope.ANY, 9_000_000)),
        player(
            "Domestic Clause Abroad", club_nation_id=OTHER_NATION, release_clauses=clause(ReleaseScope.DOMESTIC, 50_000)
        ),
    ]
    found = names(mezzala(snapshot(squad)), max_release_clause=1_000_000, sort_by="lowest release clause")
    assert found == ["Domestic Clause", "Foreign Clause Abroad"]


def test_youth_contracts_reserves_and_bigger_clubs_can_be_required(mezzala):
    squad = [
        player("Youth Deal", youth_contract=True),
        player("Reserve At Big Club", first_team=False, club_reputation=8_000),
        player("Starter At Big Club", first_team=True, club_reputation=8_000),
        player("Reserve At Small Club", first_team=False, club_reputation=3_000),
    ]
    app = mezzala(snapshot(squad, club_reputation=5_000))
    assert names(app, youth_contract_only=True) == ["Youth Deal"]
    assert names(app, reserves_only=True, bigger_clubs_only=True) == ["Reserve At Big Club"]


def test_famous_players_appear_only_when_reach_is_off(mezzala):
    squad = [player("World Star", ca=190, reputation=9_500), player("Local", ca=110)]
    app = mezzala(snapshot(squad))
    assert names(app) == ["Local"]
    assert names(app, within_reach=False, limit=1) == ["World Star"]


def test_contracts_ending_soon(mezzala):
    squad = [player("Ending", contract_end=date(2027, 5, 31)), player("Settled", contract_end=date(2030, 6, 30))]
    assert names(mezzala(snapshot(squad)), contract_ending_within_months=12) == ["Ending"]


def test_most_overpaid_ranks_wages_against_similar_players(mezzala):
    squad = [*peers(25, ca=110, age=27, wage=2_000), player("Fat Cat", ca=110, age=27, wage=9_000)]
    assert names(mezzala(snapshot(squad)), sort_by="most overpaid", limit=1) == ["Fat Cat"]


def test_age_and_potential_filters_find_young_high_potential_players(mezzala):
    squad = [player("Wonderkid", age=17, ca=90, pa=175), player("Old Pro", age=31, ca=140, pa=141),
             player("Ordinary Kid", age=17, ca=80, pa=120)]  # fmt: skip
    assert names(mezzala(snapshot(squad)), max_age=18, min_pa=160) == ["Wonderkid"]


def test_players_without_a_market_value_are_not_called_good_value(mezzala):
    squad = [
        *peers(25, ca=120, age=24, value=1_000_000),
        player("Bargain", ca=120, age=24, value=500_000),
        player("Free Agent", ca=120, age=24, club=None, value=None),
        player("Amateur", ca=120, age=24, value=0),
    ]
    found = mezzala(snapshot(squad)).result("find_players", sort_by="value for money", limit=30)["players"]
    assert found[0]["player"]["name"] == "Bargain"
    assert {f["player"]["name"]: f["value_vs_similar_players"] for f in found}["Amateur"] == "unknown"


def test_a_player_elsewhere_whose_loan_ends_is_not_a_contract_ending(mezzala):
    squad = [
        player(
            "Loan Ending",
            on_loan=True,
            loan_parent_club_uid=9,
            loan_end=date(2027, 5, 31),
            contract_end=date(2030, 6, 30),
        ),
        player("Contract Ending", contract_end=date(2027, 5, 31)),
        mine(
            "Our Loanee",
            on_loan=True,
            loan_parent_club_uid=9,
            loan_end=date(2027, 5, 31),
            contract_end=date(2030, 6, 30),
        ),
    ]
    app = mezzala(snapshot(squad))
    assert names(app, contract_ending_within_months=12) == ["Contract Ending"]
    assert names(app, scope="own", contract_ending_within_months=12) == ["Our Loanee"]


def test_a_wage_cap_judges_players_elsewhere_by_their_contract_not_their_loan_deal(mezzala):
    squad = [
        player("Loaned Star", wage=20_000, on_loan=True, loan_parent_club_uid=9, loan_wage=0),
        player("Affordable", wage=3_000),
        player("Unknown Wage", wage=None),
    ]
    assert names(mezzala(snapshot(squad)), max_wage=5_000) == ["Affordable"]


def test_our_loan_players_are_judged_on_what_we_pay_them(mezzala):
    loanee = mine("Our Loanee", ca=110, age=27, wage=12_500, on_loan=True, loan_parent_club_uid=9, loan_wage=2_000)
    squad = [*peers(25, ca=110, age=27, wage=2_000), loanee]
    found = mezzala(snapshot(squad)).result("find_players", scope="own")["players"][0]
    assert found["wage_vs_similar_players"] == "1.00x"
    assert (found["player"]["wage"], found["player"]["wage_while_on_loan"]) == ("£12,500 p/w", "£2,000 p/w")


def test_wonderkids_are_valued_against_other_wonderkids(mezzala):
    squad = [
        *peers(25, age=17, ca=90, pa=170, value=20_000_000),
        *peers(25, age=17, ca=90, pa=110, value=300_000),
        player("Cheap Wonderkid", age=17, ca=90, pa=170, value=8_000_000),
        player("Ordinary Kid", age=17, ca=90, pa=110, value=300_000),
    ]
    found = mezzala(snapshot(squad)).result("find_players", sort_by="value for money", limit=60)["players"]
    ratios = {f["player"]["name"]: f["value_vs_similar_players"] for f in found}
    assert (ratios["Cheap Wonderkid"], ratios["Ordinary Kid"]) == ("0.40x", "1.00x")
    assert found[0]["player"]["name"] == "Cheap Wonderkid"


def test_a_nominal_value_is_not_treated_as_a_bargain(mezzala):
    squad = [*peers(25, ca=125, age=26, value=2_000_000), player("Token Value", ca=125, age=26, value=10_000)]
    found = mezzala(snapshot(squad)).result("find_players", sort_by="value for money", limit=30)["players"]
    assert {f["player"]["name"]: f["value_vs_similar_players"] for f in found}["Token Value"] == "unknown"


def test_an_expired_domestic_release_clause_no_longer_counts(mezzala):
    expired = (ReleaseClause(ReleaseScope.DOMESTIC, 200_000, date(2026, 6, 1)),)
    live = (ReleaseClause(ReleaseScope.DOMESTIC, 300_000, date(2027, 6, 1)),)
    squad = [player("Expired", release_clauses=expired), player("Live", release_clauses=live)]
    assert names(mezzala(snapshot(squad)), max_release_clause=1_000_000) == ["Live"]


def test_free_agents_pass_a_wage_cap_because_their_wage_is_still_to_agree(mezzala):
    squad = [player("Free", club=None, value=None, wage=None), player("Too Dear", wage=9_000)]
    assert names(mezzala(snapshot(squad)), max_wage=5_000) == ["Free"]


def test_an_expected_wage_cap_judges_players_by_what_they_would_ask_not_what_they_earn(mezzala):
    squad = [player("Asks Too Much", wage=4_000), player("Asks Little", wage=3_000)]
    app = mezzala(snapshot(squad))
    assert names(app, max_wage=4_500) == ["Asks Too Much", "Asks Little"]
    assert names(app, max_expected_wage=4_500) == ["Asks Little"]


def test_the_search_description_says_which_wage_each_cap_filters_on():
    from mezzala.server.instructions import FIND_PLAYERS_DESCRIPTION

    assert "max_wage filters on the wage a player earns now" in FIND_PLAYERS_DESCRIPTION
    assert "max_expected_wage filters on\nexpected_wage" in FIND_PLAYERS_DESCRIPTION


def test_low_valued_peers_still_count_when_judging_value(mezzala):
    squad = [
        *peers(13, ca=105, age=25, value=40_000),
        *peers(14, ca=105, age=25, value=120_000),
        player("Middling", ca=105, age=25, value=60_000),
    ]
    found = mezzala(snapshot(squad)).result("find_players", sort_by="value for money", limit=30)["players"]
    assert {f["player"]["name"]: f["value_vs_similar_players"] for f in found}["Middling"] == "0.67x"


def test_our_players_out_on_loan_cost_us_their_wage_less_the_loan_clubs_share(mezzala):
    away = player("Away", ca=80, age=19, club=OTHER_CLUB, wage=700, on_loan=True, loan_parent_club_uid=1, loan_wage=175)
    squad = [*peers(25, ca=80, age=19, wage=525), away]
    found = mezzala(snapshot(squad)).result("find_players", scope="own")["players"][0]
    assert found["wage_vs_similar_players"] == "1.00x"


def test_fringe_only_keeps_players_their_club_does_not_count_on(mezzala):
    squad = [*eleven(), player("Surplus", squad_status="surplus to requirements"),
             player("Fringe", squad_status="fringe player"), player("Starter", squad_status="regular starter"),
             player("Number Two Keeper", squad_status="backup"), player("No Contract Status")]  # fmt: skip
    result = mezzala(snapshot(squad)).result("find_players", fringe_only=True)
    assert {found["player"]["name"] for found in result["players"]} == {"Surplus", "Fringe"}
    assert {found["squad_status"] for found in result["players"]} == {"surplus to requirements", "fringe player"}


def test_position_includes_accomplished_players_unless_natural_only(mezzala):
    from dataclasses import replace

    central = player("Central Mid", positions=("mc",))
    central = replace(central, position_ratings={**central.position_ratings, "amr": 16})
    squad = [*eleven(), central, player("Right Winger", positions=("amr",))]
    app = mezzala(snapshot(squad))
    names = {found["player"]["name"] for found in app.result("find_players", position="right wing")["players"]}
    natural = app.result("find_players", position="right wing", natural_only=True)["players"]
    assert names == {"Central Mid", "Right Winger"}
    assert [found["player"]["name"] for found in natural] == ["Right Winger"]


def test_clubs_only_leaves_out_free_agents(mezzala):
    squad = [*eleven(), player("Signed"), player("Unattached", club=None, value=None)]
    result = mezzala(snapshot(squad)).result("find_players", clubs_only=True)
    assert [found["player"]["name"] for found in result["players"]] == ["Signed"]


def test_results_show_both_reputations_behind_within_reach(mezzala):
    outcome = mezzala(snapshot([*eleven(), player("Target", reputation=5_600, club_reputation=6_100)])).call(
        "find_players"
    )
    found = outcome.data["result"]["players"][0]
    assert (found["reputation"], found["club_reputation"]) == (5_600, 6_100)
    assert outcome.data["context"]["club_reputation"] == 5_000


def test_compact_returns_one_short_row_per_player_instead_of_the_full_entries(mezzala):
    result = mezzala(snapshot([*eleven(), player("Short", nationalities=("Wales",))])).result(
        "find_players", compact=True
    )
    assert result["players"] == []
    assert result["compact_players"] == [{
        "name": "Short", "age": 25, "club": "Club 2", "nationality": "Wales", "positions": "DC",
        "current_ability": 100, "potential_ability": 110, "value": "£500k (FM's estimate)",
        "expected_wage": "about £2,500 p/w (his £2,000 p/w now plus the raise a move takes)", "wage_warning": None,
        "eligibility": None,
        "injury_proneness": 10, "major_injuries": 0, "willingness": "likely", "loan_terms": None,
    }]  # fmt: skip


def test_the_full_entries_are_the_default(mezzala):
    result = mezzala(snapshot([*eleven(), player("Full")])).result("find_players")
    assert result["compact_players"] == [] and result["players"][0]["player"]["name"] == "Full"


INSIDE_FORWARD = {"dribbling": 16, "finishing": 16, "first_touch": 16, "technique": 16, "off_the_ball": 16,
                  "acceleration": 16, "agility": 16}  # fmt: skip


def test_role_adds_a_role_score_and_role_fit_sorts_by_it(mezzala):
    squad = [*eleven(), player("Ordinary", positions=("aml",)),
             player("Inside Forward", positions=("aml",), attributes=INSIDE_FORWARD)]  # fmt: skip
    result = mezzala(snapshot(squad)).result("find_players", role="IF", sort_by="role fit")
    assert [found["player"]["name"] for found in result["players"]] == ["Inside Forward", "Ordinary"]
    assert result["players"][0]["role_score"] > result["players"][1]["role_score"]


def test_side_favours_the_foot_the_role_wants_there(mezzala):
    righty = player("Righty", positions=("aml",), attributes=INSIDE_FORWARD, left_foot=5, right_foot=20)
    lefty = player("Lefty", positions=("aml",), attributes=INSIDE_FORWARD, left_foot=20, right_foot=5)
    left = mezzala(snapshot([*eleven(), lefty, righty])).result(
        "find_players", role="inside forward", side="left", sort_by="role fit"
    )
    assert [found["player"]["name"] for found in left["players"]] == ["Righty", "Lefty"]


def test_role_fit_needs_a_role_and_a_role_mezzala_knows(mezzala):
    app = mezzala(snapshot(eleven()))
    assert "needs a role" in app.call("find_players", sort_by="role fit").text
    assert "is not a role mezzala knows" in app.call("find_players", role="luxury player").text


def test_a_second_position_keeps_utility_players_who_also_cover_it(mezzala):
    squad = [
        player("Right Back Only", positions=("dr",)),
        player("Right Back And Centre Back", positions=("dr", "dc")),
        player("Centre Back Only", positions=("dc",)),
    ]
    found = names(mezzala(snapshot(squad)), position="right back", natural_or_accomplished_at="centre back")
    assert found == ["Right Back And Centre Back"]


def test_compact_rows_show_injury_proneness_and_major_injuries(mezzala):
    history = (Injury(date(2025, 3, 1), "major", "in match"), Injury(date(2025, 9, 1), "slight", "in training"),
               Injury(date(2026, 1, 1), "major", "in match"))  # fmt: skip
    fragile = player("Fragile", injuries=history, attributes={"injury_proneness": 14})
    row = mezzala(snapshot([fragile])).result("find_players", compact=True)["compact_players"][0]
    assert (row["injury_proneness"], row["major_injuries"]) == (14, 2)


def test_fog_of_war_leaves_injury_proneness_out_of_search_results(mezzala):
    fragile = player("Fragile", attributes={"injury_proneness": 14})
    app = mezzala(snapshot([fragile]), view=View.SPOILER_FREE)
    assert app.result("find_players", compact=True)["compact_players"][0]["injury_proneness"] is None


def test_a_search_with_too_few_matches_lists_near_misses_by_the_one_filter_they_failed(mezzala):
    squad = [
        player("Wage 300 Over", wage=5_300),
        player("Wage 100 Over", wage=5_100),
        player("Too Old", wage=2_000, age=34),
        player("Fails Twice", wage=9_000, age=34),
    ]
    result = mezzala(snapshot(squad)).result("find_players", max_wage=5_000, max_age=30)
    assert result["matched"] == 0
    assert result["near_misses"] == [
        {"missed_only": "max_wage", "players": 2, "missed_by_at_most": "£300 p/w",
         "closest": ["Wage 100 Over (Club 2): £100 p/w out", "Wage 300 Over (Club 2): £300 p/w out"]},
        {"missed_only": "max_age", "players": 1, "missed_by_at_most": "4 years",
         "closest": ["Too Old (Club 2): 4 years out"]},
    ]  # fmt: skip


def test_a_search_with_enough_matches_lists_no_near_misses(mezzala):
    squad = [player(f"Fine {n}", wage=2_000) for n in range(3)] + [player("Over", wage=5_100)]
    assert mezzala(snapshot(squad)).result("find_players", max_wage=5_000)["near_misses"] == []
