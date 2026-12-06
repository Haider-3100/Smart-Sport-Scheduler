"""The non-Streamlit part of the interface: turns table rows into the teams and
rules the solver expects, runs the solver, and formats results as rows.

Everything here works with plain lists and dicts, so it can be tested without
opening the app.
"""

import copy

from data import TEAMS, RULES
from league import make_games
from search import solve
from checker import check_schedule, days_by_team
from inputs import find_name, league_problem
from experiments import SETUPS

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ---------- reading table cells ----------

def clean(value):
    """A table cell as stripped text ('' for an empty cell)."""
    if value is None or (isinstance(value, float) and value != value):  # None or NaN
        return ""
    return str(value).strip()


def to_int(value):
    """A table cell as a whole number, or None."""
    try:
        return int(float(clean(value)))
    except ValueError:
        return None


def is_ticked(value):
    """The 'Use' checkbox. An empty cell counts as ticked."""
    return clean(value) == "" or bool(value)


# ---------- teams ----------

def sample_rows():
    """The sample league as table rows."""
    return [{"Use": True, "Team": name, "Conference": team["conf"], "Arena": team["arena"]}
            for name, team in TEAMS.items()]


def teams_from_rows(rows):
    """Returns (teams dict, list of error messages)."""
    teams, errors, arena_spelling = {}, [], {}
    for number, row in enumerate(rows, 1):
        if not is_ticked(row.get("Use")):
            continue
        name = clean(row.get("Team"))
        conf = clean(row.get("Conference"))
        arena = clean(row.get("Arena"))
        if not (name or conf or arena):
            continue  # a blank row

        if not name:
            errors.append(f"Row {number}: the team needs a name.")
        elif name.lower() in [existing.lower() for existing in teams]:
            errors.append(f"Row {number}: {name} appears twice.")
        elif conf not in ("East", "West"):
            errors.append(f"Row {number}: choose East or West for {name}.")
        elif not arena:
            errors.append(f"Row {number}: {name} needs an arena.")
        else:
            # Arenas typed with different capitals are the same arena
            arena = arena_spelling.setdefault(arena.lower(), arena)
            teams[name] = {"conf": conf, "arena": arena}

    if not errors:
        problem = league_problem(teams)
        if problem:
            errors.append(problem)
    return teams, errors


# ---------- rules ----------

def sample_fixed_rows():
    return [{"Home": home, "Away": away, "Meeting": meeting, "Day": day, "Time": tip}
            for (home, away, meeting), (day, tip) in RULES["fixed"]["games"].items()]


def sample_marquee_rows():
    return [{"Home": home, "Away": away, "Meeting": meeting}
            for home, away, meeting in RULES["marquee"]["games"]]


def valid_games(teams):
    """The set of games that exist in this league (empty if the league is invalid)."""
    try:
        return set(make_games(teams))
    except ValueError:
        return set()


def read_game(row, teams, valid):
    """A row's Home, Away and Meeting as a game tuple, or None if there is no such game."""
    home = find_name(clean(row.get("Home")), teams)
    away = find_name(clean(row.get("Away")), teams)
    meeting = to_int(row.get("Meeting"))
    if home is None or away is None or meeting is None:
        return None
    game = (home, away, meeting)
    return game if game in valid else None


def game_text(row):
    return f"{clean(row.get('Home'))} vs {clean(row.get('Away'))} (meeting {clean(row.get('Meeting'))})"


def fixed_games_from_rows(rows, teams, times):
    """Returns ({game: (day, time)}, list of rows that were ignored)."""
    valid = valid_games(teams)
    games, ignored = {}, []
    for row in rows:
        if not (clean(row.get("Home")) or clean(row.get("Away"))):
            continue  # a blank row
        game, day, tip = read_game(row, teams, valid), to_int(row.get("Day")), clean(row.get("Time"))
        if game is None or day is None or day < 1 or tip not in times:
            ignored.append(game_text(row))
        else:
            games[game] = (day, tip)
    return games, ignored


