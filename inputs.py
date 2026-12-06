"""Questions asked in the terminal: which teams, which rules.

Pressing Enter at every question keeps the sample league and the rules from data.py.
"""

import copy

from league import make_games


# ---------- small helpers ----------

def ask_yes_no(question, default):
    """Ask a yes/no question. Enter keeps the default. Returns True or False."""
    hint = "y" if default else "n"
    while True:
        text = input(f"{question} (y/n) [{hint}]: ").strip().lower()
        if text == "":
            return default
        if text in ("y", "yes"):
            return True
        if text in ("n", "no"):
            return False
        print("Please type y or n.")


def ask_int(question, default, minimum):
    """Ask for a whole number of at least `minimum`. Enter keeps the default."""
    while True:
        text = input(f"{question} [{default}]: ").strip()
        if text == "":
            return default
        if not text.isdigit():
            print("Please enter a whole number.")
        elif int(text) < minimum:
            print(f"Please enter {minimum} or more.")
        else:
            return int(text)


def parse_numbers(text):
    """'1, 2 5' becomes [1, 2, 5]. Returns None if the text is not all numbers."""
    parts = text.replace(",", " ").split()
    if all(part.isdigit() for part in parts):
        return [int(part) for part in parts]
    return None


def find_name(text, names):
    """Match typed text to one of the names, ignoring upper/lower case."""
    for name in names:
        if name.lower() == text.strip().lower():
            return name
    return None


def match_arena(arena, teams):
    """Reuse the spelling of an arena that is already in use, so it is shared."""
    return find_name(arena, [team["arena"] for team in teams.values()]) or arena


# ---------- teams ----------

def league_problem(teams):
    """Returns a message if the teams cannot form a league, otherwise None."""
    east = sum(1 for team in teams.values() if team["conf"] == "East")
    west = len(teams) - east
    if len(teams) not in (4, 6, 8) or east != west:
        return (f"You have {len(teams)} teams ({east} East, {west} West). "
                "Use 4, 6 or 8 teams, half East and half West.")
    return None


def show_teams(teams):
    for number, (name, team) in enumerate(teams.items(), 1):
        print(f"  {number}. {name:10} {team['conf']}  {team['arena']}")


def pick_from_sample(sample):
    """Ask which sample teams to use. Returns a new teams dict."""
    names = list(sample)
    print("\nSample teams:")
    show_teams(sample)
    while True:
        text = input("Pick teams by number, like 1,2,5,6 "
                     "(Enter = all, 0 = none): ").strip()
        if text == "":
            numbers = range(1, len(names) + 1)
        elif text == "0":
            numbers = []
        else:
            numbers = parse_numbers(text)
            if numbers is None:
                print("Please use numbers only.")
                continue
            if any(not 1 <= n <= len(names) for n in numbers) or len(set(numbers)) != len(numbers):
                print(f"Use different numbers from 1 to {len(names)}.")
                continue
        return {names[n - 1]: dict(sample[names[n - 1]]) for n in numbers}


def change_arenas(teams):
    """Let the user give a chosen team a different arena."""
    while ask_yes_no("Change the arena of a team?", False):
        name = find_name(input("Team name: "), teams)
        if name is None:
            print("That team is not in your list.")
            continue
        arena = input(f"New arena for {name}: ").strip()
        if arena:
            teams[name]["arena"] = match_arena(arena, teams)


def ask_conference():
    while True:
        text = input("Conference (East or West): ").strip().lower()
        if text in ("east", "e"):
            return "East"
        if text in ("west", "w"):
            return "West"


def add_own_teams(teams):
    """Let the user add their own teams, each with a conference and an arena."""
    while ask_yes_no("Add your own team?", False):
        name = input("Team name: ").strip()
        if not name:
            print("The name cannot be empty.")
            continue
        if find_name(name, teams):
            print("A team with that name already exists.")
            continue

        conf = ask_conference()
        arenas = sorted({team["arena"] for team in teams.values()})
        print("Arenas in use:", ", ".join(arenas) or "none")
        arena = ""
        while not arena:
            arena = input("Arena (type a new one, or an existing one to share it): ").strip()

        teams[name] = {"conf": conf, "arena": match_arena(arena, teams)}


def choose_teams(sample):
    """Pick sample teams, adjust arenas, add own teams. Returns a valid teams dict."""
    while True:
        teams = pick_from_sample(sample)
        change_arenas(teams)
        add_own_teams(teams)

        problem = league_problem(teams)
        if problem is None:
            print("\nYour league:")
            show_teams(teams)
            return teams
        print("\n" + problem + " Let's start again.")


# ---------- rules ----------

