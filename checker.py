"""Verifies a finished schedule, separately from the search."""

from collections import Counter

from league import make_games, is_prime_slot, is_on


def days_by_team(schedule):
    """{team: list of days the team plays}"""
    result = {}
    for (home, away, _), (day, _) in schedule.items():
        for team in (home, away):
            result.setdefault(team, []).append(day)
    return result


def check_games_and_slots(schedule, teams, days, times):
    problems = []
    expected = set(make_games(teams))
    for game in expected - set(schedule):
        problems.append(f"Missing game: {game}")
    for game in set(schedule) - expected:
        problems.append(f"Unexpected game: {game}")

    for day, tip in schedule.values():
        if not 1 <= day <= days or tip not in times:
            problems.append(f"Invalid slot: day {day}, {tip}")
    return problems


def check_clashes(schedule, teams, rules):
    """One game per team per day, one per arena per day, the daily limit."""
    problems = []
    for team, days in days_by_team(schedule).items():
        for day, count in Counter(days).items():
            if count > 1:
                problems.append(f"{team} plays {count} times on day {day}")

    arena_days = Counter((teams[home]["arena"], day)
                         for (home, _, _), (day, _) in schedule.items())
    for (arena, day), count in arena_days.items():
        if count > 1:
            problems.append(f"{arena} has {count} games on day {day}")

    if is_on(rules, "daily_limit"):
        limit = rules["daily_limit"]["value"]
        for day, count in Counter(day for day, _ in schedule.values()).items():
            if count > limit:
                problems.append(f"Day {day} has {count} games (limit {limit})")
    return problems


def check_team_days(schedule, teams, rules):
    """Rest days, no 3 days in a row, back-to-back limit."""
    problems = []
    all_days = days_by_team(schedule)
    for team in teams:
        played = sorted(set(all_days.get(team, [])))

        if is_on(rules, "rest"):
            for first, second in zip(played, played[1:]):
                if second - first - 1 < rules["rest"]["value"]:
                    problems.append(f"{team} lacks rest between days {first} and {second}")

        if is_on(rules, "no_three_in_row"):
            for d in played:
                if d + 1 in played and d + 2 in played:
                    problems.append(f"{team} plays 3 days in a row from day {d}")

        if is_on(rules, "back_to_back"):
            count = sum(1 for d in played if d + 1 in played)
            limit = rules["back_to_back"]["value"]
            if count > limit:
                problems.append(f"{team} has {count} back-to-backs (limit {limit})")
    return problems


def check_fixed_and_marquee(schedule, rules):
    problems = []
    if is_on(rules, "fixed"):
        for game, slot in rules["fixed"]["games"].items():
            if schedule.get(game) != slot:
                problems.append(f"Fixed game {game} is not at {slot}")

    if is_on(rules, "marquee"):
        marquee = rules["marquee"]
        for game in marquee["games"]:
            if game not in schedule or not is_prime_slot(schedule[game], marquee):
                problems.append(f"Marquee game {game} is not in a marquee slot")
    return problems


def check_schedule(schedule, teams, days, times, rules):
    """Verify a finished schedule from scratch. Returns a list of problems
    (an empty list means the schedule is valid)."""
    return (check_games_and_slots(schedule, teams, days, times)
            + check_clashes(schedule, teams, rules)
            + check_team_days(schedule, teams, rules)
            + check_fixed_and_marquee(schedule, rules))
