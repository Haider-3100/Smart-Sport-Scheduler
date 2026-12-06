"""Run this file: python main.py"""

from data import TEAMS, DAYS, TIMES, RULES
from league import build_league
from search import solve
from checker import check_schedule
from inputs import choose_teams, ask_rules

# Search switches (True = on)
USE_FORWARD_CHECKING = True  # False runs plain backtracking
USE_MRV = True               # needs forward checking
USE_DEGREE = True            # tie-break for MRV
USE_LCV = True               # needs forward checking


def ask_days(teams, times, rules):
    """Keep asking until the number of days is usable. Enter keeps the default."""
    while True:
        text = input(f"Number of days in the season [{DAYS}]: ").strip()
        if text == "":
            days = DAYS
        elif text.isdigit():
            days = int(text)
        else:
            print("Please enter a whole number.")
            continue

        try:
            build_league(teams, days, times, rules)  # raises if the season is too short
        except ValueError as error:
            print(error)
            continue
        return days


def print_schedule(schedule, teams):
    for (home, away, _), (day, tip) in sorted(schedule.items(), key=lambda item: item[1]):
        print(f"Day {day:2} {tip}: {home} vs {away} @ {teams[home]['arena']}")


def print_report(status, stats):
    def on_off(switch):
        return "on" if switch else "off"

    print("Forward checking:", on_off(USE_FORWARD_CHECKING))
    print("MRV:", on_off(USE_MRV))
    print("Degree tie-break:", on_off(USE_DEGREE))
    print("LCV:", on_off(USE_LCV))
    print("Status:", status)
    print("Nodes:", stats["nodes"])
    print("Backtracks:", stats["backtracks"])
    print("Constraint checks:", stats["checks"])
    print("Pruned values:", stats["pruned"])
    print(f"Runtime: {stats['runtime']:.4f} s")


def main():
    teams = choose_teams(TEAMS)  # TEAMS is the sample list
    rules = ask_rules(RULES, teams, TIMES)
    days = ask_days(teams, TIMES, rules)

    print("Solving...")
    try:
        schedule, status, stats = solve(
            teams, days, TIMES, rules,
            forward_checking=USE_FORWARD_CHECKING, mrv=USE_MRV,
            degree_tie_break=USE_DEGREE, lcv=USE_LCV)
    except ValueError as error:  # for example, two fixed games clash
        raise SystemExit(error)

    if schedule:
        print_schedule(schedule, teams)
        problems = check_schedule(schedule, teams, days, TIMES, rules)
        print("\nChecker:", "passed" if not problems else problems)
    print_report(status, stats)


if __name__ == "__main__":
    main()