def parse_game(text, teams):
    """Turn 'Falcons, Sharks, 2' into ('Falcons', 'Sharks', 2). None if invalid."""
    parts = [part.strip() for part in text.split(",")]
    if len(parts) < 3 or not parts[2].isdigit():
        return None
    home, away = find_name(parts[0], teams), find_name(parts[1], teams)
    if home is None or away is None:
        return None
    game = (home, away, int(parts[2]))
    return game if game in make_games(teams) else None


def parse_fixed_game(text, teams, times):
    """Turn 'Falcons, Sharks, 1, 5, 7pm' into (game, (day, time)). None if invalid."""
    parts = [part.strip() for part in text.split(",")]
    if len(parts) != 5 or not parts[3].isdigit() or parts[4] not in times:
        return None
    game = parse_game(",".join(parts[:3]), teams)
    if game is None:
        return None
    return game, (int(parts[3]), parts[4])


def ask_fixed_games(rule, teams, times):
    """Fill rule["games"] with {game: (day, time)}."""
    valid = set(make_games(teams))
    rule["games"] = {g: s for g, s in rule["games"].items() if g in valid}

    if rule["games"]:
        print("Fixed games now:")
        for (home, away, meeting), (day, tip) in rule["games"].items():
            print(f"  {home} vs {away} (meeting {meeting}): day {day}, {tip}")
        if ask_yes_no("Remove these and start again?", False):
            rule["games"] = {}

    print("Add fixed games as: home, away, meeting number, day, time "
          f"(for example Falcons, Sharks, 1, 5, {times[0]}). Press Enter to stop.")
    while True:
        text = input("Fixed game: ").strip()
        if not text:
            return
        result = parse_fixed_game(text, teams, times)
        if result is None:
            print("Not valid. Use two teams from your league, a meeting that "
                  f"exists, a day number and one of {times}.")
        else:
            game, slot = result
            rule["games"][game] = slot


def ask_marquee_time(rule, times):
    while True:
        text = input(f"Marquee tip-off time {times} [{rule['time']}]: ").strip()
        if text == "":
            return
        if text in times:
            rule["time"] = text
            return
        print(f"Choose one of {times}.")


def ask_marquee_weekdays(rule):
    while True:
        shown = ",".join(str(day) for day in rule["weekdays"])
        text = input(f"Marquee weekdays, 1 = Monday ... 7 = Sunday [{shown}]: ").strip()
        if text == "":
            return
        numbers = parse_numbers(text)
        if numbers is None:
            print("Please use numbers only.")
        elif not numbers or not all(1 <= n <= 7 for n in numbers):
            print("Use numbers from 1 to 7.")
        else:
            rule["weekdays"] = sorted(set(numbers))
            return


def ask_marquee(rule, teams, times):
    """Fill rule with the marquee time, weekdays and games."""
    valid = set(make_games(teams))
    rule["games"] = [g for g in rule["games"] if g in valid]

    ask_marquee_time(rule, times)
    ask_marquee_weekdays(rule)

    if rule["games"]:
        print("Marquee games now:")
        for home, away, meeting in rule["games"]:
            print(f"  {home} vs {away} (meeting {meeting})")
        if ask_yes_no("Remove these and start again?", False):
            rule["games"] = []

    print("Add marquee games as: home, away, meeting number. Press Enter to stop.")
    while True:
        text = input("Marquee game: ").strip()
        if not text:
            return
        game = parse_game(text, teams)
        if game is None:
            print("Not valid. Use two teams from your league and a meeting that exists.")
        elif game not in rule["games"]:
            rule["games"].append(game)


def ask_rules(defaults, teams, times):
    """Ask which rules are on and their values. Returns a new rules dict."""
    rules = copy.deepcopy(defaults)
    print("\nRules (press Enter to keep the value in brackets)")

    # (rule name, on/off question, value question and smallest value, or None)
    simple_rules = [
        ("daily_limit", "Limit games per day", ("Max games per day", 1)),
        ("rest", "Require rest days between a team's games", ("Free days needed", 1)),
        ("back_to_back", "Limit back-to-backs", ("Max back-to-backs per team", 0)),
        ("no_three_in_row", "No team plays 3 days in a row", None),
    ]
    for name, question, value_question in simple_rules:
        on = ask_yes_no(question + "?", rules[name]["mode"] == "required")
        rules[name]["mode"] = "required" if on else "off"
        if on and value_question:
            text, minimum = value_question
            rules[name]["value"] = ask_int(text, rules[name]["value"], minimum)

    on = ask_yes_no("Use fixed games?", rules["fixed"]["mode"] == "required")
    rules["fixed"]["mode"] = "required" if on else "off"
    if on:
        ask_fixed_games(rules["fixed"], teams, times)

    on = ask_yes_no("Use marquee games?", rules["marquee"]["mode"] == "required")
    rules["marquee"]["mode"] = "required" if on else "off"
    if on:
        ask_marquee(rules["marquee"], teams, times)
    return rules
