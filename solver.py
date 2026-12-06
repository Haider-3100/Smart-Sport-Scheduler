import time

from data import TEAMS, DAYS, TIMES, RULES
from league import build_league, make_games, rest_days, is_prime_slot

USE_FORWARD_CHECKING = True  # set to False to run plain backtracking
USE_MRV = True               # needs forward checking
USE_DEGREE = True            # tie-break for MRV
USE_LCV = True               # needs forward checking


def breaks_streak_rules(played, day, rules):
    """Would adding this day to a team's played days break a consecutive-day rule?"""
    if rules["no_three_in_row"]["mode"] == "required":
        if ((day - 2 in played and day - 1 in played)
                or (day - 1 in played and day + 1 in played)
                or (day + 1 in played and day + 2 in played)):
            return True

    limit = rules["back_to_back"]
    if limit["mode"] == "required":
        days = played | {day}
        pairs = sum(1 for d in days if d + 1 in days)  # games on d and d + 1
        if pairs > limit["value"]:
            return True
    return False


def days_played(team, schedule):
    return {day for (home, away, _), (day, _) in schedule.items()
            if team in (home, away)}


def is_consistent(game, slot, schedule, teams, rules, stats):
    """Can this game go in this slot, given the games already placed?"""
    home, away, _ = game
    day, _ = slot
    limit = rules["daily_limit"]
    rest = rest_days(rules)
    games_that_day = 0

    for (other_home, other_away, _), (other_day, _) in schedule.items():
        stats["checks"] += 1  # one comparison with one placed game
        # A team plays at most once a day, with free days in between if required
        shares_team = home in (other_home, other_away) or away in (other_home, other_away)
        if shares_team and abs(other_day - day) <= rest:
            return False

        if other_day != day:
            continue
        games_that_day += 1

        # An arena hosts one game a day (the home team sets the arena)
        if teams[other_home]["arena"] == teams[home]["arena"]:
            return False

    # Daily limit
    if limit["mode"] == "required" and games_that_day >= limit["value"]:
        return False

    # No 3 days in a row, and the back-to-back limit, for both teams
    for team in (home, away):
        if breaks_streak_rules(days_played(team, schedule), day, rules):
            return False
    return True


def forward_check(game, slot, waiting, domains, schedule, teams, rules, stats):
    """After placing a game, remove the slots it rules out for waiting games.
    Returns the new domains, or None if a waiting game has no slots left."""
    home, away, _ = game
    day, _ = slot
    limit = rules["daily_limit"]
    rest = rest_days(rules)
    games_that_day = sum(1 for other_day, _ in schedule.values() if other_day == day)
    day_full = limit["mode"] == "required" and games_that_day >= limit["value"]

    # Only the two teams just placed have new days played
    played = {team: days_played(team, schedule) for team in (home, away)}
    blocked = {}  # (team, day) -> does that day now break a consecutive-day rule?

    new_domains = domains.copy()
    for other in waiting:
        other_home, other_away, _ = other
        shares_team = home in (other_home, other_away) or away in (other_home, other_away)
        shares_arena = teams[home]["arena"] == teams[other_home]["arena"]

        kept = []
        for other_day, other_tip in domains[other]:
            stats["checks"] += 1  # one waiting slot tested
            too_close = shares_team and abs(other_day - day) <= rest
            same_day_clash = other_day == day and (day_full or shares_arena)
            streak = False
            for team in (home, away):
                if team in (other_home, other_away):
                    if (team, other_day) not in blocked:
                        blocked[(team, other_day)] = breaks_streak_rules(
                            played[team], other_day, rules)
                    streak = streak or blocked[(team, other_day)]
            if too_close or same_day_clash or streak:
                stats["pruned"] += 1
            else:
                kept.append((other_day, other_tip))

        if not kept:
            return None
        new_domains[other] = kept  # a new list, so the old domains stay intact
    return new_domains


def degree(game, waiting, teams):
    """How many other waiting games share a team or an arena with this one?"""
    home, away, _ = game
    arena = teams[home]["arena"]
    count = 0
    for other in waiting:
        other_home, other_away, _ = other
        if other != game and (home in (other_home, other_away)
                              or away in (other_home, other_away)
                              or teams[other_home]["arena"] == arena):
            count += 1
    return count