def marquee_games_from_rows(rows, teams):
    """Returns (list of games, list of rows that were ignored)."""
    valid = valid_games(teams)
    games, ignored = [], []
    for row in rows:
        if not (clean(row.get("Home")) or clean(row.get("Away"))):
            continue
        game = read_game(row, teams, valid)
        if game is None:
            ignored.append(game_text(row))
        elif game not in games:
            games.append(game)
    return games, ignored


def build_rules(settings, fixed_rows, marquee_rows, teams, times):
    """Returns (rules dict for the solver, list of ignored game descriptions).

    `settings` holds: daily_limit, rest, back_to_back (each None when the rule is
    off, otherwise its number), no_three_in_row, fixed, marquee (True/False),
    marquee_time, marquee_weekdays (numbers 1-7)."""
    rules = copy.deepcopy(RULES)

    for name in ("daily_limit", "rest", "back_to_back"):
        value = settings[name]
        rules[name]["mode"] = "off" if value is None else "required"
        if value is not None:
            rules[name]["value"] = value

    rules["no_three_in_row"]["mode"] = "required" if settings["no_three_in_row"] else "off"

    ignored = []
    rules["fixed"]["mode"] = "required" if settings["fixed"] else "off"
    rules["fixed"]["games"], bad = fixed_games_from_rows(fixed_rows, teams, times)
    if settings["fixed"]:
        ignored += bad

    rules["marquee"]["mode"] = "required" if settings["marquee"] else "off"
    rules["marquee"]["time"] = settings["marquee_time"]
    rules["marquee"]["weekdays"] = sorted(settings["marquee_weekdays"])
    rules["marquee"]["games"], bad = marquee_games_from_rows(marquee_rows, teams)
    if settings["marquee"]:
        ignored += bad
    return rules, ignored


# ---------- running the solver ----------

def run_solver(teams, days, times, rules, node_limit, switches):
    """Solve and check. `switches` has the keyword arguments of solve().
    Returns a dict with either "error" or the schedule, status, stats and problems."""
    try:
        schedule, status, stats = solve(teams, days, times, rules,
                                        node_limit=node_limit, **switches)
    except ValueError as error:
        return {"error": str(error)}
    problems = check_schedule(schedule, teams, days, times, rules) if schedule else []
    return {"schedule": schedule, "status": status, "stats": stats, "problems": problems}


def compare_setups(teams, days, times, rules, node_limit, on_progress=None):
    """Run the five setups from experiments.py. Returns (rows, error message)."""
    rows = []
    for number, (setup_name, switches) in enumerate(SETUPS):
        if on_progress:
            on_progress(number, setup_name)
        result = run_solver(teams, days, times, rules, node_limit, switches)
        if "error" in result:
            return None, result["error"]
        stats = result["stats"]
        checked = "-" if not result["schedule"] else ("passed" if not result["problems"] else "FAILED")
        rows.append({"Setup": setup_name, "Status": result["status"],
                     "Nodes": stats["nodes"], "Backtracks": stats["backtracks"],
                     "Checks": stats["checks"], "Pruned": stats["pruned"],
                     "Time (s)": round(stats["runtime"], 3), "Checker": checked})
    return rows, None


# ---------- showing results ----------

def schedule_rows(schedule, teams):
    """The schedule as table rows, in order of day and time."""
    rows = []
    for (home, away, meeting), (day, tip) in sorted(schedule.items(), key=lambda item: item[1]):
        rows.append({"Day": day, "Weekday": WEEKDAYS[(day - 1) % 7], "Time": tip,
                     "Home": home, "Away": away, "Meeting": meeting,
                     "Arena": teams[home]["arena"]})
    return rows


def team_summary(schedule, teams):
    """One row per team: games, home games, away games, back-to-backs."""
    all_days = days_by_team(schedule)
    rows = []
    for team in teams:
        played = set(all_days.get(team, []))
        home = sum(1 for game in schedule if game[0] == team)
        rows.append({"Team": team, "Games": len(all_days.get(team, [])),
                     "Home": home, "Away": len(all_days.get(team, [])) - home,
                     "Back-to-backs": sum(1 for d in played if d + 1 in played)})
    return rows
