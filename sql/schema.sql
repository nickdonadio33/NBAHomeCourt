
-- Beyond the Home Court: NBA Database Schema
-- Created by Cleopatra Curis
-- SQLite Database
--
-- Changes (Dec 2026):
--   * team_arenas table: teams can change arenas over time (GSW, LAC, TOR)
--   * games.neutral_reason: why a game is neutral-site (bubble, international, nba_cup, no_home_team)
--   * team_game_stats: points, offensive/defensive rebounds, steals, blocks, personal fouls
--   * pregame_features: games_played (how many games the averages are based on)
--   * model_data view: one row per team-game with the team's AND the opponent's pregame features

PRAGMA foreign_keys = ON;

-- 1. Arenas table
CREATE TABLE IF NOT EXISTS arenas (
    arena_id INTEGER PRIMARY KEY,
    arena_name TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT,
    latitude REAL,
    longitude REAL,

    UNIQUE (arena_name, city),
    CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)
);

-- 2. Teams table
-- arena_id is the team's CURRENT arena (2024-25). Use team_arenas for history.
CREATE TABLE IF NOT EXISTS teams (
    team_id INTEGER PRIMARY KEY,
    team_name TEXT NOT NULL,
    abbreviation TEXT NOT NULL UNIQUE,
    arena_id INTEGER,
    FOREIGN KEY (arena_id) REFERENCES arenas(arena_id)
);

-- 3. Team arena history: which arena a team played home games in, by season.
-- Seasons are stored as text like '2018-19', which sorts correctly as text.
CREATE TABLE IF NOT EXISTS team_arenas (
    team_id INTEGER NOT NULL,
    arena_id INTEGER NOT NULL,
    first_season TEXT NOT NULL,
    last_season TEXT NOT NULL,

    PRIMARY KEY (team_id, first_season),
    CHECK (first_season <= last_season),

    FOREIGN KEY (team_id) REFERENCES teams(team_id),
    FOREIGN KEY (arena_id) REFERENCES arenas(arena_id)
);

-- 4. Games table
CREATE TABLE IF NOT EXISTS games (
    game_id TEXT PRIMARY KEY,
    game_date TEXT NOT NULL,
    season TEXT NOT NULL,
    season_type TEXT NOT NULL,
    home_team_id INTEGER NOT NULL,
    away_team_id INTEGER NOT NULL,
    home_score INTEGER,
    away_score INTEGER,
    attendance INTEGER,
    neutral_site INTEGER DEFAULT 0,
    neutral_reason TEXT,

    CHECK (home_team_id != away_team_id),
    CHECK (season_type IN ('Regular Season', 'Playoffs')),
    CHECK (neutral_site IN (0, 1)),
    -- a neutral game must say why, and a normal game must not have a reason
    CHECK ((neutral_site = 1) = (neutral_reason IS NOT NULL)),
    CHECK (home_score IS NULL OR home_score >= 0),
    CHECK (away_score IS NULL OR away_score >= 0),
    CHECK (attendance IS NULL OR attendance >= 0),

    FOREIGN KEY (home_team_id) REFERENCES teams(team_id),
    FOREIGN KEY (away_team_id) REFERENCES teams(team_id)
);

-- 5. Team game statistics table (one row per team per game)
CREATE TABLE IF NOT EXISTS team_game_stats (
    game_id TEXT NOT NULL,
    team_id INTEGER NOT NULL,
    is_home INTEGER NOT NULL,
    win INTEGER,
    points INTEGER,
    field_goals_made INTEGER,
    field_goals_attempted INTEGER,
    three_pointers_made INTEGER,
    three_pointers_attempted INTEGER,
    free_throws_made INTEGER,
    free_throws_attempted INTEGER,
    offensive_rebounds INTEGER,
    defensive_rebounds INTEGER,
    rebounds INTEGER,
    assists INTEGER,
    steals INTEGER,
    blocks INTEGER,
    turnovers INTEGER,
    personal_fouls INTEGER,

    PRIMARY KEY (game_id, team_id),

    CHECK (is_home IN (0, 1)),
    CHECK (win IS NULL OR win IN (0, 1)),
    CHECK (points IS NULL OR points >= 0),

    -- Shooting statistics must be nonnegative
    CHECK (field_goals_made IS NULL OR field_goals_made >= 0),
    CHECK (field_goals_attempted IS NULL OR field_goals_attempted >= 0),
    CHECK (three_pointers_made IS NULL OR three_pointers_made >= 0),
    CHECK (three_pointers_attempted IS NULL OR three_pointers_attempted >= 0),
    CHECK (free_throws_made IS NULL OR free_throws_made >= 0),
    CHECK (free_throws_attempted IS NULL OR free_throws_attempted >= 0),

    -- Made shots cannot exceed attempts
    CHECK (field_goals_made IS NULL OR field_goals_attempted IS NULL OR field_goals_made <= field_goals_attempted),
    CHECK (three_pointers_made IS NULL OR three_pointers_attempted IS NULL OR three_pointers_made <= three_pointers_attempted),
    CHECK (free_throws_made IS NULL OR free_throws_attempted IS NULL OR free_throws_made <= free_throws_attempted),
    -- Three-pointers are a subset of field goals
    CHECK (three_pointers_made IS NULL OR field_goals_made IS NULL OR three_pointers_made <= field_goals_made),

    -- Other statistics must be nonnegative
    CHECK (offensive_rebounds IS NULL OR offensive_rebounds >= 0),
    CHECK (defensive_rebounds IS NULL OR defensive_rebounds >= 0),
    CHECK (rebounds IS NULL OR rebounds >= 0),
    CHECK (assists IS NULL OR assists >= 0),
    CHECK (steals IS NULL OR steals >= 0),
    CHECK (blocks IS NULL OR blocks >= 0),
    CHECK (turnovers IS NULL OR turnovers >= 0),
    CHECK (personal_fouls IS NULL OR personal_fouls >= 0),

    FOREIGN KEY (game_id) REFERENCES games(game_id),
    FOREIGN KEY (team_id) REFERENCES teams(team_id)
);