def select_game(waiting, domains, teams, use_mrv, use_degree):
    """Pick the next game to place."""
    candidates = waiting
    if use_mrv:
        # MRV: keep only the games with the fewest remaining slots
        fewest = min(len(domains[game]) for game in waiting)
        candidates = [game for game in waiting if len(domains[game]) == fewest]
    if use_degree and len(candidates) > 1:
        # Degree: among those, the game connected to the most waiting games
        return max(candidates, key=lambda game: degree(game, waiting, teams))
    return candidates[0]  # earliest in the list


def order_slots(game, waiting, domains, schedule, teams, rules, stats):
    """LCV: try the slot that removes the fewest options from waiting games first."""
    removed = {}
    for slot in domains[game]:
        trial = {"checks": 0, "pruned": 0}
        schedule[game] = slot  # place it temporarily
        # Count what forward checking would remove, without keeping the result
        for other in waiting:
            forward_check(game, slot, [other], domains, schedule, teams, rules, trial)
        del schedule[game]
        stats["checks"] += trial["checks"]
        removed[slot] = trial["pruned"]
    # sorted() keeps the original (earliest first) order for equal counts
    return sorted(domains[game], key=lambda slot: removed[slot])


def backtrack(waiting, domains, schedule, teams, rules, stats, node_limit,
              use_fc, use_mrv, use_degree,
              use_lcv):
    """Place every game in waiting. Returns True if it works."""
    if not waiting:
        return True

    game = select_game(waiting, domains, teams, use_mrv, use_degree)
    rest = [other for other in waiting if other != game]
    slots = domains[game]
    if use_lcv:
        slots = order_slots(game, rest, domains, schedule, teams, rules, stats)

    for slot in slots:
        # With forward checking, clashing slots have already been removed
        if not use_fc and not is_consistent(game, slot, schedule, teams, rules, stats):
            continue

        if stats["nodes"] >= node_limit:
            stats["stopped"] = True
            return False

        stats["nodes"] += 1  # one node = one game placed in a slot
        schedule[game] = slot
        next_domains = domains
        if use_fc:
            next_domains = forward_check(game, slot, rest, domains,
                                         schedule, teams, rules, stats)

        if next_domains is not None and backtrack(
                rest, next_domains, schedule, teams, rules, stats,
                node_limit, use_fc, use_mrv, use_degree, use_lcv):
            return True

        del schedule[game]  # undo and try the next slot
        if stats["stopped"]:
            return False
        stats["backtracks"] += 1  # a placement that led to a dead end
    return False


def place_fixed(waiting, domains, schedule, teams, rules, stats):
    """Put the fixed games into the schedule before the search starts.
    Returns the remaining games and domains (domains is None if one is emptied)."""
    fixed = rules["fixed"]
    if fixed["mode"] != "required":
        return waiting, domains

    for game, slot in fixed["games"].items():
        if not is_consistent(game, slot, schedule, teams, rules, stats):
            raise ValueError(f"Fixed game {game} at {slot} clashes with the "
                             "rules or another fixed game.")
        schedule[game] = slot
    waiting = [game for game in waiting if game not in schedule]

    # Remove every slot that clashes with a fixed game
    clear = {}
    for game in waiting:
        clear[game] = [slot for slot in domains[game]
                       if is_consistent(game, slot, schedule, teams, rules, stats)]
        stats["pruned"] += len(domains[game]) - len(clear[game])
        if not clear[game]:
            return waiting, None
    return waiting, clear


def solve(teams, days, times, rules, node_limit=100_000,
          forward_checking=False, mrv=False, degree_tie_break=False, lcv=False):
    if (mrv or lcv) and not forward_checking:
        raise ValueError("MRV and LCV need forward checking to be on.")
    games, domains = build_league(teams, days, times, rules)
    schedule = {}
    stats = {"nodes": 0, "backtracks": 0, "checks": 0, "pruned": 0,
             "stopped": False}

    start = time.perf_counter()
    waiting, domains = place_fixed(games, domains, schedule, teams, rules, stats)
    found = domains is not None and backtrack(
        waiting, domains, schedule, teams, rules, stats,
        node_limit, forward_checking, mrv, degree_tie_break, lcv)
    stats["runtime"] = time.perf_counter() - start

    if found:
        status = "solved"
    elif stats["stopped"]:
        status = "node limit reached"
    else:
        status = "no solution"
    return (schedule if found else None), status, stats


