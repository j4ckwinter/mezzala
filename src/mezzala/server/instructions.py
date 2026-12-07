from mezzala.core.availability import INJURY_PRONE_FROM
from mezzala.core.formations import DEFAULT_FORMATION
from mezzala.core.loans import ROTATION_BELOW_SQUAD_LEVEL
from mezzala.core.positions import ACCOMPLISHED_POSITION_RATING, NATURAL_POSITION_RATING
from mezzala.core.reach import REPUTATION_REACH
from mezzala.core.signing import PRE_CONTRACT_MONTHS
from mezzala.core.view import View
from mezzala.tools.find_players import NEAR_MISSES_BELOW
from mezzala.tools.risers import CA_BELOW_SQUAD_LEVEL, TARGET_MAX_AGE

INSTRUCTIONS = f"""\
mezzala reads the manager's Football Manager 27 save and answers squad, formation and transfer questions about it.
Every answer starts with the save's in-game date and club, and when the save file was written (save_written).
mezzala sees only what FM wrote at that save: budgets, transfers or squad changes made in the game since then do not
show until the manager saves again, so say so when an answer looks out of date. Each call checks the save file
and stores a new snapshot when it has changed, so growth compares real snapshots once there are two or more.
Money is in pounds and wages are weekly. Fees are FM's transfer values, because asking prices are not stored in
the save; answers mark them "FM's estimate", and release clauses, which are fixed in the contract, "firm".
Budgets start from FM's monthly finance record (budget_as_of in every answer); the transfer_budget and
wage_headroom every answer gives already take off the fees and wages of moves since that record and of signed
deals, and budget lists each one, marking fees that are estimates. Current and potential ability (CA, PA)
are FM's hidden 1-200 numbers.
Recruitment answers leave out foreign under-18s the club cannot sign yet under FIFA's rule on minors, unless they
turn 18 within about six months; those say when they can join (eligibility).

Which tool for which question:
- Who could I sign? find_players (filters, sorts, near misses when a search is too strict, loan_realistic for
  loans); find_replacement for someone like a given player; risers for players improving fast; performance
  for this season's stats; relegated_clubs for players at clubs that dropped a league.
- What should I buy, within budget? recruitment_plan (free agents, pre-contracts and transfers together),
  shortlist (transfers only), contract_watch (contracts ending, yours and elsewhere), budget (the money).
- What will this deal cost, and will he come? bid_advice: asking price, opening bid, walk-away price, release
  clause, instalments, sell-on, development compensation, expected wage and willingness.
- Who said no? reject_player (with a reason), rejected_players, unreject_player. watch_player, watchlist and
  unwatch_player track targets over time.
- My squad: squad, squad_gaps, compare_formations, league_comparison, wage_review, sell_high, dressing_room,
  fitness, staff_review, player_profile (one player in full, or two side by side).
- Young players: development_plan (who is ready, who to loan, who to focus on), loan_watch (is each loan
  working), development_check (who is growing slower than expected), training_plan (one player), regen_intake.
- Over time: what_changed (since the last save), squad_progress (since the first snapshot), development_check;
  these say so when there is only one snapshot.
- Tactics and matches: squad_profile, positional_fit, tactic_fit (the saved tactic with its roles, or a custom
  shape with roles), next_opponent. The save names the roles of some slots of a saved tactic, in and out of
  possession, but not its instructions; tactic_fit's notes say which slots it had to guess.
- Career: next_job (manager vacancies), league_values (the best-value leagues).

Positions are natural (FM rating {NATURAL_POSITION_RATING}+) or accomplished
({ACCOMPLISHED_POSITION_RATING}-{NATURAL_POSITION_RATING - 1}). Ask the manager which formation they
play if it matters. Tools that take one default to the shape of the first-team tactic saved in the game, even one
none of the formations match, and to {DEFAULT_FORMATION.value} when no saved tactic can be read; the notes say which."""

SPOILER_FREE_INSTRUCTIONS = """
Fog of war is on: the manager does not want to see what FM hides. Ability and potential come as star ratings
(5 stars is the best in the world), and hidden attributes and personality numbers are left out. Never state,
estimate or work back to CA or PA numbers, and talk about players the way FM's coaches and scouts would."""


