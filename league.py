"""Builds the problem: the games (variables) and their possible slots (domains)."""

from itertools import permutations

from data import TEAMS, DAYS, TIMES, RULES


def is_on(rules, name):
    """Is this rule switched on?"""
    return rules[name]["mode"] == "required"


def rest_days(rules):
    """Free days a team needs between games (0 if the rule is off)."""
    return rules["rest"]["value"] if is_on(rules, "rest") else 0


def make_games(teams):
    """All games of the season, as (home, away, meeting number)."""
    east = [name for name in teams if teams[name]["conf"] == "East"]
    west = [name for name in teams if teams[name]["conf"] == "West"]
    if len(teams) not in (4, 6, 8) or not len(east) == len(west) == len(teams) // 2:
        raise ValueError("Use 4, 6 or 8 teams, half East and half West.")

    games = []

    # Same conference: every ordered pair plays twice, so each pair meets 4 times
    for conf in (east, west):
        for home, away in permutations(conf, 2):
            games.append((home, away, 1))
            games.append((home, away, 2))

    # East against West: each pair meets twice, once at each arena
    for e in east:
        for w in west:
            games.append((e, w, 1))
            games.append((w, e, 1))
    return games


def is_prime_slot(slot, marquee):
    """Is this (day, time) allowed for a marquee game?"""
    day, tip = slot
    weekday = (day - 1) % 7 + 1  # day 1 is a Monday
    return tip == marquee["time"] and weekday in marquee["weekdays"]


def apply_fixed_and_marquee(domains, rules):
    """Shrink the domains of marquee games and fixed games."""
    if is_on(rules, "marquee"):
        marquee = rules["marquee"]
        for game in marquee["games"]:
            if game not in domains:
                raise ValueError(f"Marquee game {game} is not in this league.")
            domains[game] = [s for s in domains[game] if is_prime_slot(s, marquee)]
            if not domains[game]:
                raise ValueError(f"No marquee slot exists for {game}.")

    if is_on(rules, "fixed"):
        for game, slot in rules["fixed"]["games"].items():
            if game not in domains:
                raise ValueError(f"Fixed game {game} is not in this league.")
            if slot not in domains[game]:
                raise ValueError(f"Fixed game {game} cannot be played at {slot}.")
            domains[game] = [slot]


def check_season_length(games, teams, days, rules):
    """Raise an error if the season is too short for the games and rules."""
    games_per_team = len(games) * 2 // len(teams)
    # With rest days, each game after the first needs extra days before it
    days_needed = (games_per_team - 1) * (rest_days(rules) + 1) + 1
    if days < days_needed:
        raise ValueError(f"You need at least {days_needed} days.")

    # An arena hosts one game a day, so it needs a separate day for each home game
    home_games = {}
    for home, _, _ in games:
        arena = teams[home]["arena"]
        home_games[arena] = home_games.get(arena, 0) + 1
    busiest = max(home_games.values())
    if days < busiest:
        raise ValueError(f"You need at least {busiest} days for the busiest arena.")

    if is_on(rules, "daily_limit") and len(games) > days * rules["daily_limit"]["value"]:
        raise ValueError("The daily limit is too low to fit every game.")


def build_league(teams, days, times, rules):
    """Returns (games, domains): every game, and the possible slots of each."""
    for name, rule in rules.items():
        if rule["mode"] not in ("required", "off"):
            raise ValueError(f'Rule "{name}": mode must be "required" or "off".')

    games = make_games(teams)
    check_season_length(games, teams, days, rules)

    slots = [(day, time) for day in range(1, days + 1) for time in times]
    domains = {game: slots.copy() for game in games}
    apply_fixed_and_marquee(domains, rules)
    return games, domains


if __name__ == "__main__":
    games, domains = build_league(TEAMS, DAYS, TIMES, RULES)
    for number, (home, away, _) in enumerate(games, 1):
        print(f"{number}. {home} vs {away} @ {TEAMS[home]['arena']}")
    print(f"{len(games)} games, {len(domains[games[0]])} slots each")
