import pandas as pd
import pymysql
import streamlit as st

QUERIES = {
    "1. Find all players who represent India.": """
SELECT
    full_name,
    role,
    batting_style,
    bowling_style
FROM players
WHERE country = 'India'
ORDER BY full_name;
""".strip(),
    "2. Show all cricket matches that were played in the last few days.": """
SELECT
    m.match_description,
    m.team1_name,
    m.team2_name,
    CONCAT(COALESCE(v.venue_name, 'Unknown Venue'), ' (', COALESCE(v.city, 'Unknown City'), ')') AS venue_with_city,
    m.match_date
FROM matches m
LEFT JOIN venues v ON m.venue_id = v.venue_id
WHERE m.match_date IS NOT NULL
ORDER BY m.match_date DESC, m.match_id DESC;
""".strip(),
    "3. List the top 10 highest run scorers in ODI cricket.": """
SELECT
    COALESCE(p.full_name, CONCAT('Player ', b.player_id)) AS batter_name,
    COUNT(*) AS innings_played,
    SUM(b.runs_scored) AS total_runs,
    SUM(CASE WHEN COALESCE(b.is_out, 0) = 1 THEN 1 ELSE 0 END) AS dismissals,
    ROUND(
        SUM(b.runs_scored) / NULLIF(SUM(CASE WHEN COALESCE(b.is_out, 0) = 1 THEN 1 ELSE 0 END), 0),
        2
    ) AS batting_average,
    SUM(CASE WHEN b.runs_scored >= 100 THEN 1 ELSE 0 END) AS hundreds
FROM batting_innings b
LEFT JOIN players p ON b.player_id = p.player_id
GROUP BY b.player_id, COALESCE(p.full_name, CONCAT('Player ', b.player_id))
ORDER BY total_runs DESC
LIMIT 10;
""".strip(),
    "4. Display all cricket venues that have a seating capacity of more than 25,000 spectators.": """
SELECT
    venue_name,
    city,
    country,
    capacity
FROM venues
WHERE capacity > 25000
ORDER BY capacity DESC;
""".strip(),
    "5. Calculate how many matches each team has won.": """
SELECT
    TRIM(winner_team) AS team_name,
    COUNT(*) AS total_wins
FROM matches
WHERE winner_team IS NOT NULL
  AND TRIM(winner_team) <> ''
GROUP BY TRIM(winner_team)
ORDER BY total_wins DESC, team_name ASC;
""".strip(),
    "6. Count how many players belong to each playing role (like Batsman, Bowler, All-rounder, Wicket-keeper).": """
SELECT
    role,
    COUNT(*) AS player_count
FROM players
WHERE role IS NOT NULL AND TRIM(role) <> ''
GROUP BY role
ORDER BY player_count DESC, role;
""".strip(),
    "7. Find the highest individual batting score achieved in each cricket format (Test, ODI, T20I).": """
SELECT
    CASE TRIM(m.format_type)
        WHEN 'TEST' THEN 'Test'
        WHEN 'ODI' THEN 'ODI'
        WHEN 'T20' THEN 'T20I'
        ELSE TRIM(m.format_type)
    END AS cricket_format,
    MAX(bi.runs_scored) AS highest_score
FROM batting_innings bi
JOIN matches m
    ON bi.match_id = m.match_id
WHERE TRIM(m.format_type) IN ('TEST', 'ODI', 'T20')
  AND bi.runs_scored IS NOT NULL
GROUP BY TRIM(m.format_type)
ORDER BY FIELD(TRIM(m.format_type), 'TEST', 'ODI', 'T20');
""".strip(),
    "8. Show all cricket series that started in the year 2026.": """
SELECT
    series_name,
    host_country,
    match_type,
    start_date,
    planned_matches AS total_matches_planned
FROM series
WHERE CAST(start_date AS CHAR) LIKE '%2026%'
ORDER BY start_date ASC, series_name ASC;
""".strip(),
    "9. Find maximum runs and maximum wickets across formats.": """
SELECT
    MAX(total_runs) AS max_runs_in_format,
    MAX(total_wickets) AS max_wickets_in_format
FROM (
    SELECT
        p.player_id,
        m.format_type,
        SUM(COALESCE(bi.runs_scored, 0)) AS total_runs,
        0 AS total_wickets
    FROM players p
    JOIN batting_innings bi ON p.player_id = bi.player_id
    JOIN matches m ON bi.match_id = m.match_id
    GROUP BY p.player_id, m.format_type
    UNION ALL
    SELECT
        p.player_id,
        m.format_type,
        0 AS total_runs,
        SUM(COALESCE(bwi.wickets_taken, 0)) AS total_wickets
    FROM players p
    JOIN bowling_innings bwi ON p.player_id = bwi.player_id
    JOIN matches m ON bwi.match_id = m.match_id
    GROUP BY p.player_id, m.format_type
) t;
""".strip(),
    "10. Get details of the last 20 completed matches.": """
SELECT
    m.match_description,
    m.team1_name,
    m.team2_name,
    m.winner_team,
    CASE
        WHEN m.win_margin IS NULL OR m.win_margin = 0 THEN '—'
        ELSE CAST(m.win_margin AS CHAR)
    END AS win_margin_display,
    COALESCE(NULLIF(TRIM(m.win_type), ''), '—') AS win_type_display,
    COALESCE(v.venue_name, 'Unknown Venue') AS venue_name
FROM matches m
LEFT JOIN venues v ON m.venue_id = v.venue_id
WHERE m.winner_team IS NOT NULL
  AND TRIM(m.winner_team) <> ''
ORDER BY
    COALESCE(
        STR_TO_DATE(CAST(m.match_date AS CHAR), '%Y-%m-%d'),
        STR_TO_DATE(CAST(m.match_date AS CHAR), '%d-%m-%Y'),
        STR_TO_DATE(CAST(m.match_date AS CHAR), '%Y-%m-%d %H:%i:%s')
    ) DESC,
    m.match_id DESC
LIMIT 20;
""".strip(),
    "11. Compare each player's performance across different cricket formats.": """
SELECT
    player_name,
    test_runs,
    odi_runs,
    t20i_runs,
    overall_batting_avg
FROM (
    SELECT
        p.full_name AS player_name,
        SUM(CASE WHEN UPPER(TRIM(m.format_type)) = 'TEST' THEN COALESCE(bi.runs_scored, 0) ELSE 0 END) AS test_runs,
        SUM(CASE WHEN UPPER(TRIM(m.format_type)) = 'ODI' THEN COALESCE(bi.runs_scored, 0) ELSE 0 END) AS odi_runs,
        SUM(CASE WHEN UPPER(TRIM(m.format_type)) IN ('T20I', 'T20') THEN COALESCE(bi.runs_scored, 0) ELSE 0 END) AS t20i_runs,
        ROUND(
            SUM(COALESCE(bi.runs_scored, 0)) / NULLIF(
                SUM(CASE WHEN COALESCE(bi.is_out, 1) = 1 THEN 1 ELSE 0 END),
                0
            ),
            2
        ) AS overall_batting_avg,
        COUNT(DISTINCT
            CASE
                WHEN UPPER(TRIM(m.format_type)) IN ('T20I', 'T20') THEN 'T20I'
                ELSE UPPER(TRIM(m.format_type))
            END
        ) AS format_count
    FROM players p
    JOIN batting_innings bi ON p.player_id = bi.player_id
    JOIN matches m ON bi.match_id = m.match_id
    WHERE m.format_type IS NOT NULL
      AND TRIM(m.format_type) <> ''
    GROUP BY p.player_id, p.full_name
    HAVING format_count >= 2
) AS format_summary
ORDER BY (test_runs + odi_runs + t20i_runs) DESC, player_name ASC;
""".strip(),
    "12. Analyze each international team's performance when playing at home versus playing away.": """
SELECT
    team_name,
    SUM(CASE WHEN location_type = 'Home' AND is_win = 1 THEN 1 ELSE 0 END) AS home_wins,
    SUM(CASE WHEN location_type = 'Away' AND is_win = 1 THEN 1 ELSE 0 END) AS away_wins,
    SUM(CASE WHEN is_win = 1 THEN 1 ELSE 0 END) AS total_wins
FROM (
    SELECT
        TRIM(m.team1_name) AS team_name,
        CASE
            WHEN v.country IS NOT NULL
             AND TRIM(v.country) <> ''
             AND LOWER(TRIM(v.country)) = LOWER(TRIM(m.team1_name))
            THEN 'Home'
            ELSE 'Away'
        END AS location_type,
        CASE
            WHEN m.winner_team IS NOT NULL
             AND LOWER(TRIM(m.winner_team)) = LOWER(TRIM(m.team1_name))
            THEN 1
            ELSE 0
        END AS is_win
    FROM matches m
    LEFT JOIN venues v ON m.venue_id = v.venue_id
    WHERE TRIM(m.team1_name) IN (
        'India', 'Australia', 'England', 'South Africa', 'New Zealand',
        'Pakistan', 'Sri Lanka', 'Bangladesh', 'Afghanistan', 'West Indies',
        'Ireland', 'Zimbabwe', 'Nepal', 'Namibia', 'United Arab Emirates',
        'UAE', 'Kuwait', 'Cambodia', 'Indonesia', 'Maldives', 'Scotland',
        'Netherlands', 'Oman', 'United States', 'USA', 'Canada'
    )

    UNION ALL

    SELECT
        TRIM(m.team2_name) AS team_name,
        CASE
            WHEN v.country IS NOT NULL
             AND TRIM(v.country) <> ''
             AND LOWER(TRIM(v.country)) = LOWER(TRIM(m.team2_name))
            THEN 'Home'
            ELSE 'Away'
        END AS location_type,
        CASE
            WHEN m.winner_team IS NOT NULL
             AND LOWER(TRIM(m.winner_team)) = LOWER(TRIM(m.team2_name))
            THEN 1
            ELSE 0
        END AS is_win
    FROM matches m
    LEFT JOIN venues v ON m.venue_id = v.venue_id
    WHERE TRIM(m.team2_name) IN (
        'India', 'Australia', 'England', 'South Africa', 'New Zealand',
        'Pakistan', 'Sri Lanka', 'Bangladesh', 'Afghanistan', 'West Indies',
        'Ireland', 'Zimbabwe', 'Nepal', 'Namibia', 'United Arab Emirates',
        'UAE', 'Kuwait', 'Cambodia', 'Indonesia', 'Maldives', 'Scotland',
        'Netherlands', 'Oman', 'United States', 'USA', 'Canada'
    )
) AS intl_team_matches
GROUP BY team_name
ORDER BY total_wins DESC, home_wins DESC, away_wins DESC, team_name ASC;
""".strip(),
    "13. Identify batting partnerships where two consecutive batsmen scored a combined total of 100 or more runs in the same innings.": """
SELECT
    p1.full_name AS batsman_1,
    p2.full_name AS batsman_2,
    (COALESCE(b1.runs_scored, 0) + COALESCE(b2.runs_scored, 0)) AS combined_runs,
    b1.innings_no,
    b1.match_id,
    b1.team_name,
    b1.batting_position AS pos_1,
    b2.batting_position AS pos_2
FROM batting_innings b1
JOIN batting_innings b2
    ON b1.match_id = b2.match_id
   AND b1.team_name = b2.team_name
   AND b1.innings_no = b2.innings_no
   AND b2.batting_position = b1.batting_position + 1
JOIN players p1 ON b1.player_id = p1.player_id
JOIN players p2 ON b2.player_id = p2.player_id
WHERE (COALESCE(b1.runs_scored, 0) + COALESCE(b2.runs_scored, 0)) >= 100
ORDER BY combined_runs DESC, b1.match_id ASC, b1.innings_no ASC;
""".strip(),
    "14. Examine bowling performance at different venues.": """
SELECT
    p.full_name AS bowler_name,
    v.venue_name,
    COUNT(DISTINCT m_stats.match_id) AS matches_played,
    SUM(m_stats.match_wickets) AS total_wickets,
    ROUND(AVG(m_stats.match_economy), 2) AS avg_economy_rate
FROM (
    SELECT
        bw.player_id,
        bw.match_id,
        m.venue_id,
        SUM(COALESCE(bw.overs_bowled, 0)) AS total_overs,
        SUM(COALESCE(bw.wickets_taken, 0)) AS match_wickets,
        AVG(bw.economy_rate) AS match_economy
    FROM bowling_innings bw
    JOIN matches m ON bw.match_id = m.match_id
    WHERE m.venue_id IS NOT NULL
    GROUP BY bw.player_id, bw.match_id, m.venue_id
    HAVING total_overs >= 4
) AS m_stats
JOIN players p ON m_stats.player_id = p.player_id
JOIN venues v ON m_stats.venue_id = v.venue_id
GROUP BY p.player_id, p.full_name, v.venue_id, v.venue_name
HAVING matches_played >= 3
ORDER BY total_wickets DESC, avg_economy_rate ASC, bowler_name ASC;
""".strip(),
    "15. Identify players who perform exceptionally well in close matches.": """
SELECT
    p.full_name AS player_name,
    COUNT(DISTINCT bi.match_id) AS close_matches_played,
    ROUND(AVG(COALESCE(bi.runs_scored, 0)), 2) AS avg_runs_scored,
    COUNT(DISTINCT
        CASE
            WHEN m.winner_team IS NOT NULL
             AND TRIM(m.winner_team) <> ''
             AND LOWER(TRIM(bi.team_name)) = LOWER(TRIM(m.winner_team))
            THEN m.match_id
        END
    ) AS close_match_wins
FROM batting_innings bi
JOIN matches m ON bi.match_id = m.match_id
JOIN players p ON bi.player_id = p.player_id
WHERE m.win_margin IS NOT NULL
  AND m.win_margin > 0
  AND m.win_type IS NOT NULL
  AND (
      (LOWER(TRIM(m.win_type)) LIKE '%run%' AND m.win_margin < 50)
      OR
      (LOWER(TRIM(m.win_type)) LIKE '%wicket%' AND m.win_margin < 5)
  )
GROUP BY p.player_id, p.full_name
HAVING close_matches_played >= 1
ORDER BY close_match_wins DESC, avg_runs_scored DESC, close_matches_played DESC, player_name ASC;
""".strip(),
    "16. Track how players' batting performance changes over different years.": """
SELECT
    p.full_name AS player_name,
    pm.match_year,
    COUNT(DISTINCT pm.match_id) AS matches_played,
    ROUND(AVG(pm.match_runs), 2) AS avg_runs_per_match,
    ROUND(AVG(pm.match_strike_rate), 2) AS avg_strike_rate
FROM (
    SELECT
        bi.player_id,
        bi.match_id,
        YEAR(m.match_date) AS match_year,
        SUM(COALESCE(bi.runs_scored, 0)) AS match_runs,
        CASE
            WHEN SUM(COALESCE(bi.balls_faced, 0)) > 0
            THEN (SUM(COALESCE(bi.runs_scored, 0)) / SUM(COALESCE(bi.balls_faced, 0))) * 100
            ELSE NULL
        END AS match_strike_rate
    FROM batting_innings bi
    JOIN matches m ON bi.match_id = m.match_id
    WHERE m.match_date IS NOT NULL
      AND YEAR(m.match_date) >= 2020
    GROUP BY bi.player_id, bi.match_id, YEAR(m.match_date)
) AS pm
JOIN players p ON pm.player_id = p.player_id
GROUP BY p.player_id, p.full_name, pm.match_year
HAVING matches_played >= 5
ORDER BY pm.match_year DESC, avg_runs_per_match DESC, player_name ASC;
""".strip(),
    "17. Investigate whether winning the toss gives teams an advantage in winning matches.": """
SELECT
    CASE
        WHEN LOWER(TRIM(toss_decision)) LIKE '%bat%' THEN 'Bat First'
        WHEN LOWER(TRIM(toss_decision)) LIKE '%bowl%' OR LOWER(TRIM(toss_decision)) LIKE '%field%' THEN 'Bowl First'
        ELSE TRIM(toss_decision)
    END AS toss_decision_group,
    COUNT(*) AS total_toss_wins,
    SUM(
        CASE
            WHEN winner_team IS NOT NULL
             AND TRIM(winner_team) <> ''
             AND LOWER(TRIM(winner_team)) = LOWER(TRIM(toss_winner))
            THEN 1
            ELSE 0
        END
    ) AS toss_and_match_wins,
    ROUND(
        (
            SUM(
                CASE
                    WHEN winner_team IS NOT NULL
                     AND TRIM(winner_team) <> ''
                     AND LOWER(TRIM(winner_team)) = LOWER(TRIM(toss_winner))
                    THEN 1
                    ELSE 0
                END
            ) * 100.0
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS win_percentage
FROM matches
WHERE toss_winner IS NOT NULL
  AND TRIM(toss_winner) <> ''
  AND toss_decision IS NOT NULL
  AND TRIM(toss_decision) <> ''
GROUP BY toss_decision_group
ORDER BY win_percentage DESC, toss_decision_group ASC;
""".strip(),
    "18. Find the most economical bowlers in limited-overs cricket (ODI and T20 formats).": """
SELECT
    p.full_name AS bowler_name,
    COUNT(DISTINCT bw.match_id) AS matches_played,
    ROUND(AVG(bw.overs_bowled), 2) AS avg_overs_per_match,
    SUM(COALESCE(bw.wickets_taken, 0)) AS total_wickets,
    ROUND(
        (SUM(COALESCE(bw.runs_conceded, 0)) * 6.0) /
        NULLIF(SUM(FLOOR(bw.overs_bowled) * 6 + ROUND((bw.overs_bowled - FLOOR(bw.overs_bowled)) * 10)), 0),
        2
    ) AS overall_economy_rate
FROM bowling_innings bw
JOIN matches m ON bw.match_id = m.match_id
JOIN players p ON bw.player_id = p.player_id
WHERE LOWER(TRIM(m.format_type)) IN ('odi', 't20', 't20i')
GROUP BY p.player_id, p.full_name
HAVING matches_played >= 3
   AND avg_overs_per_match >= 2
ORDER BY overall_economy_rate ASC, total_wickets DESC;
""".strip(),
    "19. Determine which batsmen are most consistent in their scoring.": """
SELECT
    p.full_name AS batsman_name,
    COUNT(*) AS innings_count,
    ROUND(AVG(COALESCE(bi.runs_scored, 0)), 2) AS avg_runs_scored,
    ROUND(STDDEV(COALESCE(bi.runs_scored, 0)), 2) AS std_dev_runs,
    ROUND(AVG(COALESCE(bi.balls_faced, 0)), 1) AS avg_balls_faced
FROM batting_innings bi
JOIN matches m ON bi.match_id = m.match_id
JOIN players p ON bi.player_id = p.player_id
WHERE m.match_date IS NOT NULL
  AND YEAR(m.match_date) >= 2022
  AND COALESCE(bi.balls_faced, 0) >= 10
GROUP BY p.player_id, p.full_name
HAVING innings_count >= 2
ORDER BY std_dev_runs ASC, avg_runs_scored DESC, batsman_name ASC;
""".strip(),
    "20. Analyze how many matches each player has played in different cricket formats and their batting average in each format.": """
WITH player_format_matches AS (
    SELECT
        bi.player_id,
        m.match_id,
        CASE
            WHEN LOWER(TRIM(m.format_type)) LIKE '%test%' THEN 'Test'
            WHEN LOWER(TRIM(m.format_type)) LIKE '%odi%' THEN 'ODI'
            WHEN LOWER(TRIM(m.format_type)) LIKE '%t20%' THEN 'T20'
            ELSE TRIM(m.format_type)
        END AS fmt
    FROM batting_innings bi
    JOIN matches m ON bi.match_id = m.match_id
    GROUP BY bi.player_id, m.match_id, fmt
),
player_format_batting AS (
    SELECT
        bi.player_id,
        CASE
            WHEN LOWER(TRIM(m.format_type)) LIKE '%test%' THEN 'Test'
            WHEN LOWER(TRIM(m.format_type)) LIKE '%odi%' THEN 'ODI'
            WHEN LOWER(TRIM(m.format_type)) LIKE '%t20%' THEN 'T20'
            ELSE TRIM(m.format_type)
        END AS fmt,
        SUM(COALESCE(bi.runs_scored, 0)) AS total_runs,
        SUM(CASE WHEN bi.is_out = 1 THEN 1 ELSE 0 END) AS dismissals
    FROM batting_innings bi
    JOIN matches m ON bi.match_id = m.match_id
    GROUP BY bi.player_id, fmt
),
match_counts AS (
    SELECT
        player_id,
        COUNT(DISTINCT match_id) AS total_matches,
        COUNT(DISTINCT CASE WHEN fmt = 'Test' THEN match_id END) AS test_matches,
        COUNT(DISTINCT CASE WHEN fmt = 'ODI' THEN match_id END) AS odi_matches,
        COUNT(DISTINCT CASE WHEN fmt = 'T20' THEN match_id END) AS t20_matches
    FROM player_format_matches
    GROUP BY player_id
)
SELECT
    p.full_name AS player_name,
    mc.total_matches,
    mc.test_matches,
    ROUND(
        (SELECT b.total_runs / NULLIF(b.dismissals, 0)
         FROM player_format_batting b
         WHERE b.player_id = p.player_id AND b.fmt = 'Test'),
        2
    ) AS test_batting_avg,
    mc.odi_matches,
    ROUND(
        (SELECT b.total_runs / NULLIF(b.dismissals, 0)
         FROM player_format_batting b
         WHERE b.player_id = p.player_id AND b.fmt = 'ODI'),
        2
    ) AS odi_batting_avg,
    mc.t20_matches,
    ROUND(
        (SELECT b.total_runs / NULLIF(b.dismissals, 0)
         FROM player_format_batting b
         WHERE b.player_id = p.player_id AND b.fmt = 'T20'),
        2
    ) AS t20_batting_avg
FROM match_counts mc
JOIN players p ON mc.player_id = p.player_id
WHERE mc.total_matches >= 20
ORDER BY mc.total_matches DESC, p.full_name ASC;
""".strip(),
    "21. Create a comprehensive performance ranking system for players.": """
WITH bat_stats AS (
    SELECT
        bi.player_id,
        m.format_type,
        SUM(COALESCE(bi.runs_scored, 0)) AS runs_scored,
        CASE
            WHEN SUM(CASE WHEN bi.is_out = 1 THEN 1 ELSE 0 END) > 0
            THEN SUM(COALESCE(bi.runs_scored, 0)) / SUM(CASE WHEN bi.is_out = 1 THEN 1 ELSE 0 END)
            ELSE SUM(COALESCE(bi.runs_scored, 0))
        END AS batting_average,
        CASE
            WHEN SUM(COALESCE(bi.balls_faced, 0)) > 0
            THEN (SUM(COALESCE(bi.runs_scored, 0)) * 100.0) / SUM(COALESCE(bi.balls_faced, 0))
            ELSE 0
        END AS strike_rate
    FROM batting_innings bi
    JOIN matches m ON bi.match_id = m.match_id
    GROUP BY bi.player_id, m.format_type
),
bowl_stats AS (
    SELECT
        bw.player_id,
        m.format_type,
        SUM(COALESCE(bw.wickets_taken, 0)) AS wickets_taken,
        CASE
            WHEN SUM(COALESCE(bw.wickets_taken, 0)) > 0
            THEN SUM(COALESCE(bw.runs_conceded, 0)) / SUM(COALESCE(bw.wickets_taken, 0))
            ELSE 50
        END AS bowling_average,
        COALESCE(AVG(bw.economy_rate), 6) AS economy_rate
    FROM bowling_innings bw
    JOIN matches m ON bw.match_id = m.match_id
    GROUP BY bw.player_id, m.format_type
),
field_stats AS (
    SELECT
        fs.player_id,
        m.format_type,
        SUM(COALESCE(fs.catches, 0)) AS catches,
        SUM(COALESCE(fs.stumpings, 0)) AS stumpings,
        SUM(COALESCE(fs.run_outs, 0)) AS run_outs
    FROM fielding_stats fs
    JOIN matches m ON fs.match_id = m.match_id
    GROUP BY fs.player_id, m.format_type
),
scored AS (
    SELECT
        p.full_name AS player_name,
        b.format_type,
        ROUND((b.runs_scored * 0.01) + (b.batting_average * 0.5) + (b.strike_rate * 0.3), 2) AS batting_points,
        ROUND(
            CASE
                WHEN bw.wickets_taken IS NOT NULL AND bw.wickets_taken > 0
                THEN (bw.wickets_taken * 2) + ((50 - bw.bowling_average) * 0.5) + ((6 - bw.economy_rate) * 2)
                ELSE 0
            END, 2
        ) AS bowling_points,
        ROUND(COALESCE((f.catches * 2) + (f.stumpings * 3) + (f.run_outs * 3), 0), 2) AS fielding_points,
        ROUND(
            ((b.runs_scored * 0.01) + (b.batting_average * 0.5) + (b.strike_rate * 0.3))
            + CASE
                WHEN bw.wickets_taken IS NOT NULL AND bw.wickets_taken > 0
                THEN (bw.wickets_taken * 2) + ((50 - bw.bowling_average) * 0.5) + ((6 - bw.economy_rate) * 2)
                ELSE 0
              END
            + COALESCE((f.catches * 2) + (f.stumpings * 3) + (f.run_outs * 3), 0),
            2
        ) AS total_weighted_score
    FROM bat_stats b
    JOIN players p ON b.player_id = p.player_id
    LEFT JOIN bowl_stats bw ON b.player_id = bw.player_id AND b.format_type = bw.format_type
    LEFT JOIN field_stats f ON b.player_id = f.player_id AND b.format_type = f.format_type
)
SELECT
    DENSE_RANK() OVER (PARTITION BY format_type ORDER BY total_weighted_score DESC) AS format_rank,
    player_name,
    format_type,
    batting_points,
    bowling_points,
    fielding_points,
    total_weighted_score
FROM scored
ORDER BY format_type ASC, format_rank ASC, player_name ASC;
""".strip(),
    "22. Build a head-to-head match prediction analysis between teams.": """
WITH recent_matches AS (
    SELECT
        m.match_id,
        m.venue_id,
        v.venue_name,
        m.match_date,
        m.team1_name,
        m.team2_name,
        m.toss_winner,
        m.toss_decision,
        m.winner_team,
        m.win_margin,
        LEAST(TRIM(m.team1_name), TRIM(m.team2_name)) AS team_a,
        GREATEST(TRIM(m.team1_name), TRIM(m.team2_name)) AS team_b
    FROM matches m
    LEFT JOIN venues v ON m.venue_id = v.venue_id
    WHERE m.match_date IS NOT NULL
      AND m.match_date >= DATE_SUB(CURDATE(), INTERVAL 3 YEAR)
      AND m.team1_name IS NOT NULL
      AND m.team2_name IS NOT NULL
      AND TRIM(m.team1_name) <> ''
      AND TRIM(m.team2_name) <> ''
),
qualifying_pairs AS (
    SELECT
        team_a,
        team_b,
        COUNT(DISTINCT match_id) AS total_matches_played
    FROM recent_matches
    GROUP BY team_a, team_b
    HAVING total_matches_played >= 5
),
pair_teams AS (
    SELECT team_a AS team_name, team_a, team_b, total_matches_played FROM qualifying_pairs
    UNION ALL
    SELECT team_b AS team_name, team_a, team_b, total_matches_played FROM qualifying_pairs
),
venue_split AS (
    SELECT
        pt.team_a,
        pt.team_b,
        pt.team_name,
        COALESCE(rm.venue_name, 'Unknown Venue') AS venue_name,
        SUM(
            CASE
                WHEN LOWER(TRIM(rm.winner_team)) = LOWER(TRIM(pt.team_name))
                 AND LOWER(TRIM(rm.toss_winner)) = LOWER(TRIM(pt.team_name))
                 AND LOWER(TRIM(rm.toss_decision)) LIKE '%bat%'
                THEN 1 ELSE 0
            END
        ) AS bat_first_wins,
        SUM(
            CASE
                WHEN LOWER(TRIM(rm.winner_team)) = LOWER(TRIM(pt.team_name))
                 AND LOWER(TRIM(rm.toss_winner)) = LOWER(TRIM(pt.team_name))
                 AND (LOWER(TRIM(rm.toss_decision)) LIKE '%bowl%' OR LOWER(TRIM(rm.toss_decision)) LIKE '%field%')
                THEN 1 ELSE 0
            END
        ) AS bowl_first_wins
    FROM pair_teams pt
    JOIN recent_matches rm
      ON rm.team_a = pt.team_a AND rm.team_b = pt.team_b
    GROUP BY pt.team_a, pt.team_b, pt.team_name, COALESCE(rm.venue_name, 'Unknown Venue')
)
SELECT
    pt.team_a,
    pt.team_b,
    pt.team_name,
    pt.total_matches_played,
    COUNT(DISTINCT CASE WHEN LOWER(TRIM(rm.winner_team)) = LOWER(TRIM(pt.team_name)) THEN rm.match_id END) AS team_wins,
    ROUND(
        (
            COUNT(DISTINCT CASE WHEN LOWER(TRIM(rm.winner_team)) = LOWER(TRIM(pt.team_name)) THEN rm.match_id END) * 100.0
        ) / NULLIF(pt.total_matches_played, 0),
        2
    ) AS overall_win_pct,
    ROUND(
        AVG(
            CASE
                WHEN LOWER(TRIM(rm.winner_team)) = LOWER(TRIM(pt.team_name))
                 AND rm.win_margin IS NOT NULL
                 AND rm.win_margin > 0
                THEN rm.win_margin
            END
        ),
        2
    ) AS avg_victory_margin,
    GROUP_CONCAT(
        CONCAT(vs.venue_name, ' (Bat1st W:', vs.bat_first_wins, ', Bowl1st W:', vs.bowl_first_wins, ')')
        ORDER BY vs.venue_name ASC
        SEPARATOR ' | '
    ) AS venue_bat_vs_bowl_wins
FROM pair_teams pt
JOIN recent_matches rm
  ON rm.team_a = pt.team_a AND rm.team_b = pt.team_b
LEFT JOIN venue_split vs
  ON vs.team_a = pt.team_a AND vs.team_b = pt.team_b AND vs.team_name = pt.team_name
GROUP BY pt.team_a, pt.team_b, pt.team_name, pt.total_matches_played
ORDER BY pt.team_a ASC, pt.team_b ASC, overall_win_pct DESC, pt.team_name ASC;
""".strip(),
    "23. Analyze recent player form and momentum for each player's last 10 batting performances.": """
WITH ranked_innings AS (
    SELECT
        bi.player_id,
        bi.match_id,
        m.match_date,
        COALESCE(bi.runs_scored, 0) AS runs_scored,
        COALESCE(bi.balls_faced, 0) AS balls_faced,
        CASE
            WHEN COALESCE(bi.balls_faced, 0) > 0
            THEN (COALESCE(bi.runs_scored, 0) * 100.0) / bi.balls_faced
            ELSE 0
        END AS innings_sr,
        ROW_NUMBER() OVER (
            PARTITION BY bi.player_id
            ORDER BY m.match_date DESC, bi.match_id DESC
        ) AS rn
    FROM batting_innings bi
    JOIN matches m ON bi.match_id = m.match_id
    WHERE m.match_date IS NOT NULL
),
last_10 AS (
    SELECT
        player_id,
        COUNT(*) AS innings_in_sample,
        ROUND(AVG(CASE WHEN rn <= 5 THEN runs_scored END), 2) AS avg_runs_last_5,
        ROUND(AVG(runs_scored), 2) AS avg_runs_last_10,
        ROUND(
            (SUM(runs_scored) * 100.0) / NULLIF(SUM(balls_faced), 0),
            2
        ) AS strike_rate_last_10,
        ROUND(
            COALESCE(AVG(CASE WHEN rn <= 5 THEN innings_sr END), 0)
            - COALESCE(AVG(CASE WHEN rn > 5 THEN innings_sr END), 0),
            2
        ) AS sr_trend_last5_vs_prev5,
        SUM(CASE WHEN runs_scored > 50 THEN 1 ELSE 0 END) AS fifties_plus_count,
        ROUND(COALESCE(STDDEV(runs_scored), 0), 2) AS std_dev_runs,
        ROUND(100.0 / (1.0 + COALESCE(STDDEV(runs_scored), 0)), 2) AS consistency_score
    FROM ranked_innings
    WHERE rn <= 10
    GROUP BY player_id
)
SELECT
    p.full_name AS player_name,
    l.innings_in_sample,
    l.avg_runs_last_5,
    l.avg_runs_last_10,
    l.strike_rate_last_10,
    l.sr_trend_last5_vs_prev5,
    l.fifties_plus_count,
    l.std_dev_runs,
    l.consistency_score,
    CASE
        WHEN l.avg_runs_last_5 >= 45 AND (l.avg_runs_last_5 >= l.avg_runs_last_10 OR l.fifties_plus_count >= 2)
            THEN 'Excellent Form'
        WHEN l.avg_runs_last_5 >= 28 AND l.consistency_score >= 4
            THEN 'Good Form'
        WHEN l.avg_runs_last_5 >= 15
            THEN 'Average Form'
        ELSE 'Poor Form'
    END AS form_category
FROM last_10 l
JOIN players p ON l.player_id = p.player_id
ORDER BY l.avg_runs_last_5 DESC, l.consistency_score DESC, p.full_name ASC;
""".strip(),
    "24. Study successful batting partnerships to identify the best player combinations.": """
WITH pair_rows AS (
    SELECT
        pt.match_id,
        pt.innings_no,
        COALESCE(pt.partnership_runs, 0) AS partnership_runs,
        LEAST(pt.batter1_id, pt.batter2_id) AS player_a_id,
        GREATEST(pt.batter1_id, pt.batter2_id) AS player_b_id
    FROM partnerships pt
    LEFT JOIN batting_innings b1
      ON pt.match_id = b1.match_id
     AND pt.innings_no = b1.innings_no
     AND pt.batter1_id = b1.player_id
    LEFT JOIN batting_innings b2
      ON pt.match_id = b2.match_id
     AND pt.innings_no = b2.innings_no
     AND pt.batter2_id = b2.player_id
    WHERE pt.batter1_id IS NOT NULL
      AND pt.batter2_id IS NOT NULL
      AND pt.batter1_id <> pt.batter2_id
      AND (
          b1.batting_position IS NULL
          OR b2.batting_position IS NULL
          OR ABS(b1.batting_position - b2.batting_position) = 1
      )
),
pair_agg AS (
    SELECT
        player_a_id,
        player_b_id,
        COUNT(*) AS total_partnerships,
        ROUND(AVG(partnership_runs), 2) AS avg_partnership_runs,
        SUM(CASE WHEN partnership_runs > 50 THEN 1 ELSE 0 END) AS partnerships_over_50,
        MAX(partnership_runs) AS highest_partnership_score,
        ROUND(
            (SUM(CASE WHEN partnership_runs >= 50 THEN 1 ELSE 0 END) * 100.0) / NULLIF(COUNT(*), 0),
            2
        ) AS success_rate_pct
    FROM pair_rows
    GROUP BY player_a_id, player_b_id
    HAVING total_partnerships >= 5
)
SELECT
    DENSE_RANK() OVER (ORDER BY pa.avg_partnership_runs DESC, pa.success_rate_pct DESC, pa.highest_partnership_score DESC) AS partnership_rank,
    CONCAT(p1.full_name, ' & ', p2.full_name) AS batting_pair,
    pa.total_partnerships,
    pa.avg_partnership_runs,
    pa.partnerships_over_50,
    pa.highest_partnership_score,
    pa.success_rate_pct
FROM pair_agg pa
JOIN players p1 ON pa.player_a_id = p1.player_id
JOIN players p2 ON pa.player_b_id = p2.player_id
ORDER BY partnership_rank ASC, batting_pair ASC;
""".strip(),
    "25. Perform a time-series analysis of player performance evolution.": """
WITH player_quarter_raw AS (
    SELECT
        bi.player_id,
        YEAR(m.match_date) AS yr,
        QUARTER(m.match_date) AS qtr,
        CONCAT(YEAR(m.match_date), '-Q', QUARTER(m.match_date)) AS year_quarter,
        (YEAR(m.match_date) * 4 + QUARTER(m.match_date)) AS qtr_order,
        COUNT(DISTINCT bi.match_id) AS matches_in_quarter,
        SUM(COALESCE(bi.runs_scored, 0)) AS total_runs,
        SUM(COALESCE(bi.balls_faced, 0)) AS total_balls
    FROM batting_innings bi
    JOIN matches m ON bi.match_id = m.match_id
    WHERE m.match_date IS NOT NULL
    GROUP BY
        bi.player_id,
        YEAR(m.match_date),
        QUARTER(m.match_date),
        CONCAT(YEAR(m.match_date), '-Q', QUARTER(m.match_date)),
        (YEAR(m.match_date) * 4 + QUARTER(m.match_date))
    HAVING matches_in_quarter >= 3
),
qualified_players AS (
    SELECT player_id
    FROM player_quarter_raw
    GROUP BY player_id
    HAVING COUNT(*) >= 6
),
quarter_metrics AS (
    SELECT
        pqr.player_id,
        pqr.year_quarter,
        pqr.qtr_order,
        pqr.matches_in_quarter,
        ROUND(pqr.total_runs / NULLIF(pqr.matches_in_quarter, 0), 2) AS avg_runs_per_match,
        ROUND((pqr.total_runs * 100.0) / NULLIF(pqr.total_balls, 0), 2) AS strike_rate,
        LAG(ROUND(pqr.total_runs / NULLIF(pqr.matches_in_quarter, 0), 2)) OVER (
            PARTITION BY pqr.player_id ORDER BY pqr.qtr_order
        ) AS prev_qtr_avg_runs,
        LAG(ROUND((pqr.total_runs * 100.0) / NULLIF(pqr.total_balls, 0), 2)) OVER (
            PARTITION BY pqr.player_id ORDER BY pqr.qtr_order
        ) AS prev_qtr_sr,
        FIRST_VALUE(ROUND(pqr.total_runs / NULLIF(pqr.matches_in_quarter, 0), 2)) OVER (
            PARTITION BY pqr.player_id ORDER BY pqr.qtr_order
        ) AS first_qtr_avg_runs,
        LAST_VALUE(ROUND(pqr.total_runs / NULLIF(pqr.matches_in_quarter, 0), 2)) OVER (
            PARTITION BY pqr.player_id ORDER BY pqr.qtr_order
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS latest_qtr_avg_runs,
        COUNT(*) OVER (PARTITION BY pqr.player_id) AS quarters_count
    FROM player_quarter_raw pqr
    JOIN qualified_players qp ON pqr.player_id = qp.player_id
)
SELECT
    p.full_name AS player_name,
    qm.year_quarter,
    qm.matches_in_quarter,
    qm.avg_runs_per_match,
    qm.strike_rate,
    ROUND(qm.avg_runs_per_match - qm.prev_qtr_avg_runs, 2) AS runs_change_vs_prev_qtr,
    ROUND(qm.strike_rate - qm.prev_qtr_sr, 2) AS sr_change_vs_prev_qtr,
    CASE
        WHEN qm.prev_qtr_avg_runs IS NULL THEN 'Baseline'
        WHEN (qm.avg_runs_per_match - qm.prev_qtr_avg_runs) > 3 THEN 'Improving'
        WHEN (qm.avg_runs_per_match - qm.prev_qtr_avg_runs) < -3 THEN 'Declining'
        ELSE 'Stable'
    END AS quarter_momentum,
    ROUND(qm.latest_qtr_avg_runs - qm.first_qtr_avg_runs, 2) AS overall_runs_evolution,
    CASE
        WHEN (qm.latest_qtr_avg_runs - qm.first_qtr_avg_runs) > 5 THEN 'Career Ascending'
        WHEN (qm.latest_qtr_avg_runs - qm.first_qtr_avg_runs) < -5 THEN 'Career Declining'
        ELSE 'Career Stable'
    END AS career_phase
FROM quarter_metrics qm
JOIN players p ON qm.player_id = p.player_id
ORDER BY p.full_name ASC, qm.qtr_order ASC;
""".strip(),
}


