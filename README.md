# League Scheduler (CSP)

Builds a season schedule for a sports league by treating it as a constraint satisfaction problem. It is solved with backtracking search, and you can switch on forward checking, MRV, a degree tie-break and LCV to compare how much work each one saves.

## Requirements

- Python 3.10 or newer
- Packages: `streamlit` and `pandas` (only needed for the web interface)

## Setup

```bash
git clone <your-repo-url>
cd <repo-folder>

# optional: create a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install streamlit pandas
```

The command-line version and the experiments use only the standard library.

## Run the web interface (Streamlit)

```bash
streamlit run app.py
```

If `streamlit` is not recognised, use `python -m streamlit run app.py`.
Your browser opens at http://localhost:8501.

1. **League** tab: choose teams, conferences and arenas (4, 6 or 8 teams, half East and half West).
2. **Rules** tab: turn rules on or off and set their values, and add fixed and marquee games.
3. Set the number of days, node limit and search techniques in the sidebar.
4. Press **Solve schedule** and view the result in the **Schedule** tab. You can filter by team and download the schedule as CSV.
5. The **Compare techniques** tab runs plain backtracking, then adds forward checking, MRV, degree and LCV one after another, and shows nodes, backtracks, checks, pruned values and runtime.

## Run in the terminal

```bash
python main.py
```

Answer the prompts, or press Enter to keep the defaults from `data.py`.

## Run the benchmark

```bash
python experiments.py
```

Runs the five search setups on several test cases, prints a table and saves it to `results.csv`.

## Project structure

| File | Purpose |
|------|---------|
| `data.py` | Sample teams, season length, time slots and default rules (edit to change defaults) |
| `league.py` | Builds the games (variables) and their possible slots (domains) |
| `constraints.py` | Consistency check and forward-checking pruning |
| `heuristics.py` | MRV, degree tie-break and LCV |
| `search.py` | Backtracking search (`solve`) |
| `checker.py` | Independently verifies a finished schedule |
| `inputs.py` | Terminal prompts for teams and rules |
| `main.py` | Command-line interface |
| `app.py` | Streamlit interface |
| `app_logic.py` | UI-independent helpers used by `app.py` |
| `experiments.py` | Benchmark of the five search setups |

## Rules supported

- A team plays at most once a day, and an arena hosts at most one game a day (always on)
- Maximum games per day
- Rest days between a team's games
- Maximum back-to-back games per team
- No team plays 3 days in a row
- Fixed games (pinned to a day and time)
- Marquee games (only at a set time on chosen weekdays)

## Notes

- Reaching the node limit does not mean that no schedule exists. Try other techniques, more days or a higher limit.
- Constraint checks are counted differently with and without forward checking, so compare checks only within the same method.
