import streamlit as st
import pandas as pd
import requests
import os


def extract_matches(data):
    matches = []

    for type_match in data.get("typeMatches", []):
        for series_match in type_match.get("seriesMatches", []):
            series = series_match.get("seriesAdWrapper", {})

            for item in series.get("matches", []):
                info = item.get("matchInfo", {})
                venue = info.get("venueInfo", {})

                matches.append({
                    "match_id": info.get("matchId"),
                    "team1": info.get("team1", {}).get("teamName", "Team 1"),
                    "team2": info.get("team2", {}).get("teamName", "Team 2"),
                    "match": info.get("matchDesc", "Match"),
                    "match_format": info.get("matchFormat", "-"),
                    "series_name": series.get("seriesName", "-"),
                    "venue": venue.get("ground", "-"),
                    "city": venue.get("city", "-"),
                    "status": info.get("status", "-"),
                    "state": info.get("state", "-"),
                    "match_score": item.get("matchScore") or info.get("matchScore") or {},
                })

    return matches


api_urls = [
    ("Recent", "https://cricbuzz-cricket.p.rapidapi.com/matches/v1/recent"),
    ("Live", "https://cricbuzz-cricket.p.rapidapi.com/matches/v1/live"),
    ("Upcoming", "https://cricbuzz-cricket.p.rapidapi.com/matches/v1/upcoming"),
]

API_KEY = os.getenv("RAPIDAPI_KEY", "9f8508cb08msh34f06edaf9fce14p14a171jsn3647b30e1f54")

headers = {
    "x-rapidapi-key": "9f8508cb08msh34f06edaf9fce14p14a171jsn3647b30e1f54",
    "x-rapidapi-host": "cricbuzz-cricket.p.rapidapi.com",
    "CB-Loc": "IN",
    "CB-TZ": "+0530",
}


@st.cache_data(ttl=60)
def fetch_matches_list():
    combined = []
    for category, url in api_urls:
        try:
            response = requests.get(url, headers=headers, timeout=15)
            if response.status_code == 200:
                for m in extract_matches(response.json()):
                    m["category"] = category
                    combined.append(m)
        except requests.RequestException:
            continue
    return combined


@st.cache_data(ttl=120)
def fetch_scorecard(match_id):
    url = "https://cricbuzz-cricket.p.rapidapi.com/mcenter/v1/40381/scard"
    scard_headers = {
        "x-rapidapi-key": "9f8508cb08msh34f06edaf9fce14p14a171jsn3647b30e1f54",
        "x-rapidapi-host": "cricbuzz-cricket.p.rapidapi.com",
    }
    response = requests.get(url, headers=scard_headers, timeout=30)
    if response.status_code == 429:
        return None, "Rate limit hit (429)"
    response.raise_for_status()
    return response.json(), None


def format_team_innings(team_score_obj):
    if not team_score_obj:
        return "Score unavailable"
    parts = []
    for key, label in [("inngs1", "Innings 1"), ("inngs2", "Innings 2")]:
        inn = team_score_obj.get(key)
        if inn:
            parts.append(
                f"{label}: {inn.get('runs', '-')}/{inn.get('wickets', '-')} ({inn.get('overs', '-')} ov)"
            )
    return " | ".join(parts) if parts else "Yet to bat"


