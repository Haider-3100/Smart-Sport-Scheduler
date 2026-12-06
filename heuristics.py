"""MRV, degree tie-break and LCV: what to try next."""

from constraints import share_team, forward_check


def degree(game, waiting, teams):
    """How many other waiting games share a team or an arena with this one?"""
    arena = teams[game[0]]["arena"]
    count = 0
    for other in waiting:
        if other != game and (share_team(game, other)
                              or teams[other[0]]["arena"] == arena):
            count += 1
    return count


def select_game(waiting, domains, teams, options):
    """Pick the next game to place: MRV, then degree, then list order."""
    candidates = waiting
    if options["mrv"]:
        # MRV: keep only the games with the fewest remaining slots
        fewest = min(len(domains[game]) for game in waiting)
        candidates = [game for game in waiting if len(domains[game]) == fewest]
    if options["degree"] and len(candidates) > 1:
        # Degree: among those, the game connected to the most waiting games
        return max(candidates, key=lambda game: degree(game, waiting, teams))
    return candidates[0]  # earliest in the list


def order_slots(game, others, domains, schedule, teams, rules, stats):
    """LCV: sort the game's slots, the one that removes the fewest options
    from the other waiting games first."""
    removed = {}
    for slot in domains[game]:
        trial = {"checks": 0, "pruned": 0}  # counts for this trial only
        schedule[game] = slot               # place it temporarily
        forward_check(game, slot, others, domains, schedule, teams, rules,
                      trial, stop_early=False)
        del schedule[game]

        stats["checks"] += trial["checks"]
        removed[slot] = trial["pruned"]

    # sorted() keeps the original (earliest first) order for equal counts
    return sorted(domains[game], key=lambda slot: removed[slot])
