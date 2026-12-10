-- Beyond the Home Court: analysis queries
-- Run them all with: python src/run_queries.py  (saves each result to results/sql/<name>.csv)
-- Each query starts with a "-- name:" line. Neutral-site games are left out of
-- home/away comparisons unless the query says otherwise.

-- name: home_win_by_season
-- Q1: Do teams win more at home? Home win % and average home margin per regular season.
SELECT season,
       COUNT(*)                                            AS home_games,
       SUM(home_score > away_score)                        AS home_wins,
       ROUND(AVG(home_score > away_score), 3)              AS home_win_pct,
       ROUND(AVG(home_score - away_score), 2)              AS avg_home_margin
FROM games
WHERE season_type = 'Regular Season' AND neutral_site = 0
GROUP BY season
ORDER BY season;

-- name: home_advantage_by_team
-- Q2: Does the advantage differ between teams? Home win % minus away win %, regular season.
SELECT t.abbreviation AS team,
       SUM(s.is_home = 1)                                          AS home_games,
       SUM(s.is_home = 0)                                          AS away_games,
       ROUND(AVG(CASE WHEN s.is_home = 1 THEN s.win END), 3)       AS home_win_pct,
       ROUND(AVG(CASE WHEN s.is_home = 0 THEN s.win END), 3)       AS away_win_pct,
       ROUND(AVG(CASE WHEN s.is_home = 1 THEN s.win END)
           - AVG(CASE WHEN s.is_home = 0 THEN s.win END), 3)       AS advantage
FROM team_game_stats s
JOIN games g ON g.game_id = s.game_id
JOIN teams t ON t.team_id = s.team_id
WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
GROUP BY t.abbreviation
ORDER BY advantage DESC;

-- name: regular_vs_playoffs
-- Q3: Is the home advantage different in the playoffs?
SELECT season_type,
       COUNT(*)                                  AS games,
       ROUND(AVG(home_score > away_score), 3)    AS home_win_pct,
       ROUND(AVG(home_score - away_score), 2)    AS avg_home_margin
FROM games
WHERE neutral_site = 0
GROUP BY season_type;

-- name: regular_vs_playoffs_by_season
SELECT season, season_type,
       COUNT(*)                                  AS games,
       ROUND(AVG(home_score > away_score), 3)    AS home_win_pct
FROM games
WHERE neutral_site = 0
GROUP BY season, season_type
ORDER BY season, season_type;

-- name: box_score_home_vs_away
-- Q4: Do home teams shoot better, get more free throws, commit fewer turnovers or fouls?
-- Shooting % is computed per game, then averaged (same as Nick's pandas script).
SELECT CASE WHEN s.is_home = 1 THEN 'Home' ELSE 'Away' END                     AS side,
       COUNT(*)                                                                AS team_games,
       ROUND(AVG(100.0 * s.field_goals_made / s.field_goals_attempted), 2)     AS fg_pct,
       ROUND(AVG(100.0 * s.three_pointers_made / s.three_pointers_attempted), 2) AS fg3_pct,
       ROUND(AVG(s.free_throws_attempted), 2)                                  AS fta,
       ROUND(AVG(s.rebounds), 2)                                               AS rebounds,
       ROUND(AVG(s.offensive_rebounds), 2)                                     AS off_rebounds,
       ROUND(AVG(s.turnovers), 2)                                              AS turnovers,
       ROUND(AVG(s.personal_fouls), 2)                                         AS fouls
FROM team_game_stats s
JOIN games g ON g.game_id = s.game_id
WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
GROUP BY s.is_home
ORDER BY s.is_home DESC;

-- name: win_pct_by_rest
-- Q5: Win % by rest days (regular season, non-neutral). Rest of 4+ days grouped together.
SELECT CASE WHEN f.rest_days >= 4 THEN '4+' ELSE CAST(CAST(f.rest_days AS INTEGER) AS TEXT) END AS rest_days,
       s.is_home,
       COUNT(*)                  AS team_games,
       ROUND(AVG(s.win), 3)      AS win_pct
FROM pregame_features f
JOIN team_game_stats s ON s.game_id = f.game_id AND s.team_id = f.team_id
JOIN games g           ON g.game_id = f.game_id
WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0 AND f.rest_days IS NOT NULL
GROUP BY 1, s.is_home
ORDER BY 1, s.is_home;

-- name: rest_advantage
-- Q5b: Win % for the team with more rest than its opponent vs less rest.
SELECT CASE WHEN rest_days > opp_rest_days THEN 'more rest'
            WHEN rest_days < opp_rest_days THEN 'less rest'
            ELSE 'same rest' END   AS rest_vs_opponent,
       COUNT(*)                     AS team_games,
       ROUND(AVG(win), 3)           AS win_pct
FROM model_data
WHERE season_type = 'Regular Season' AND neutral_site = 0
  AND rest_days IS NOT NULL AND opp_rest_days IS NOT NULL
GROUP BY 1
ORDER BY win_pct DESC;

-- name: win_pct_by_travel
-- Q5c: Win % of away teams by how far they travelled to the game.
SELECT CASE WHEN f.travel_distance < 500  THEN '1: under 500 mi'
            WHEN f.travel_distance < 1000 THEN '2: 500-1000 mi'
            WHEN f.travel_distance < 1500 THEN '3: 1000-1500 mi'
            ELSE                               '4: 1500+ mi' END  AS travel,
       COUNT(*)              AS away_games,
       ROUND(AVG(s.win), 3)  AS away_win_pct
FROM pregame_features f
JOIN team_game_stats s ON s.game_id = f.game_id AND s.team_id = f.team_id
JOIN games g           ON g.game_id = f.game_id
WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
  AND s.is_home = 0 AND f.travel_distance IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- name: back_to_back_home_away
-- Q5d: How much does a back-to-back hurt, at home and on the road?
SELECT s.is_home, f.back_to_back,
       COUNT(*)              AS team_games,
       ROUND(AVG(s.win), 3)  AS win_pct
FROM pregame_features f
JOIN team_game_stats s ON s.game_id = f.game_id AND s.team_id = f.team_id
JOIN games g           ON g.game_id = f.game_id
WHERE g.season_type = 'Regular Season' AND g.neutral_site = 0
GROUP BY s.is_home, f.back_to_back
ORDER BY s.is_home DESC, f.back_to_back;

-- name: neutral_site_games
-- Reference: the neutral-site games left out above, and how "home" teams did in them.
SELECT neutral_reason, season_type,
       COUNT(*)                                AS games,
       ROUND(AVG(home_score > away_score), 3)  AS listed_home_win_pct
FROM games
WHERE neutral_site = 1
GROUP BY neutral_reason, season_type;

-- name: data_check_counts
-- Data check: games and stat rows per season. Each game should have 2 stat rows.
SELECT g.season, g.season_type,
       COUNT(DISTINCT g.game_id)  AS games,
       COUNT(s.team_id)           AS stat_rows
FROM games g
LEFT JOIN team_game_stats s ON s.game_id = g.game_id
GROUP BY g.season, g.season_type
ORDER BY g.season, g.season_type;
