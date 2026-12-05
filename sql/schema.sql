
-- Beyond the Home Court: NBA Database Schema
-- Created by Cleopatra Curis
-- SQLite Database

PRAGMA foreign_keys = ON;

-- 1. Arenas table
CREATE TABLE IF NOT EXISTS arenas (
    arena_id INTEGER PRIMARY KEY,
    arena_name TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT,
    latitude REAL,
    longitude REAL
);

-- 2. Teams table
CREATE TABLE IF NOT EXISTS teams (
    team_id INTEGER PRIMARY KEY,
    team_name TEXT NOT NULL,
    abbreviation TEXT NOT NULL UNIQUE,
    arena_id INTEGER,
    FOREIGN KEY (arena_id) REFERENCES arenas(arena_id)
);

-- 3. Games table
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

    CHECK (home_team_id != away_team_id),
    CHECK (neutral_site IN (0, 1)),
    CHECK (home_score IS NULL OR home_score >= 0),
    CHECK (away_score IS NULL OR away_score >= 0),
    CHECK (attendance IS NULL OR attendance >= 0),

    FOREIGN KEY (home_team_id) REFERENCES teams(team_id),
    FOREIGN KEY (away_team_id) REFERENCES teams(team_id)
);

-- 4. Team game statistics table
CREATE TABLE IF NOT EXISTS team_game_stats (
    game_id TEXT NOT NULL,
    team_id INTEGER NOT NULL,
    is_home INTEGER NOT NULL,
    field_goals_made INTEGER,
    field_goals_attempted INTEGER,
    three_pointers_made INTEGER,
    three_pointers_attempted INTEGER,
    free_throws_made INTEGER,
    free_throws_attempted INTEGER,
    rebounds INTEGER,
    assists INTEGER,
    turnovers INTEGER,

    PRIMARY KEY (game_id, team_id),

    CHECK (is_home IN (0, 1)),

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

    -- Other statistics must be nonnegative
    CHECK (rebounds IS NULL OR rebounds >= 0),
    CHECK (assists IS NULL OR assists >= 0),
    CHECK (turnovers IS NULL OR turnovers >= 0),

    FOREIGN KEY (game_id) REFERENCES games(game_id),
    FOREIGN KEY (team_id) REFERENCES teams(team_id)
);

-- 5. Pre-game features table
CREATE TABLE IF NOT EXISTS pregame_features (
    game_id TEXT NOT NULL,
    team_id INTEGER NOT NULL,
    rest_days REAL,
    back_to_back INTEGER DEFAULT 0,
    travel_distance REAL,
    rolling_win_pct REAL,
    avg_points_scored REAL,
    avg_points_allowed REAL,

    PRIMARY KEY (game_id, team_id),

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

-- Validate that team_game_stats only includes teams
-- that actually participated in the game when inserting.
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
