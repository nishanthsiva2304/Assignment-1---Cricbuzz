import streamlit as st
from views import live_matches, player_stats, sql_analytics, crud_operations

st.set_page_config(
    page_title="Cricbuzz LiveStats",
    page_icon="🏏",
    layout="wide",
)

PAGE_DESCRIPTIONS = {
    "Live Matches 🗺️": [
        "Displays live match updates, scores, and recent match flow.",
        "Lets you check active match status and venue details quickly.",
        "Tracks ongoing series and match highlights in a single view.",
    ],
    "Players Stats 📊": [
        "Shows clear batting and bowling performance statistics.",
        "Helps compare format-wise stats and key player metrics.",
        "Makes it easy to spot top-performing players quickly.",
    ],
    "SQL Analytics 📈": [
        "Lets you select and view SQL queries for Questions 1 to 25.",
        "Runs live queries on cricbuzz_db and displays result tables.",
        "Allows downloading query outputs as a CSV file.",
    ],
    "CRUD Operations 🛠️": [
        "Used to create, read, update, and delete player records.",
        "Lets you manage database entries directly through simple forms.",
        "Safely saves new player details and edits to the database.",
    ],
}

page = st.sidebar.selectbox(
    "**Choose a page:**",
    list(PAGE_DESCRIPTIONS.keys()),
)

with st.sidebar:
    st.divider()
    st.markdown("### About this section")
    for point in PAGE_DESCRIPTIONS.get(page, []):
        st.markdown(f"* {point}")


if page == "Live Matches 🗺️":
    live_matches.render()
elif page == "Players Stats 📊":
    player_stats.render()
elif page == "SQL Analytics 📈":
    sql_analytics.render()
else:
    crud_operations.render()