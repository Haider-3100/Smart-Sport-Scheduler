"""The Streamlit interface. Run it with:  streamlit run app.py"""

import pandas as pd
import streamlit as st

import app_logic as logic
from data import DAYS, TIMES, RULES

st.set_page_config(page_title="NBA Season Scheduler", layout="wide")
st.title("NBA-style season scheduler")
st.caption("Builds a season as a constraint satisfaction problem and shows how the "
           "search techniques change the amount of work.")

# ---------- sidebar: season and search settings ----------

with st.sidebar:
    st.header("Season")
    days = st.number_input("Number of days", min_value=1, max_value=365, value=DAYS)
    node_limit = st.number_input(
        "Node limit", min_value=100, max_value=1_000_000, value=20_000, step=1000,
        help="The search stops after this many placements. Reaching it does not "
             "mean that no schedule exists.")

    st.header("Search techniques")
    use_fc = st.checkbox("Forward checking", value=True)
    use_mrv = st.checkbox("MRV (fewest slots first)", value=True, disabled=not use_fc)
    use_degree = st.checkbox("Degree tie-break", value=True)
    use_lcv = st.checkbox("LCV (least constraining slot first)", value=False,
                          disabled=not use_fc,
                          help="Usually much slower; useful for comparisons.")
    if not use_fc:
        st.caption("MRV and LCV need forward checking, so they are off.")

# MRV and LCV only count when forward checking is on
switches = {"forward_checking": use_fc, "mrv": use_mrv and use_fc,
            "degree_tie_break": use_degree, "lcv": use_lcv and use_fc}

tab_league, tab_rules, tab_schedule, tab_compare = st.tabs(
    ["1. League", "2. Rules", "3. Schedule", "4. Compare techniques"])

# ---------- tab 1: teams ----------

with tab_league:
    st.subheader("Teams")
    st.write("Untick a team to leave it out, change a name or arena, or add a row "
             "for your own team. Use 4, 6 or 8 teams, half East and half West. "
             "Teams may share an arena.")
    team_table = st.data_editor(
        pd.DataFrame(logic.sample_rows()), key="team_editor", num_rows="dynamic",
        hide_index=True,
        column_config={
            "Use": st.column_config.CheckboxColumn("Use", default=True),
            "Team": st.column_config.TextColumn("Team", required=True),
            "Conference": st.column_config.SelectboxColumn(
                "Conference", options=["East", "West"], required=True),
            "Arena": st.column_config.TextColumn("Arena", required=True),
        })
    teams, team_errors = logic.teams_from_rows(team_table.to_dict("records"))

    if team_errors:
        for message in team_errors:
            st.error(message)
    else:
        east = sum(1 for team in teams.values() if team["conf"] == "East")
        st.success(f"{len(teams)} teams: {east} East, {len(teams) - east} West.")

# ---------- tab 2: rules ----------

with tab_rules:
    left, right = st.columns(2)

    with left:
        st.subheader("Rules")
        st.caption("Always on: a team plays at most once a day, and an arena hosts "
                   "at most one game a day.")

        daily_on = st.checkbox("Limit games per day", RULES["daily_limit"]["mode"] == "required")
        daily = st.number_input("Max games per day", 1, 20, RULES["daily_limit"]["value"],
                                disabled=not daily_on)

        rest_on = st.checkbox("Rest days between a team's games",
                              RULES["rest"]["mode"] == "required")
        rest = st.number_input("Free days needed", 1, 10, RULES["rest"]["value"],
                               disabled=not rest_on)

        b2b_on = st.checkbox("Limit back-to-backs (games on two days in a row)",
                             RULES["back_to_back"]["mode"] == "required")
        b2b = st.number_input("Max back-to-backs per team", 0, 50, RULES["back_to_back"]["value"],
                              disabled=not b2b_on)

        three_on = st.checkbox("No team plays 3 days in a row",
                               RULES["no_three_in_row"]["mode"] == "required")

    with right:
        st.subheader("Fixed games")
        fixed_on = st.checkbox("Use fixed games", RULES["fixed"]["mode"] == "required")
        st.caption("Pin a game to a day and time. The meeting number is 1 or 2 "
                   "for same-conference games and 1 for East-West games.")
        fixed_table = st.data_editor(
            pd.DataFrame(logic.sample_fixed_rows(), columns=["Home", "Away", "Meeting", "Day", "Time"]),
            key="fixed_editor", num_rows="dynamic", hide_index=True, disabled=not fixed_on,
            column_config={
                "Meeting": st.column_config.NumberColumn("Meeting", min_value=1, step=1),
                "Day": st.column_config.NumberColumn("Day", min_value=1, step=1),
                "Time": st.column_config.SelectboxColumn("Time", options=TIMES),
            })

        st.subheader("Marquee games")
        marquee_on = st.checkbox("Use marquee games", RULES["marquee"]["mode"] == "required")
        time_col, day_col = st.columns(2)
        marquee_time = time_col.selectbox("Tip-off time", TIMES,
                                          index=TIMES.index(RULES["marquee"]["time"]),
                                          disabled=not marquee_on)
        marquee_days = day_col.multiselect(
            "Weekdays (day 1 is Monday)", logic.WEEKDAYS,
            default=[logic.WEEKDAYS[d - 1] for d in RULES["marquee"]["weekdays"]],
            disabled=not marquee_on)
        marquee_table = st.data_editor(
            pd.DataFrame(logic.sample_marquee_rows(), columns=["Home", "Away", "Meeting"]),
            key="marquee_editor", num_rows="dynamic", hide_index=True, disabled=not marquee_on,
            column_config={"Meeting": st.column_config.NumberColumn("Meeting", min_value=1, step=1)})

