import pandas as pd
import mysql.connector
import streamlit as st


def get_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="cricbuzz",
    )


def insert_player(player_id, name, matches, innings, runs, average):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO crud_operations
            (Player_id, Players_name, Matches, Innings, Runs, Average)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (int(player_id), name.strip(), int(matches), int(innings), int(runs), float(average)),
    )
    conn.commit()
    cur.close()
    conn.close()


def fetch_players(search_name=""):
    conn = get_connection()
    if search_name.strip():
        query = """
            SELECT Player_id, Players_name, Matches, Innings, Runs, Average
            FROM crud_operations
            WHERE Players_name LIKE %s
            ORDER BY Runs DESC
        """
        df = pd.read_sql(query, conn, params=(f"%{search_name.strip()}%",))
    else:
        query = """
            SELECT Player_id, Players_name, Matches, Innings, Runs, Average
            FROM crud_operations
            ORDER BY Runs DESC
        """
        df = pd.read_sql(query, conn)
    conn.close()
    return df


def update_player_by_name(old_name, new_pid, new_name, matches, innings, runs, average):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE crud_operations
        SET Player_id = %s, Players_name = %s, Matches = %s,
            Innings = %s, Runs = %s, Average = %s
        WHERE Players_name = %s
        """,
        (
            int(new_pid),
            new_name.strip(),
            int(matches),
            int(innings),
            int(runs),
            float(average),
            old_name,
        ),
    )
    conn.commit()
    updated = cur.rowcount
    cur.close()
    conn.close()
    return updated


def delete_player_by_name(player_name):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM crud_operations WHERE Players_name = %s", (player_name,))
    conn.commit()
    deleted = cur.rowcount
    cur.close()
    conn.close()
    return deleted


def render():
    st.header("🔧 CRUD Operations")
    st.subheader("Create, Read, Update, Delete Players Records")

    operations = st.selectbox(
        "Choose an Operation:",
        [
            "Create (Add Player)",
            "Read (View Details)",
            "Update (Edit Details)",
            "Delete (Remove Player)",
        ],
    )

    # 1. CREATE
    if operations == "Create (Add Player)":
        st.subheader("Add Player")
        with st.form("create_player", clear_on_submit=True):
            st.subheader("Enter Player Details")
            c1, c2 = st.columns(2)
            with c1:
                player_id = st.number_input("Player ID", min_value=0, step=1)
                player_name = st.text_input("Player Name", max_chars=100)
                matches = st.number_input("Matches", min_value=0, step=1)
            with c2:
                innings = st.number_input("Innings", min_value=0, step=1)
                runs = st.number_input("Runs", min_value=0, step=1)
                average = round(runs / innings, 2) if innings > 0 else 0.0
                st.number_input("Average", value=float(average), disabled=True)

            submit = st.form_submit_button("Add Player", type="primary")
            if submit:
                if not player_name.strip():
                    st.error("Please enter Player Name")
                else:
                    try:
                        insert_player(player_id, player_name, matches, innings, runs, average)
                        st.success(f"Player **{player_name.strip()}** added successfully!")
                    except mysql.connector.Error as err:
                        st.error(f"DB Error: {err}")
        st.divider()

    # 2. READ
    elif operations == "Read (View Details)":
        st.subheader("View All Players")
        
        explore = st.button("Explore Data", type="primary")
        c1, c2 = st.columns(2)
        with c2:
            search_name = st.text_input(
                "Search by Player Name:",
                value="",
                max_chars=50,
                placeholder="Virat Kohli",
            )
        df = fetch_players(search_name)
        if explore:
            c1.success(f"Found {len(df)} Players in Database")
            st.dataframe(df, use_container_width=True)
            st.download_button(
                label="Download CSV",
                data=df.to_csv(index=False),
                file_name="players_data.csv",
                mime="csv",
            )
        if search_name.strip():
            st.write(f"Filtering by: **{search_name.strip()}**")

        

    # 3. UPDATE (By Player Name)
    elif operations == "Update (Edit Details)":
        st.subheader("Update Player Info")
        search = st.text_input(
            "Search Player Name to Update (leave empty to see all):",
            value="",
            max_chars=50,
            placeholder="Rohit Sharma",
        )

        matched_df = fetch_players(search)
        if matched_df.empty:
            st.warning("Player Name not found in database")
        else:
            player_names = matched_df["Players_name"].tolist()
            selected_name = st.selectbox("Select Player to Update:", player_names)
            row = matched_df[matched_df["Players_name"] == selected_name].iloc[0]

            st.subheader("Current Information:")
            st.info(
                f"Name: **{row['Players_name']}** | Player ID: {row['Player_id']} | "
                f"Matches: {row['Matches']} | Innings: {row['Innings']} | "
                f"Runs: {row['Runs']} | Avg: {row['Average']}"
            )

            with st.form(f"update_form_{selected_name}"):
                st.subheader("Update New Information")
                c1, c2 = st.columns(2)
                with c1:
                    new_name = st.text_input(
                        "Player Name", max_chars=100, value=str(row["Players_name"])
                    )
                    new_pid = st.number_input(
                        "Player ID", min_value=1, step=1, value=int(row["Player_id"])
                    )
                    new_matches = st.number_input(
                        "Matches", min_value=0, step=1, value=int(row["Matches"])
                    )
                with c2:
                    new_innings = st.number_input(
                        "Innings", min_value=0, step=1, value=int(row["Innings"])
                    )
                    new_runs = st.number_input(
                        "Runs", min_value=0, step=1, value=int(row["Runs"])
                    )
                    new_avg = round(new_runs / new_innings, 2) if new_innings > 0 else 0.0
                    st.number_input("Average", value=float(new_avg), disabled=True)

                submit = st.form_submit_button("Update Details", type="primary")
                if submit:
                    if not new_name.strip():
                        st.error("Player Name empty-ah irukka koodathu.")
                    else:
                        try:
                            update_player_by_name(
                                selected_name,
                                new_pid,
                                new_name,
                                new_matches,
                                new_innings,
                                new_runs,
                                new_avg,
                            )
                            st.success(f"Player **{new_name.strip()}** updated successfully!")
                            st.rerun()
                        except mysql.connector.Error as err:
                            st.error(f"DB Error: {err}")
        st.divider()

    # 4. DELETE (By Player Name)
    elif operations == "Delete (Remove Player)":
        st.subheader("Delete Player Record")
        st.warning("⚠️ Warning: This action cannot be undone!")
        search = st.text_input(
            "Search Player Name to Delete (leave empty to see all):",
            value="",
            max_chars=50,
            placeholder="Babar Azam",
        )

        matched_df = fetch_players(search)
        if matched_df.empty:
            st.warning("Player Name not found in database")
        else:
            player_names = matched_df["Players_name"].tolist()
            selected_name = st.selectbox("Select Player to Delete:", player_names)
            row = matched_df[matched_df["Players_name"] == selected_name].iloc[0]

            st.error(
                f"You are about to delete: **{row['Players_name']}** "
                f"(Matches: {row['Matches']}, Runs: {row['Runs']})"
            )
            confirm_text = f"DELETE {selected_name}"
            delete_input = st.text_input(
                f"Type '{confirm_text}' to confirm:",
                value="",
                max_chars=120,
            )

            if delete_input.strip() == confirm_text:
                if st.button("🗑️ Confirm Deletion", type="primary"):
                    delete_player_by_name(selected_name)
                    st.success(f"**{selected_name}** record deleted!")
                    st.rerun()
            elif delete_input:
                st.caption(f"Enter exactly `{confirm_text}`")