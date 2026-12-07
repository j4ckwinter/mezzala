# Contributor instructions

mezzala is Jack Winter's MCP server for Football Manager 27. It reads a career save with [fmsave](https://github.com/rhiever/fmsave), keeps a snapshot each time the save changes, and answers transfer questions from those snapshots.

## Commands

Use Python 3.12 or newer. On Jack's Mac that is Homebrew's `python3.15`.

- `python3.15 -m venv .venv && .venv/bin/pip install -e ".[dev]"` installs.
- `.venv/bin/ruff format --check src tests && .venv/bin/ruff check src tests` lints and checks formatting.
- `.venv/bin/pyright` type-checks: strict for `src`, standard for `tests`.
- `.venv/bin/pytest -q` runs the tests.
- `.venv/bin/mezzala` runs the server over stdio. `--save` picks a save (default: the newest FM27 save) and `--database` picks where snapshots live (default `~/.mezzala/snapshots.db`).

Run all four checks before committing.

## Releasing

Most players install the Claude Desktop extension, `mezzala.mcpb`, from the latest GitHub release. It is a `uv` bundle: Claude Desktop installs the dependencies from `pyproject.toml`, so the bundle carries only the source.

1. Raise `version` in both `pyproject.toml` and `manifest.json`. A test fails if they differ.
2. `npx @anthropic-ai/mcpb validate manifest.json && npx @anthropic-ai/mcpb pack . mezzala.mcpb` builds the bundle.
3. `gh release create v<version> mezzala.mcpb` publishes it. The asset must keep the name `mezzala.mcpb`, because the README links to the latest release's copy.

## Owners

| Decision | Owner |
| --- | --- |
| What a player and a snapshot hold | `src/mezzala/core/players.py` |
| Turning an fmsave record into a player, and what counts as unreadable | `src/mezzala/save/reader.py` |
| Reading the managed club's staff, first-team tactics (with each slot's in- and out-of-possession role, where the save names one) and mentoring groups | `src/mezzala/save/own_club.py` |
| Which contract record is the signed contract: when a club's newer record overlaps a running one at the same club, the newer is an open offer, because a signed renewal replaces the old record; and which later records at other clubs are moves: one club's record is signed, records at several clubs are competing offers | `src/mezzala/save/contracts.py` |
| The stage and fee a live transfer bid gives a move: submitted is pending, accepted is a fee agreed with contract talks under way | `src/mezzala/save/transfer_bids.py` |
| Reading each player's injury history, current injury and season stats | `src/mezzala/save/player_records.py` |
| Turning fmsave enum names into plain words | `src/mezzala/save/labels.py` |
| Nation names for FM's nation database ids. The save stores none, so `src/mezzala/data/nations.csv` names each id from the clubs the save lists for that nation | `src/mezzala/save/nations.py` |
| Which save sections may fail to read without failing the snapshot | `src/mezzala/save/sections.py` |
| Where FM27 keeps saves, and which one is used by default | `src/mezzala/save/saves.py` |
| When a new snapshot is taken, how long to wait for a save FM is still writing, which earlier snapshot a tool compares with, and which snapshot stands for the finance record | `src/mezzala/save/career.py` |
| How snapshots are stored | `src/mezzala/save/store.py` |
| How the watchlist is stored | `src/mezzala/save/watchlist.py` |
| How rejected players are stored | `src/mezzala/save/rejections.py` |
| Position groups, which FM position codes each covers, and when a player is natural or accomplished in one | `src/mezzala/core/positions.py` |
| Formations and shapes, how many starters each needs, the default formation, and the shape of a saved tactic | `src/mezzala/core/formations.py` |
| Who belongs to the club, who plays for it, what it pays them, depth, leaving dates, squad level, when a player is ageing | `src/mezzala/core/squad.py` |
| Choosing a starting eleven and its cover (a second eleven) for a formation, and how well an eleven fits its places | `src/mezzala/core/lineup.py` |
| Who is injured or banned on a given day, who is injury-prone, and which past injuries were major | `src/mezzala/core/availability.py` |
| Nationality, who needs no UK work permit, and which nations are British or in the EU and EEA | `src/mezzala/core/nationality.py` |
| Which players a club may not sign yet under FIFA's rule on minors (under 18, foreign, not already in the country, and outside the EU and EEA exception for 16 and 17-year-olds), and which of them recruitment answers still show because they turn 18 soon | `src/mezzala/core/eligibility.py` |
| A player's preferred foot and weak foot | `src/mezzala/core/feet.py` |
| FM roles: their key and preferable attributes, which foot suits them, and a player's role score | `src/mezzala/core/roles.py` |
| FM slot codes (DCL, WBR, AMC...): the position and side each stands for; the slots of a saved tactic, and the role that stands in where the save names none mezzala knows | `src/mezzala/core/slots.py` |
| The assignment algorithm the eleven uses (Hungarian, minimum cost) | `src/mezzala/core/assignment.py` |
| How a player can be signed (free agent, pre-contract or transfer) and its fee, when a pre-contract can be agreed, and the warnings that make a signing less likely | `src/mezzala/core/signing.py` |
| Which players a club can realistically sign | `src/mezzala/core/reach.py` |
| What a selling club is likely to ask (asking price, opening bid, walk-away), whether it takes instalments or a sell-on clause, and when development compensation is owed | `src/mezzala/core/bids.py` |
| Whether a club would loan you a player: the playing time it would want promised and where he would be with you | `src/mezzala/core/loans.py` |
| Whether a player elsewhere is likely to agree to join: reputation gap, step down in club, stronger league, ambition, a starting place | `src/mezzala/core/willingness.py` |
| Attribute profiles, how alike two players are, and the key attributes for each position | `src/mezzala/core/profile.py` |
| Projected and observed growth | `src/mezzala/core/growth.py` |
| Derived numbers: comparisons with similar players, league level, which release clause applies | `src/mezzala/core/metrics.py` |
| Which league a club is in, and how a league is named | `src/mezzala/core/leagues.py` |
| Which deal stages are settled, and how each stage is described | `src/mezzala/core/deals.py` |
| When the season's contracts end, who leaves and who joins by then, the wage bill and room that leaves; when a budget may be out of date, which finance record it comes from, who has joined or left since, and the transfer budget and wage room after their fees and wages and signed deals, and after pending deals too | `src/mezzala/core/budget.py` |
| What a move costs: a bid fee from the save, nothing for a free agent or a pre-contract, otherwise FM's value marked as an estimate | `src/mezzala/core/fees.py` |
| Money units and formatting, and how an FM estimate and a firm figure are labelled | `src/mezzala/core/money.py` |
| What wage a player would ask of you: his wage now plus the raise a move takes (more to drop to a smaller club), a free agent's share of his last wage, never below the going rate for his ability at clubs like yours; and when his pay makes him likely unaffordable (above your top earner) | `src/mezzala/core/wages.py` |
| A free agent's last contract: his wage and club at the latest earlier snapshot that had him at a club | `src/mezzala/core/last_contracts.py` |
| How a player is shown in answers | `src/mezzala/core/summary.py` |
| How ability is shown: CA and PA as numbers, or as stars in spoiler-free mode | `src/mezzala/core/view.py` |
| Finding a player by name, and which of several players with the same name is the likeliest | `src/mezzala/core/lookup.py` |
| Which players recruitment answers leave out because they were rejected, what each rejection reason means for trying again, when one is worth another try, when a rejection clears itself (he joined you), and when wage rejections tighten searches | `src/mezzala/core/rejections.py` |
| Each tool's rules | `src/mezzala/tools/`, one module per tool |
| What a player search (find_players) asks for, and the measures it ranks and filters by | `src/mezzala/tools/player_search.py` |
| Which filters a player search applies, each named for its parameter | `src/mezzala/tools/player_filters.py` |
| Registering each tool: its name, parameters and which tool function answers it | `src/mezzala/server/app.py` |
| What Claude is told about mezzala, and tool descriptions built from constants | `src/mezzala/server/instructions.py` |
| Parameter types and defaults, reading the save for a call, and the errors a call can raise | `src/mezzala/server/parameters.py` |
| The shape of each answer, and the save context every answer starts with | `src/mezzala/server/reports.py` |
| How the Claude Desktop extension installs and starts mezzala | `manifest.json`, with `.mcpbignore` for what the bundle leaves out |

