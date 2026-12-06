"""The rules: checking a slot and pruning domains."""

from league import is_on, rest_days


def share_team(game, other):
    """Do these two games have a team in common?"""
    return game[0] in other[:2] or game[1] in other[:2]


def days_played(team, schedule):
    """The set of days a team already plays in the schedule."""
    return {day for (home, away, _), (day, _) in schedule.items()
            if team in (home, away)}


def breaks_streak_rules(played, day, rules):
    """Would playing on `day` break a consecutive-day rule for a team
    that already plays on the days in `played`?"""
    if is_on(rules, "no_three_in_row"):
        if ((day - 2 in played and day - 1 in played)
                or (day - 1 in played and day + 1 in played)
                or (day + 1 in played and day + 2 in played)):
            return True

    if is_on(rules, "back_to_back"):
        days = played | {day}
        pairs = sum(1 for d in days if d + 1 in days)  # games on d and d + 1
        if pairs > rules["back_to_back"]["value"]:
            return True
    return False


def is_consistent(game, slot, schedule, teams, rules, stats):
    """Can this game go in this slot, given the games already placed?"""
    home, away, _ = game
    day, _ = slot
    rest = rest_days(rules)
    games_that_day = 0

    for other, (other_day, _) in schedule.items():
        stats["checks"] += 1  # one comparison with one placed game

        # A team plays at most once a day, with free days in between if required
        if share_team(game, other) and abs(other_day - day) <= rest:
            return False

        if other_day == day:
            games_that_day += 1
            # An arena hosts one game a day (the home team sets the arena)
            if teams[other[0]]["arena"] == teams[home]["arena"]:
                return False

    if is_on(rules, "daily_limit") and games_that_day >= rules["daily_limit"]["value"]:
        return False

    # No 3 days in a row, and the back-to-back limit, for both teams
    for team in (home, away):
        if breaks_streak_rules(days_played(team, schedule), day, rules):
            return False
    return True


def forward_check(game, slot, waiting, domains, schedule, teams, rules, stats,
                  stop_early=True):
    """Call this after `game` has been placed in `slot` (and is in `schedule`).
    Removes the slots this placement rules out for the waiting games.
    Returns the new domains, or None if a waiting game has no slots left.
    With stop_early=False it keeps going after an empty domain (LCV uses this
    to count every removed slot)."""
    home, away, _ = game
    day, _ = slot
    rest = rest_days(rules)

    games_that_day = sum(1 for other_day, _ in schedule.values() if other_day == day)
    day_full = (is_on(rules, "daily_limit")
                and games_that_day >= rules["daily_limit"]["value"])

    # Only the two teams just placed have new days played
    played = {team: days_played(team, schedule) for team in (home, away)}
    streak_cache = {}  # (team, day) -> would playing that day break a streak rule?

    new_domains = domains.copy()
    dead_end = False
    for other in waiting:
        same_team = share_team(game, other)
        same_arena = teams[home]["arena"] == teams[other[0]]["arena"]
        shared_teams = [team for team in (home, away) if team in other[:2]]

        kept = []
        for other_day, other_tip in domains[other]:
            stats["checks"] += 1  # one waiting slot tested

            too_close = same_team and abs(other_day - day) <= rest
            same_day_clash = other_day == day and (day_full or same_arena)

            streak = False
            for team in shared_teams:
                if (team, other_day) not in streak_cache:
                    streak_cache[(team, other_day)] = breaks_streak_rules(
                        played[team], other_day, rules)
                streak = streak or streak_cache[(team, other_day)]

            if too_close or same_day_clash or streak:
                stats["pruned"] += 1
            else:
                kept.append((other_day, other_tip))

        if not kept:
            dead_end = True
            if stop_early:
                return None
        new_domains[other] = kept  # a new list, so the old domains stay intact
    return None if dead_end else new_domains
