import time
import pandas as pd
import requests
import streamlit as st

# -----------------------------
# CONFIG
# -----------------------------
HEADERS = {
    "x-rapidapi-key": "9f8508cb08msh34f06edaf9fce14p14a171jsn3647b30e1f54",
    "x-rapidapi-host": "cricbuzz-cricket.p.rapidapi.com",
}


# -----------------------------
# API FUNCTIONS
# -----------------------------
def _request_cricbuzz(url, params=None):
    for attempt in range(2):
        time.sleep(1.3)
        try:
            res = requests.get(
                url,
                headers=HEADERS,
                params=params,
                timeout=30,
            )

            if res.status_code == 429 and attempt == 0:
                time.sleep(2.0)
                continue

            if res.status_code != 200 or not res.text.strip():
                return None, f"Status {res.status_code}: {res.text[:200]}"

            return res.json(), None

        except requests.exceptions.RequestException as e:
            return None, str(e)

    return None, "Max retries reached"


@st.cache_data(ttl=3600)
def search_players_by_name(name_query):
    url = "https://cricbuzz-cricket.p.rapidapi.com/stats/v1/player/search"
    data, err = _request_cricbuzz(url, params={"plrN": name_query.strip()})
    if err or not data:
        return [], err
    return data.get("player", []), None


@st.cache_data(ttl=3600)
def fetch_player_info(player_id):
    url = f"https://cricbuzz-cricket.p.rapidapi.com/stats/v1/player/{player_id}"
    return _request_cricbuzz(url)


@st.cache_data(ttl=3600)
def fetch_player_career_bat(player_id):
    url = f"https://cricbuzz-cricket.p.rapidapi.com/stats/v1/player/{player_id}/batting"
    return _request_cricbuzz(url)


@st.cache_data(ttl=3600)
def fetch_player_career_bowl(player_id):
    url = f"https://cricbuzz-cricket.p.rapidapi.com/stats/v1/player/{player_id}/bowling"
    return _request_cricbuzz(url)


# -----------------------------
# DATAFRAME & UI HELPERS
# -----------------------------
def format_metric_value(val):
    if pd.isna(val) or str(val).strip() == "":
        return "N/A"
    if isinstance(val, (int, float)) and float(val).is_integer():
        return str(int(val))
    return str(val)


def career_json_to_df(stat_json):
    if (
        not stat_json
        or "headers" not in stat_json
        or "values" not in stat_json
    ):
        return None

    columns = stat_json["headers"]
    rows = []

    for item in stat_json["values"]:
        vals = item.get("values", [])
        if len(vals) == len(columns):
            rows.append(vals)

    if not rows:
        return None

    df = pd.DataFrame(rows, columns=columns)

    for col in df.columns:
        try:
            df[col] = pd.to_numeric(df[col])
        except Exception:
            pass

    return df


def render_career_overview_metrics(df, stat_type="batting"):
    if df is None or df.empty:
        return

    st.markdown("### 📊 Career Overview")

    stat_col = df.columns[0]
    format_cols = [c for c in df.columns[1:] if str(c).strip()]

    if not format_cols:
        return

    row_lookup = {}
    for _, row in df.iterrows():
        label = str(row[stat_col]).strip().lower()
        row_lookup[label] = row

    if stat_type == "batting":
        target_metrics = [
            ("Matches", ["matches", "m"]),
            ("Runs", ["runs", "r"]),
            ("Average", ["avg", "average"]),
            ("Strike Rate", ["sr", "strike rate"]),
        ]
    else:
        target_metrics = [
            ("Matches", ["matches", "m"]),
            ("Wickets", ["wkts", "wickets", "w"]),
            ("Average", ["avg", "average"]),
            ("Economy", ["eco", "economy"]),
        ]

    header_cols = st.columns(len(format_cols))
    for idx, fmt in enumerate(format_cols):
        with header_cols[idx]:
            st.markdown(f"**{fmt}**")

    for display_label, keys in target_metrics:
        matched_row = None
        for k in keys:
            if k in row_lookup:
                matched_row = row_lookup[k]
                break

        if matched_row is not None:
            metric_cols = st.columns(len(format_cols))
            for idx, fmt in enumerate(format_cols):
                val = matched_row.get(fmt, "N/A")
                with metric_cols[idx]:
                    st.metric(
                        label=display_label,
                        value=format_metric_value(val),
                    )

    st.divider()
    st.markdown("### 📋 Detailed Statistics")


def render_career_stat_tab(stat_json, player_name, stat_label, err=None):
    stat_df = career_json_to_df(stat_json)

    if stat_df is not None:
        render_career_overview_metrics(
            stat_df,
            stat_type="bowling" if stat_label.lower() == "bowling" else "batting",
        )

        st.dataframe(
            stat_df,
            use_container_width=True,
            hide_index=True,
        )

        safe_name = player_name.lower().replace(" ", "_")
        csv = stat_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            f"📥 Download {stat_label} CSV",
            csv,
            file_name=f"{safe_name}_{stat_label.lower()}.csv",
            mime="text/csv",
            key=f"download_{stat_label.lower()}_{safe_name}",
        )
    else:
        st.info(f"{stat_label} stats unavailable.")
        if err:
            st.caption(err)


