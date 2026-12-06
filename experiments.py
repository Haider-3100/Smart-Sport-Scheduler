"""Runs the five search setups on several test cases and prints a comparison table.

Run it with:  python experiments.py
It also saves the table to results.csv.
"""

import copy
import csv

from data import TEAMS, TIMES, RULES
from search import solve
from checker import check_schedule

NODE_LIMIT = 20_000

# The five setups, each one adding a technique to the one before
SETUPS = [
    ("Plain backtracking", {}),
    ("+ Forward checking", {"forward_checking": True}),
    ("+ MRV", {"forward_checking": True, "mrv": True}),
    ("+ Degree", {"forward_checking": True, "mrv": True,
                  "degree_tie_break": True}),
    ("+ LCV", {"forward_checking": True, "mrv": True,
               "degree_tie_break": True, "lcv": True}),
]

# Teams used for each league size (taken from data.py)
TEAM_NAMES = {
    6: ["Falcons", "Sharks", "Titans", "Wolves", "Panthers", "Storm"],
    8: list(TEAMS),
}

# (label, number of teams, days, rest days on?, back-to-back limit)
CASES = [
    ("6 teams, 40 days", 6, 40, False, 2),
    ("6 teams, 30 days", 6, 30, False, 2),
    ("6 teams, 30 days, rest", 6, 30, True, 2),
    ("6 teams, 26 days", 6, 26, False, 2),
    ("8 teams, 40 days", 8, 40, False, 6),
    ("8 teams, 40 days, b2b 4", 8, 40, False, 4),
]


def make_rules(team_count, rest_on, b2b_limit):
    """Copy the rules from data.py and adjust them for one test case."""
    rules = copy.deepcopy(RULES)
    rules["rest"]["mode"] = "required" if rest_on else "off"
    rules["back_to_back"]["value"] = b2b_limit

    # Keep only fixed and marquee games between teams that are in this league
    names = TEAM_NAMES[team_count]
    rules["fixed"]["games"] = {game: slot for game, slot
                               in rules["fixed"]["games"].items()
                               if game[0] in names and game[1] in names}
    rules["marquee"]["games"] = [game for game in rules["marquee"]["games"]
                                 if game[0] in names and game[1] in names]
    return rules


def run_case(label, team_count, days, rest_on, b2b_limit):
    """Run every setup on one case. Returns a list of result rows."""
    teams = {name: TEAMS[name] for name in TEAM_NAMES[team_count]}
    rules = make_rules(team_count, rest_on, b2b_limit)

    rows = []
    for setup_name, switches in SETUPS:
        schedule, status, stats = solve(teams, days, TIMES, rules,
                                        node_limit=NODE_LIMIT, **switches)
        if schedule:
            problems = check_schedule(schedule, teams, days, TIMES, rules)
            assert not problems, problems  # a solved schedule must be valid
        rows.append([label, setup_name, status, stats["nodes"],
                     stats["backtracks"], stats["checks"], stats["pruned"],
                     round(stats["runtime"], 3)])
    return rows


HEADER = ["Case", "Setup", "Status", "Nodes", "Backtracks",
          "Checks", "Pruned", "Time (s)"]


def print_table(rows):
    widths = [max(len(str(row[i])) for row in [HEADER] + rows)
              for i in range(len(HEADER))]
    for row in [HEADER] + rows:
        print("  ".join(str(value).ljust(width)
                        for value, width in zip(row, widths)))


if __name__ == "__main__":
    all_rows = []
    for case in CASES:
        print("Running", case[0], "...", flush=True)
        all_rows += run_case(*case)

    print()
    print_table(all_rows)
    print(f"\nNode limit per run: {NODE_LIMIT:,}. "
          '"node limit reached" does not mean no schedule exists.')

    with open("results.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(HEADER)
        writer.writerows(all_rows)
    print("Saved to results.csv")
