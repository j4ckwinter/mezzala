from datetime import date

from factory import OTHER_CLUB, eleven, player, snapshot

from mezzala.core.players import ClubFinances, ReleaseClause, ReleaseScope

SKINT = ClubFinances(balance=-500_000, transfer_budget=0, wage_budget_weekly=50_000, wage_payroll_weekly=60_000)
RICH = ClubFinances(
    balance=40_000_000, transfer_budget=5_000_000, wage_budget_weekly=90_000, wage_payroll_weekly=60_000
)


def advice(target, finances=None, **arguments):
    def run(app, **more):
        return app.result("bid_advice", player=target.name, **arguments, **more)

    return snapshot([*eleven(), target], club_finances=finances), run


def test_a_key_player_on_a_long_contract_costs_well_over_his_value(mezzala):
    save, run = advice(player("Key Man", value=2_000_000, squad_status="regular starter",
                              contract_end=date(2030, 6, 30)))  # fmt: skip
    fee = run(mezzala(save))["fee"]
    assert (fee["value"], fee["asking_price"], fee["opening_bid"], fee["walk_away"]) == ("£2.0m", "£3.9m", "£2.9m",
                                                                                          "£4.7m")  # fmt: skip
    assert fee["why"] == [
        "his contract runs to 2030-06-30, so his club is in no hurry",
        "he is regular starter, so his club will want a premium",
    ]


def test_a_fringe_player_in_his_last_year_at_a_club_short_of_money_comes_cheap(mezzala):
    target = player("Spare", value=1_000_000, squad_status="fringe player", contract_end=date(2027, 5, 30))
    save, run = advice(target, {OTHER_CLUB: SKINT})
    result = run(mezzala(save))
    assert result["fee"]["asking_price"] == "£476k"
    assert result["fee"]["why"] == [
        "his contract ends 2027-05-30, inside a year",
        "he is fringe player, so his club should let him go cheaply",
        "Club 2 need the money (balance -£500k)",
    ]
    assert result["instalments"] == "unlikely: Club 2 need the money now (balance -£500k)"


def test_a_rich_club_will_take_instalments(mezzala):
    save, run = advice(player("Target"), {OTHER_CLUB: RICH})
    assert run(mezzala(save))["instalments"] == "realistic: Club 2 are not short of money (balance £40.0m)"


def test_a_club_without_finances_in_the_save_is_unknown(mezzala):
    save, run = advice(player("Target"))
    assert run(mezzala(save))["instalments"] == "unknown: the save holds no finances for Club 2"


def test_a_listing_the_manager_passes_moves_the_price(mezzala):
    save, run = advice(player("Target", value=1_000_000))
    app = mezzala(save)
    listed = run(app, listed="transfer listed")["fee"]
    unavailable = run(app, listed="not for sale")["fee"]
    assert (listed["asking_price"], unavailable["asking_price"]) == ("£750k", "£2.0m")


def test_a_release_clause_is_named_as_a_way_in(mezzala):
    clause = (ReleaseClause(ReleaseScope.ANY, 800_000, None),)
    save, run = advice(player("Clause Man", release_clauses=clause))
    assert run(mezzala(save))["release_clause"] == "£800k: bid this and his club must let him talk to you"


def test_a_sell_on_clause_helps_bring_a_young_players_fee_down(mezzala):
    young, run = advice(player("Young", age=20))
    assert run(mezzala(young))["sell_on_clause"].startswith("realistic")


def test_a_sell_on_clause_is_of_little_use_for_an_older_player(mezzala):
    old, run = advice(player("Old", age=29))
    assert run(mezzala(old))["sell_on_clause"].startswith("of little use: at 29")


def test_an_under_24_leaving_an_english_club_on_a_pre_contract_owes_development_compensation(mezzala):
    target = player("English Kid", age=21, club_country="England", contract_end=date(2026, 12, 15))
    save, run = advice(target)
    result = run(mezzala(save))
    assert result["route"] == "pre-contract"
    assert result["development_compensation"].startswith("he is under 24 and leaving Club 2 at the end of his contract")


def test_a_released_english_youngster_still_owes_development_compensation(mezzala):
    kid = player("Released Kid", age=21, club_country="England")
    app = mezzala(snapshot([*eleven(), kid]))
    app.call("snapshot")
    free = player("Released Kid", age=21, club=None, value=None, wage=None, uid=kid.uid, birth_date=kid.birth_date)
    app.play_to(snapshot([*eleven(), free], game_date=date(2026, 7, 2)))
    result = app.result("bid_advice", player="Released Kid")
    assert (result["route"], result["fee"]) == ("free agent", None)
    assert result["development_compensation"].startswith("he is under 24 and leaving Club 2")


def test_a_transfer_owes_no_development_compensation(mezzala):
    save, run = advice(player("English Kid", age=21, club_country="England"))
    assert run(mezzala(save))["development_compensation"] is None


def test_club_finances_survive_a_restart(mezzala):
    save, run = advice(player("Target"), {OTHER_CLUB: RICH})
    app = mezzala(save)
    app.call("snapshot")
    assert run(app.another_server())["instalments"].startswith("realistic")


def test_contract_watch_and_the_recruitment_plan_warn_of_development_compensation(mezzala):
    squad = [p for p in eleven() if p.position_ratings["stc"] != 20]
    squad.append(player("English Kid", positions=("stc",), age=21, ca=120, club_country="England",
                        contract_end=date(2026, 12, 15), club_nation_id=999))  # fmt: skip
    app = mezzala(snapshot(squad))
    watched = app.result("contract_watch")["pre_contract_targets"][0]["warnings"]
    plans = {plan["position"]: plan for plan in app.result("recruitment_plan")["positions"]}
    for warnings in (watched, plans["striker"]["pick"]["warnings"]):
        assert any(warning.startswith("he is under 24 and leaving Club 2") for warning in warnings)


def test_a_player_out_on_loan_is_priced_by_his_parent_club(mezzala):
    parent = player("Parent Regular", club=7, club_name="Parent FC")
    loanee = player("Loanee", club_name="Borrowers", on_loan=True, loan_parent_club_uid=7)
    finances = {7: SKINT, OTHER_CLUB: RICH}
    result = mezzala(snapshot([*eleven(), parent, loanee], club_finances=finances)).result(
        "bid_advice", player="Loanee"
    )
    assert result["instalments"] == "unlikely: Parent FC need the money now (balance -£500k)"