def render():
    st.header("📡 Cricbuzz Live Matches Dashboard")
    st.subheader("👇 Select a match")

    all_matches = fetch_matches_list()
    if not all_matches:
        st.info("⚠️ Matches kidaikkala or API response empty-ah irukku.")
        return

    match_options = list(range(len(all_matches)))
    selected_idx = st.selectbox(
        "Available matches:",
        options=match_options,
        format_func=lambda idx: (
            f"{all_matches[idx]['team1']} vs {all_matches[idx]['team2']} - {all_matches[idx]['match']}"
        ),
    )
    selected_match = all_matches[selected_idx]

    col1, col2 = st.columns(2)
    with col1:
        st.subheader(f"🏏{selected_match['team1']} VS {selected_match['team2']} - {selected_match['match_format']}")
    with col2:
        st.info(f"📆 Series: {selected_match['series_name']}")

    st.write("**🔍 Match:**", selected_match["match"])
    st.write("**🎯 Format:**", selected_match["match_format"])
    st.write("**📍 Venue:**", selected_match["venue"])
    st.write("**🏙️ City:**", selected_match["city"])
    st.write("**🔔 Status:**", selected_match["status"])
    st.write("**☑️ State:**", selected_match["state"])

    st.subheader("📈 Current Score")
    team1 = selected_match["team1"]
    team2 = selected_match["team2"]
    status = selected_match["status"]
    score = selected_match.get("match_score", {})

    team1_score_text = format_team_innings(score.get("team1Score"))
    team2_score_text = format_team_innings(score.get("team2Score"))

    winner = None
    if "won" in status.lower():
        if team1.lower() in status.lower():
            winner = team1
        elif team2.lower() in status.lower():
            winner = team2

    left, right = st.columns(2)
    with left:
        st.write(f"**{team1}**")
        (st.success if winner == team1 else st.info)(team1_score_text)
    with right:
        st.write(f"**{team2}**")
        (st.success if winner == team2 else st.info)(team2_score_text)

    st.divider()
    st.subheader("🗒️ Detailed Scorecard")

    match_id = selected_match.get("match_id")
    if st.button("🔎 Full Scorecard", type="primary"):
        if not match_id:
            st.warning("Intha match-ku Match ID kidaikkala.")
            return

        try:
            scard_data, error = fetch_scorecard(match_id)
        except requests.RequestException as e:
            st.error(f"Scorecard fetch panrathula error: {e}")
            return

        if error:
            st.warning(error)
            return

        if not scard_data:
            st.warning("Scorecard data empty-ah irukku.")
            return

        innings_list = scard_data.get("scorecard", [])
        if not innings_list:
            st.warning("Scorecard innings data kidaikkala (match innum start aagala or detail illa).")
            return

        tabs = st.tabs([
            f"Innings {i + 1} - {inn.get('batteamname', 'Team')}"
            for i, inn in enumerate(innings_list)
        ])

        for tab, inn in zip(tabs, innings_list):
            with tab:
                st.subheader(inn.get("batteamname", "Innings"))

                batting_rows = [
                    {
                        "Name": b.get("name"),
                        "Runs": b.get("runs"),
                        "Balls": b.get("balls"),
                        "4s": b.get("fours"),
                        "6s": b.get("sixes"),
                    }
                    for b in inn.get("batsman", [])
                ]
                bowling_rows = [
                    {
                        "Name": bw.get("name"),
                        "Overs": bw.get("overs"),
                        "Wickets": bw.get("wickets"),
                        "Runs": bw.get("runs"),
                        "Dots": bw.get("dots"),
                    }
                    for bw in inn.get("bowler", [])
                ]

                st.write("**Batting**")
                st.dataframe(pd.DataFrame(batting_rows), hide_index=True, use_container_width=True)

                st.write("**Bowling**")
                st.dataframe(pd.DataFrame(bowling_rows), hide_index=True, use_container_width=True)

                extras = inn.get("extras", {})
                st.markdown("#### Extras & Total")
                c1, c2, c3 = st.columns(3)
                c1.info(f"Byes: {extras.get('byes', 0)}")
                c2.info(f"Leg Byes: {extras.get('legbyes', 0)}")
                c3.info(f"Wides: {extras.get('wides', 0)}")

                c4, c5, c6, = st.columns(3)
                c4.info(f"No Balls: {extras.get('noballs', 0)}")
                c5.info(f"Penalty: {extras.get('penalty', 0)}")
                c6.error(f"Total Extras: {extras.get('total', 0)}")

                st.success(
                    f"Total Score: {inn.get('score', '-')}/{inn.get('wickets', '-')} "
                    f"({inn.get('overs', '-')} overs)"
                )

    st.divider()