# -----------------------------
# MAIN APP
# -----------------------------
def render():
    st.header("🏏 Cricket Player Statistics Dashboard")

    if "search_matches" not in st.session_state:
        st.session_state.search_matches = []

    if "selected_player_id" not in st.session_state:
        st.session_state.selected_player_id = None

    if "selected_player_name" not in st.session_state:
        st.session_state.selected_player_name = ""

    st.subheader("🔍 Search Player")

    with st.form("search_form"):
        name_col, button_col = st.columns([5, 1])
        with name_col:
            player_name = st.text_input(
                "Enter player Name",
                placeholder="Virat Kohli, MS Dhoni, Rohit Sharma...",
            )

        with button_col:
            st.write("")
            submitted = st.form_submit_button(
                "Search",
                use_container_width=True,
            )

    if submitted:
        query = player_name.strip()

        if not query:
            st.warning("Please enter player name.")
            return

        with st.spinner("Searching players..."):
            matches, search_err = search_players_by_name(query)

        valid_matches = [
            p for p in matches
            if "id" in p and str(p["id"]).isdigit() and "name" in p
        ]

        if not valid_matches:
            st.info("No players found.")
            if search_err:
                st.caption(search_err)
            return

        st.session_state.search_matches = valid_matches
        st.session_state.selected_player_id = int(valid_matches[0]["id"])
        st.session_state.selected_player_name = valid_matches[0]["name"]

    if not st.session_state.search_matches:
        return

    matches = st.session_state.search_matches

    if len(matches) > 1:
        options = {
            f"{p['name']} | {p.get('teamName', 'N/A')} | ID:{p['id']}": int(p["id"])
            for p in matches
        }

        selected_label = st.selectbox(
            "Select Player",
            list(options.keys()),
        )

        selected_id = options[selected_label]
        selected_name = selected_label.split("|")[0].strip()
    else:
        selected_id = int(matches[0]["id"])
        selected_name = matches[0]["name"]

    st.session_state.selected_player_id = selected_id
    st.session_state.selected_player_name = selected_name

    st.success(f"Selected Player : {selected_name}")

    profile_tab, batting_tab, bowling_tab = st.tabs(
        [
            "👤 Profile",
            "🏏 Batting",
            "⚡ Bowling",
        ]
    )

    # ==================================================
    # PROFILE TAB
    # ==================================================
    with profile_tab:
        with st.spinner("Loading player profile..."):
            info, info_err = fetch_player_info(selected_id)

        if not info:
            st.info("Profile details currently unavailable")
            if info_err:
                st.caption(info_err)
        else:
            col1, col2, col3 = st.columns(3)

            with col1:
                st.markdown("### 🏏 Cricket")
                st.write("Role:", info.get("role") or "N/A")
                st.write("Batting:", info.get("bat") or "N/A")
                st.write("Bowling:", info.get("bowl") or "N/A")
                st.write("International Team:", info.get("intlTeam") or "N/A")

            with col2:
                st.markdown("### 👤 Personal")
                st.write("DOB:", info.get("DoB") or "N/A")
                st.write("Birth Place:", info.get("birthPlace") or "N/A")

            with col3:
                st.markdown("### 🏆 Teams Played For")
                teams = info.get("teams")

                if teams:
                    team_list = [
                        team.strip()
                        for team in teams.split(",")
                        if team.strip()
                    ]
                    top_teams = team_list[:6]
                    remaining_teams = team_list[6:]

                    for team in top_teams:
                        st.markdown(f"• {team}")

                    if remaining_teams:
                        with st.expander(f"Show all {len(team_list)} teams"):
                            for team in team_list:
                                st.markdown(f"• {team}")
                else:
                    st.info("No team information available")

    # ==================================================
    # BATTING TAB
    # ==================================================
    with batting_tab:
        with st.spinner("Loading batting stats..."):
            bat_json, bat_err = fetch_player_career_bat(selected_id)

        render_career_stat_tab(
            bat_json,
            selected_name,
            "Batting",
            err=bat_err,
        )

    # ==================================================
    # BOWLING TAB
    # ==================================================
    with bowling_tab:
        with st.spinner("Loading bowling stats..."):
            bowl_json, bowl_err = fetch_player_career_bowl(selected_id)

        render_career_stat_tab(
            bowl_json,
            selected_name,
            "Bowling",
            err=bowl_err,
        )


# -----------------------------
# RUN APP
# -----------------------------
if __name__ == "__main__":
    render()