def _get_db_config():
    db_cfg = {}
    try:
        if "mysql" in st.secrets:
            db_cfg.update(st.secrets["mysql"])
    except Exception:
        pass

    return {
        "host": st.session_state.get("db_host", db_cfg.get("host", "127.0.0.1")),
        "port": int(st.session_state.get("db_port", db_cfg.get("port", 3306))),
        "user": st.session_state.get("db_user", db_cfg.get("user", "root")),
        "password": st.session_state.get("db_password", db_cfg.get("password", "")),
        "database": st.session_state.get("db_name", db_cfg.get("database", "cricbuzz_db")),
    }

@st.cache_data(show_spinner=False)
def run_sql_query(sql: str, host: str, port: int, user: str, password: str, database: str) -> pd.DataFrame:
    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
        return pd.DataFrame(rows)
    finally:
        conn.close()


def render():
    st.header("📊 Cric SQL Analytics")
    st.subheader("Database Query Questions")

    with st.sidebar.expander("🔌 MySQL Connection (`cricbuzz_db`)", expanded=False):
        st.text_input("Host", value="127.0.0.1", key="db_host")
        st.number_input("Port", min_value=1, max_value=65535, value=3306, step=1, key="db_port")
        st.text_input("User", value="root", key="db_user")
        st.text_input("Password", value="", type="password", key="db_password")
        st.text_input("Database", value="cricbuzz_db", key="db_name")

    question_keys = list(QUERIES.keys())
    selected_question = st.selectbox(
        "Select a question to analyze:",
        question_keys,
        key="selected_sql_question",
    )

    st.subheader(selected_question)

    with st.expander("View SQL query", expanded=False):
        st.code(QUERIES[selected_question], language="sql")

    execute_clicked = st.button("Execute Query", type="primary", key="execute_sql_query_btn")

    st.subheader("Query Results")

    result_key = f"sql_result_{selected_question}"
    if execute_clicked:
        cfg = _get_db_config()
        try:
            with st.spinner("Running query on cricbuzz_db..."):
                df = run_sql_query(
                    QUERIES[selected_question],
                    cfg["host"],
                    cfg["port"],
                    cfg["user"],
                    cfg["password"],
                    cfg["database"],
                )
            st.session_state[result_key] = df
            st.success(f"Query executed successfully — found {len(df)} record(s).")
        except Exception as exc:
            st.error(f"Database error: {exc}")
            return

    df_to_show = st.session_state.get(result_key)

    if df_to_show is not None:
        if df_to_show.empty:
            st.info("No rows returned for this query with the current dataset/filters.")
        else:
            st.dataframe(df_to_show, use_container_width=True)

        q_num = selected_question.split(".", 1)[0].strip()
        st.download_button(
            label="Download CSV",
            data=df_to_show.to_csv(index=False),
            file_name=f"question_{q_num}_results.csv",
            mime="text/csv",
            key=f"download_csv_{q_num}",
        )
    else:
        st.caption("Click **Execute Query** above to fetch results from `cricbuzz_db`.")