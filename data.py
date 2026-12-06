# Edit this file to change the sample league and the default rules

TEAMS = {
    "Falcons":  {"conf": "East", "arena": "Sky Dome"},
    "Sharks":   {"conf": "East", "arena": "Harbour Hall"},
    "Titans":   {"conf": "East", "arena": "Iron Court"},
    "Comets":   {"conf": "East", "arena": "Star Arena"},
    "Wolves":   {"conf": "West", "arena": "West Dome"},
    "Panthers": {"conf": "West", "arena": "West Dome"},
    "Storm":    {"conf": "West", "arena": "Thunder Hall"},
    "Rhinos":   {"conf": "West", "arena": "Stone Court"},
}

DAYS = 40
TIMES = ["7pm", "9pm"]

# Every rule has a "mode": "required" (enforced) or "off" (ignored)
RULES = {
    "daily_limit":     {"mode": "required", "value": 4},  # max games per day
    "rest":            {"mode": "off",      "value": 1},  # free days between a team's games
    "back_to_back":    {"mode": "required", "value": 6},  # max per team, per season
    "no_three_in_row": {"mode": "required"},

    # Pinned games: (home, away, meeting number): (day, time)
    "fixed": {"mode": "required", "games": {
        ("Falcons", "Sharks", 2): (5, "7pm"),
    }},

    # Big matchups: must be played at this time on these weekdays (day 1 = Monday)
    "marquee": {"mode": "required", "time": "9pm", "weekdays": [6, 7], "games": [
        ("Falcons", "Sharks", 1),
        ("Wolves", "Panthers", 1),
        ("Titans", "Wolves", 1),
    ]},
}
