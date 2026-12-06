"""The backtracking search."""

import time

from constraints import is_consistent, forward_check
from heuristics import select_game, order_slots
from league import build_league, is_on


def backtrack(waiting, domains, schedule, teams, rules, stats, node_limit, options):
    """Place every game in `waiting`. Calls itself once per game.
    Returns True if all games were placed, False if this branch is a dead end."""
    if not waiting:
        return True  # nothing left to place: success

    game = select_game(waiting, domains, teams, options)
    others = [other for other in waiting if other != game]

    slots = domains[game]
    if options["lcv"]:
        slots = order_slots(game, others, domains, schedule, teams, rules, stats)

    for slot in slots:
        # With forward checking, clashing slots have already been removed
        if not options["forward_checking"] and not is_consistent(
                game, slot, schedule, teams, rules, stats):
            continue

        if stats["nodes"] >= node_limit:
            stats["stopped"] = True
            return False

        stats["nodes"] += 1  # one node = one game placed in a slot
        schedule[game] = slot

        next_domains = domains
        if options["forward_checking"]:
            next_domains = forward_check(game, slot, others, domains,
                                         schedule, teams, rules, stats)

        # Place the remaining games (recursion)
        if next_domains is not None and backtrack(
                others, next_domains, schedule, teams, rules, stats,
                node_limit, options):
            return True

        del schedule[game]  # undo and try the next slot
        if stats["stopped"]:
            return False
        stats["backtracks"] += 1  # a placement that led to a dead end
    return False


def place_fixed(games, domains, schedule, teams, rules, stats):
    """Put the fixed games into the schedule before the search starts.
    Returns (games still to place, their domains); the domains are None if a
    game has no slot left. Raises an error if two fixed games clash."""
    if not is_on(rules, "fixed"):
        return games, domains

    for game, slot in rules["fixed"]["games"].items():
        if not is_consistent(game, slot, schedule, teams, rules, stats):
            raise ValueError(f"Fixed game {game} at {slot} clashes with the "
                             "rules or another fixed game.")
        schedule[game] = slot
    waiting = [game for game in games if game not in schedule]

    # Remove every slot that clashes with a fixed game
    new_domains = {}
    for game in waiting:
        new_domains[game] = [slot for slot in domains[game]
                             if is_consistent(game, slot, schedule, teams, rules, stats)]
        stats["pruned"] += len(domains[game]) - len(new_domains[game])
        if not new_domains[game]:
            return waiting, None
    return waiting, new_domains


def solve(teams, days, times, rules, node_limit=100_000,
          forward_checking=False, mrv=False, degree_tie_break=False, lcv=False):
    """Find a schedule. Returns (schedule or None, status, stats)."""
    if (mrv or lcv) and not forward_checking:
        raise ValueError("MRV and LCV need forward checking to be on.")
    options = {"forward_checking": forward_checking, "mrv": mrv,
               "degree": degree_tie_break, "lcv": lcv}

    games, domains = build_league(teams, days, times, rules)
    schedule = {}
    stats = {"nodes": 0, "backtracks": 0, "checks": 0, "pruned": 0,
             "stopped": False}

    start = time.perf_counter()
    waiting, domains = place_fixed(games, domains, schedule, teams, rules, stats)
    found = domains is not None and backtrack(
        waiting, domains, schedule, teams, rules, stats, node_limit, options)
    stats["runtime"] = time.perf_counter() - start

    if found:
        status = "solved"
    elif stats["stopped"]:
        status = "node limit reached"
    else:
        status = "no solution"
    return (schedule if found else None), status, stats