settings = {
    "daily_limit": daily if daily_on else None,
    "rest": rest if rest_on else None,
    "back_to_back": b2b if b2b_on else None,
    "no_three_in_row": three_on,
    "fixed": fixed_on,
    "marquee": marquee_on,
    "marquee_time": marquee_time,
    "marquee_weekdays": [logic.WEEKDAYS.index(name) + 1 for name in marquee_days],
}
rules, ignored_games = logic.build_rules(
    settings, fixed_table.to_dict("records"), marquee_table.to_dict("records"), teams, TIMES)

with tab_rules:
    if ignored_games:
        st.warning("Ignored, because the game does not exist in this league or the "
                   "row is incomplete: " + "; ".join(ignored_games))
    if marquee_on and not marquee_days:
        st.error("Choose at least one marquee weekday.")

# ---------- solving ----------

# Used to tell whether the settings changed since the last solve
current_key = repr((teams, days, rules, switches, node_limit))
blocked = bool(team_errors) or (marquee_on and not marquee_days)

st.sidebar.divider()
if st.sidebar.button("Solve schedule", type="primary", disabled=blocked):
    with st.spinner("Searching..."):
        result = logic.run_solver(teams, days, TIMES, rules, node_limit, switches)
    result.update(key=current_key, teams=teams, switches=switches)
    st.session_state["result"] = result
if blocked:
    st.sidebar.caption("Fix the problems in the League and Rules tabs first.")

# ---------- tab 3: the schedule ----------

with tab_schedule:
    result = st.session_state.get("result")
    if result is None:
        st.info("Press **Solve schedule** in the sidebar.")
    elif "error" in result:
        st.error(result["error"])
    else:
        if result["key"] != current_key:
            st.warning("Your settings changed after this schedule was made. "
                       "Press Solve schedule again to update it.")

        status, stats = result["status"], result["stats"]
        if status == "solved":
            st.success("Solved.")
        elif status == "node limit reached":
            st.warning("Node limit reached. This does not mean that no schedule "
                       "exists. Try other techniques, more days or a higher limit.")
        else:
            st.error("No schedule exists with these settings.")

        columns = st.columns(5)
        columns[0].metric("Nodes", f"{stats['nodes']:,}")
        columns[1].metric("Backtracks", f"{stats['backtracks']:,}")
        columns[2].metric("Constraint checks", f"{stats['checks']:,}")
        columns[3].metric("Pruned values", f"{stats['pruned']:,}")
        columns[4].metric("Runtime", f"{stats['runtime']:.3f} s")

        if result["schedule"]:
            if result["problems"]:
                st.error("The checker found problems: " + "; ".join(result["problems"]))
            else:
                st.success("Checker passed: every rule holds.")

            rows = logic.schedule_rows(result["schedule"], result["teams"])
            chosen = st.selectbox("Show games of", ["All teams"] + list(result["teams"]))
            if chosen != "All teams":
                rows = [row for row in rows if chosen in (row["Home"], row["Away"])]
            table = pd.DataFrame(rows)
            st.dataframe(table, hide_index=True)
            st.download_button("Download schedule (CSV)", table.to_csv(index=False),
                               file_name="schedule.csv", mime="text/csv")

            with st.expander("Team summary"):
                st.dataframe(pd.DataFrame(logic.team_summary(result["schedule"], result["teams"])),
                             hide_index=True)

# ---------- tab 4: compare the search techniques ----------

with tab_compare:
    st.subheader("Compare the search techniques")
    st.write("Runs five setups on your league and rules: plain backtracking, then "
             "adding forward checking, MRV, the degree tie-break and LCV one after "
             "another. Your technique checkboxes are ignored here.")
    st.caption("Each run stops at the node limit. This can take a minute or more "
               "when the league is hard, especially with LCV.")

    if st.button("Run all five setups", disabled=blocked):
        bar = st.progress(0.0, text="Starting...")
        rows, error = logic.compare_setups(
            teams, days, TIMES, rules, node_limit,
            on_progress=lambda number, name: bar.progress(number / 5, text=f"Running: {name}"))
        bar.empty()
        st.session_state["compare"] = {"rows": rows, "error": error, "key": current_key}

    comparison = st.session_state.get("compare")
    if comparison is None:
        st.info("Press **Run all five setups**.")
    elif comparison["error"]:
        st.error(comparison["error"])
    else:
        if comparison["key"] != current_key:
            st.warning("Your settings changed after this comparison was run.")
        table = pd.DataFrame(comparison["rows"])
        st.dataframe(table, hide_index=True)
        st.download_button("Download table (CSV)", table.to_csv(index=False),
                           file_name="comparison.csv", mime="text/csv")
        st.caption('"Node limit reached" does not mean that no schedule exists. '
                   "Constraint checks are counted differently with and without "
                   "forward checking, so compare checks only within the same method.")