## Conventions

- Money is kept in the unit the save stores it in. `money.py` is the only place that converts it to pounds, in both directions.
- CA and PA are FM's hidden current and potential ability, from 1 to 200. Attributes run from 1 to 20.
- `uid` identifies a person within one save. FM can give a deleted person's `uid` to someone new, so matching across snapshots also checks the birth date (`is_same_person`).
- Stored snapshots encode each player as a positional list (`save/store.py`). Snapshots are history that cannot be rebuilt from the save, so a change to that encoding must keep existing rows readable: append new facts, add their defaults to `FACTS_ADDED_LATER`, and raise `CURRENT_FORMAT` so a snapshot in an older format is read again from the save.
- `core/` holds the football rules every tool shares, `tools/` one module per tool, `save/` everything that reads saves or stores snapshots, and `server/` the MCP surface. `core/` and `tools/` take snapshots and return results; only `save/` and `server/` touch fmsave, files, SQLite or MCP, and `core/` never imports from `tools/` or `save/`.
- Tests go through the MCP client (`tests/conftest.py`) with a fake save, so they pin behaviour, not internals.
- Anything shown to the manager that is CA, PA, or derived from them (averages, levels, gains) goes through `core/view.py` with the server's `View`. Under fog of war (`View.SPOILER_FREE`) they become stars, and hidden attributes and personality numbers stay out of answers; personality may still be described in words. `tests/test_fog_of_war.py` calls every tool, so a new tool that needs arguments gets an entry in its `ARGUMENTS`.
- Tools that take a formation accept none and resolve it with `with_formation` in `server/parameters.py`: the saved first-team tactic's shape (a built-in formation when it matches one, else the tactic's own places), else `DEFAULT_FORMATION`, with a note in the answer when the tactic decided. Tools work from a `Shape`, never a `Formation` directly.

## Standards

- Each decision has one owner, listed above. Update the table in the same change that moves or adds one.
- Give every tuning number a name in the module that owns it.
- No comments unless they stop a plausible wrong fix. Tool docstrings are the published tool descriptions and stay.
- Add or update a test with every behaviour change, name it for the behaviour, and break the code once to see it fail.
- One logical change per commit, in Conventional Commits form. No AI attribution lines.

## Committing

Commit each completed change on `main` and push to the private GitHub repository. Making the repository public, publishing a package or a release, or changing Jack's Claude Code settings needs his request.