def instructions_for(view: View) -> str:
    match view:
        case View.FULL:
            return INSTRUCTIONS
        case View.SPOILER_FREE:
            return INSTRUCTIONS + SPOILER_FREE_INSTRUCTIONS


RISERS_DESCRIPTION = f"""\
Players whose current ability is rising fastest.

scope: elsewhere (transfer targets), own (your players) or former (players who have left you, to spot
sales made too early). since is an in-game date; it defaults to the oldest snapshot. With one snapshot,
gains are projected rather than observed. max_fee is in pounds and defaults to the remaining transfer budget;
free agents always qualify. For elsewhere, min_ca defaults to {CA_BELOW_SQUAD_LEVEL} below the level of the current
first eleven and max_age to {TARGET_MAX_AGE}; for own and former there is no floor or age limit unless given."""

FIND_PLAYERS_DESCRIPTION = f"""\
Search every player in the save with filters and a sort. Money is in pounds, wages weekly.
max_wage filters on the wage a player earns now (free agents always pass); max_expected_wage filters on
expected_wage, what he is expected to ask of you, which is usually more.

Sorts: "value for money" puts players valued lowest against similar players first; "above league level"
puts players furthest above their league's first-team median CA first; "position attributes" ranks the
key attributes for the position (combine with max_ca to find attributes ahead of ability); "most
overpaid" ranks wages against similar players.

Who: scope "elsewhere" (default) searches other clubs and free agents, "own" your club, "everyone" the
whole save. position matches players natural or accomplished there (FM rating
{ACCOMPLISHED_POSITION_RATING} or more); natural_only keeps naturals ({NATURAL_POSITION_RATING} or more).
natural_or_accomplished_at adds a second position he must also cover, natural or accomplished, for utility
players such as a right back who can cover centre back.
nationality matches a first or second nationality, such as "Republic of Ireland"; work_permit_free keeps
British and Irish players, who need no UK work permit. free_agents_only and clubs_only keep or leave out
players without a club.

Where: country is where the club plays (Cardiff count as England); division_level is 1 for a country's
top flight, estimated from first-team strength because the save names no leagues; league matches part
of a league's name, such as a club in it. reserves_only keeps players outside their club's first team;
bigger_clubs_only keeps clubs with a higher reputation than yours. within_reach keeps players whose
reputation is at most your club's plus {REPUTATION_REACH} (results show both), so a move is realistic
on paper, though a player may still refuse; set it false for questions like the best players in the world.

Availability: pre_contract_only keeps players you can agree a pre-contract with today: their contract ends
within {PRE_CONTRACT_MONTHS} months to the day; players on loan or at clubs in your own country often refuse
one. The save does not record transfer or loan listing; fringe_only keeps players whose
contract squad status says their club does not count on them (surplus to requirements, fringe player or
emergency backup), the likeliest to be listed or loaned.

Loans: loan_realistic keeps players another club would loan you on terms you can meet, and adds loan_terms:
the playing time his club would want promised (regular starter for a breakthrough prospect, backup for a
player it does not count on, rotation otherwise) against where he would be with you (a regular starter at or
above your best eleven's median CA, rotation within {ROTATION_BELOW_SQUAD_LEVEL} of it). Players his club
counts on (star, important, regular starter) are not available.

Willingness: each player elsewhere gets a verdict (likely, possible or unlikely to agree to join) with
reasons: a reputation well above your club's, a step down in club reputation, a stronger league, ambition, or a
starting place he would give up. It is a guide, not FM's decision.

Output: compact returns compact_players, one short row each (name, age, club, nationality, positions, ability,
potential, value, expected wage, injury proneness and major injuries), instead of the full players list; use
it for long searches. injury_proneness is FM's hidden 1-20 attribute ({INJURY_PRONE_FROM} or more is injury-prone);
major_injuries counts the major injuries in his history. When fewer than {NEAR_MISSES_BELOW} players match,
near_misses groups players who failed only one filter, by that filter, with how far out the closest were;
suggest relaxing that filter rather than reporting an empty search.

Roles: role (an FM role such as "inside forward" or "ball-playing centre-back") adds each player's role score out
of 20 and allows sort "role fit"; side ("left" or "right") lets the score favour the foot the role wants there."""