def check_schedule(schedule, teams, days, times, rules):
    """Verify a finished schedule from scratch. Returns a list of problems."""
    problems = []

    expected = set(make_games(teams))
    for game in expected - set(schedule):
        problems.append(f"Missing game: {game}")
    for game in set(schedule) - expected:
        problems.append(f"Unexpected game: {game}")

    team_days = {}    # (team, day) -> number of games
    arena_days = {}   # (arena, day) -> number of games
    day_totals = {}   # day -> number of games
    for (home, away, _), (day, tip) in schedule.items():
        if not 1 <= day <= days or tip not in times:
            problems.append(f"Invalid slot: day {day}, {tip}")
        for team in (home, away):
            team_days[(team, day)] = team_days.get((team, day), 0) + 1
        key = (teams[home]["arena"], day)
        arena_days[key] = arena_days.get(key, 0) + 1
        day_totals[day] = day_totals.get(day, 0) + 1

    for (team, day), count in team_days.items():
        if count > 1:
            problems.append(f"{team} plays {count} times on day {day}")
    for (arena, day), count in arena_days.items():
        if count > 1:
            problems.append(f"{arena} has {count} games on day {day}")

    rest = rules["rest"]
    if rest["mode"] == "required":
        for team in teams:
            played = sorted(day for (name, day) in team_days if name == team)
            for first, second in zip(played, played[1:]):
                if second - first - 1 < rest["value"]:
                    problems.append(f"{team} lacks rest between days {first} and {second}")

    for team in teams:
        played = {day for (name, day) in team_days if name == team}
        if rules["no_three_in_row"]["mode"] == "required":
            for d in sorted(played):
                if d + 1 in played and d + 2 in played:
                    problems.append(f"{team} plays 3 days in a row from day {d}")
        b2b = rules["back_to_back"]
        if b2b["mode"] == "required":
            count = sum(1 for d in played if d + 1 in played)
            if count > b2b["value"]:
                problems.append(f"{team} has {count} back-to-backs (limit {b2b['value']})")

    fixed = rules["fixed"]
    if fixed["mode"] == "required":
        for game, slot in fixed["games"].items():
            if schedule.get(game) != slot:
                problems.append(f"Fixed game {game} is not at {slot}")

    marquee = rules["marquee"]
    if marquee["mode"] == "required":
        for game in marquee["games"]:
            if game not in schedule or not is_prime_slot(schedule[game], marquee):
                problems.append(f"Marquee game {game} is not in a marquee slot")

    limit = rules["daily_limit"]
    if limit["mode"] == "required":
        for day, count in day_totals.items():
            if count > limit["value"]:
                problems.append(f"Day {day} has {count} games (limit {limit['value']})")
    return problems


def ask_days(teams, times, rules):
    """Keep asking until the number of days is usable. Enter keeps the default."""
    while True:
        text = input(f"Number of days in the season [{DAYS}]: ").strip()
        try:
            days = int(text) if text else DAYS
        except ValueError:
            print("Please enter a whole number.")
            continue
        try:
            build_league(teams, days, times, rules)  # raises if too few days
        except ValueError as error:
            print(error)
            continue
        return days


if __name__ == "__main__":
    days = ask_days(TEAMS, TIMES, RULES)
    print("Solving...")
    try:
        schedule, status, stats = solve(TEAMS, days, TIMES, RULES,
                                        forward_checking=USE_FORWARD_CHECKING,
                                        mrv=USE_MRV,
                                        degree_tie_break=USE_DEGREE,
                                        lcv=USE_LCV)
    except ValueError as error:
        raise SystemExit(error)

    if schedule:
        for (home, away, _), (day, tip) in sorted(schedule.items(),
                                                  key=lambda item: item[1]):
            print(f"Day {day:2} {tip}: {home} vs {away} @ {TEAMS[home]['arena']}")
        problems = check_schedule(schedule, TEAMS, days, TIMES, RULES)
        print("\nChecker:", "passed" if not problems else problems)

    print("Forward checking:", "on" if USE_FORWARD_CHECKING else "off")
    print("MRV:", "on" if USE_MRV else "off")
    print("Degree tie-break:", "on" if USE_DEGREE else "off")
    print("LCV:", "on" if USE_LCV else "off")
    print("Status:", status)
    print("Nodes:", stats["nodes"])
    print("Backtracks:", stats["backtracks"])
    print("Constraint checks:", stats["checks"])
    print("Pruned values:", stats["pruned"])
    print(f"Runtime: {stats['runtime']:.4f} s")