-- 6. Pre-game features table
-- Every value here uses ONLY games played before this one (no peeking at the result).
CREATE TABLE IF NOT EXISTS pregame_features (
    game_id TEXT NOT NULL,
    team_id INTEGER NOT NULL,
    games_played INTEGER,          -- games already played this season
    rest_days REAL,                -- days off since the last game (0 = back-to-back)
    back_to_back INTEGER DEFAULT 0,
    travel_distance REAL,          -- miles from the previous game's location
    rolling_win_pct REAL,          -- win % in this season's earlier games
    avg_points_scored REAL,        -- season-to-date, earlier games only
    avg_points_allowed REAL,

    PRIMARY KEY (game_id, team_id),

    CHECK (games_played IS NULL OR games_played >= 0),
    CHECK (rest_days IS NULL OR rest_days >= 0),
    CHECK (back_to_back IN (0, 1)),
    CHECK (travel_distance IS NULL OR travel_distance >= 0),
    CHECK (rolling_win_pct IS NULL OR rolling_win_pct BETWEEN 0 AND 1),

    FOREIGN KEY (game_id) REFERENCES games(game_id),
    FOREIGN KEY (team_id) REFERENCES teams(team_id)
);

-- Indexes to improve query performance
CREATE INDEX IF NOT EXISTS idx_games_date
ON games(game_date);

CREATE INDEX IF NOT EXISTS idx_games_season
ON games(season);

CREATE INDEX IF NOT EXISTS idx_team_stats_team
ON team_game_stats(team_id);

CREATE INDEX IF NOT EXISTS idx_features_team
ON pregame_features(team_id);

-- Validate that team_game_stats only includes teams that actually participated in the game when inserting.
CREATE TRIGGER IF NOT EXISTS validate_team_game_stats
BEFORE INSERT ON team_game_stats
FOR EACH ROW
WHEN NOT EXISTS (
    SELECT 1
    FROM games
    WHERE games.game_id = NEW.game_id
      AND (
          (games.home_team_id = NEW.team_id AND NEW.is_home = 1)
          OR
          (games.away_team_id = NEW.team_id AND NEW.is_home = 0)
      )
)
BEGIN
    SELECT RAISE(ABORT, 'Team must participate in the game and have the correct home/away designation');
END;

-- Validate team_game_stats when a record is updated.
CREATE TRIGGER IF NOT EXISTS validate_team_game_stats_update
BEFORE UPDATE ON team_game_stats
FOR EACH ROW
WHEN NOT EXISTS (
    SELECT 1
    FROM games
    WHERE games.game_id = NEW.game_id
      AND (
          (games.home_team_id = NEW.team_id AND NEW.is_home = 1)
          OR
          (games.away_team_id = NEW.team_id AND NEW.is_home = 0)
      )
)
BEGIN
    SELECT RAISE(ABORT, 'Team must participate in the game and have the correct home/away designation');
END;

-- Modeling view: one row per team per game, with the team's own pregame features next to its opponent's. Used for the logistic regression and ML models.
CREATE VIEW IF NOT EXISTS model_data AS
SELECT
    g.game_id,
    g.game_date,
    g.season,
    g.season_type,
    g.neutral_site,
    s.team_id,
    CASE WHEN s.is_home = 1 THEN g.away_team_id ELSE g.home_team_id END AS opponent_id,
    s.is_home,
    s.win,
    f.games_played,
    f.rest_days,
    f.back_to_back,
    f.travel_distance,
    f.rolling_win_pct,
    f.avg_points_scored,
    f.avg_points_allowed,
    o.games_played       AS opp_games_played,
    o.rest_days          AS opp_rest_days,
    o.back_to_back       AS opp_back_to_back,
    o.travel_distance    AS opp_travel_distance,
    o.rolling_win_pct    AS opp_rolling_win_pct,
    o.avg_points_scored  AS opp_avg_points_scored,
    o.avg_points_allowed AS opp_avg_points_allowed
FROM team_game_stats s
JOIN games g ON g.game_id = s.game_id
LEFT JOIN pregame_features f
       ON f.game_id = s.game_id AND f.team_id = s.team_id
LEFT JOIN pregame_features o
       ON o.game_id = s.game_id
      AND o.team_id = CASE WHEN s.is_home = 1 THEN g.away_team_id ELSE g.home_team_id END;
