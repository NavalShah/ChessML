PRAGMA foreign_keys = ON;
BEGIN;

CREATE TABLE IF NOT EXISTS players (
    player_id INTEGER PRIMARY KEY,
    username  TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (length(trim(username)) > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS openings (
    opening_id   INTEGER PRIMARY KEY,
    eco_code     TEXT NOT NULL CHECK (eco_code GLOB '[A-E][0-9][0-9]'),
    opening_name TEXT NOT NULL CHECK (length(trim(opening_name)) > 0),
    UNIQUE (eco_code, opening_name)
) STRICT;

CREATE TABLE IF NOT EXISTS games (
    game_id               TEXT PRIMARY KEY NOT NULL CHECK (length(trim(game_id)) > 0),
    played_at_utc         TEXT NOT NULL,
    speed                 TEXT NOT NULL CHECK (speed IN ('blitz', 'rapid')),
    initial_time_seconds  INTEGER NOT NULL CHECK (initial_time_seconds >= 0),
    increment_seconds     INTEGER NOT NULL CHECK (increment_seconds >= 0),
    white_player_id       INTEGER NOT NULL REFERENCES players (player_id),
    black_player_id       INTEGER NOT NULL REFERENCES players (player_id),
    white_rating          INTEGER CHECK (white_rating > 0),
    black_rating          INTEGER CHECK (black_rating > 0),
    opening_id            INTEGER REFERENCES openings (opening_id),
    result                TEXT NOT NULL CHECK (result IN ('1-0', '0-1', '1/2-1/2')),
    initial_eval_cp_white INTEGER,
    CHECK (white_player_id <> black_player_id),
    CHECK (initial_time_seconds > 0 OR increment_seconds > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS moves (
    game_id             TEXT NOT NULL REFERENCES games (game_id) ON DELETE CASCADE,
    ply                 INTEGER NOT NULL CHECK (ply >= 1),
    san                 TEXT NOT NULL CHECK (length(trim(san)) > 0),
    clock_after_seconds INTEGER CHECK (clock_after_seconds >= 0),
    eval_after_cp_white INTEGER,
    mate_after_white    INTEGER,
    PRIMARY KEY (game_id, ply),
    CHECK (eval_after_cp_white IS NULL OR mate_after_white IS NULL)
) STRICT, WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS idx_games_speed_date ON games (speed, played_at_utc);
CREATE INDEX IF NOT EXISTS idx_games_opening ON games (opening_id);

CREATE VIEW IF NOT EXISTS game_details AS
SELECT
    g.game_id,
    g.played_at_utc,
    g.speed,
    g.initial_time_seconds,
    g.increment_seconds,
    wp.username AS white_username,
    bp.username AS black_username,
    g.white_rating,
    g.black_rating,
    g.white_rating - g.black_rating AS white_rating_gap,
    o.eco_code,
    o.opening_name,
    g.result
FROM games AS g
JOIN players AS wp ON wp.player_id = g.white_player_id
JOIN players AS bp ON bp.player_id = g.black_player_id
LEFT JOIN openings AS o ON o.opening_id = g.opening_id;

CREATE VIEW IF NOT EXISTS move_features AS
WITH ordered_moves AS (
    SELECT
        m.*,
        prev.eval_after_cp_white AS previous_eval_cp_white,
        LAG(m.ply) OVER same_color AS previous_color_ply,
        LAG(m.clock_after_seconds) OVER same_color AS previous_color_clock
    FROM moves AS m
    LEFT JOIN moves AS prev ON prev.game_id = m.game_id AND prev.ply = m.ply - 1
    WINDOW same_color AS (PARTITION BY m.game_id, m.ply % 2 ORDER BY m.ply)
), move_inputs AS (
    SELECT
        m.game_id,
        m.ply,
        m.san,
        g.speed,
        g.increment_seconds,
        CASE WHEN m.ply % 2 = 1 THEN 'White' ELSE 'Black' END AS mover_color,
        CASE WHEN m.ply % 2 = 1 THEN g.white_rating ELSE g.black_rating END AS mover_rating,
        CASE WHEN m.ply % 2 = 1 THEN g.white_rating - g.black_rating
             ELSE g.black_rating - g.white_rating END AS mover_rating_gap,
        CASE
            WHEN m.ply <= 2 THEN g.initial_time_seconds
            WHEN m.previous_color_ply = m.ply - 2 THEN m.previous_color_clock
        END AS clock_before_seconds,
        m.clock_after_seconds,
        CASE WHEN m.ply = 1 THEN g.initial_eval_cp_white
             ELSE m.previous_eval_cp_white END AS eval_before_cp_white,
        m.eval_after_cp_white,
        m.mate_after_white
    FROM ordered_moves AS m
    JOIN games AS g ON g.game_id = m.game_id
), calculated AS (
    SELECT
        move_inputs.*,
        CASE
            WHEN ply > 2 AND clock_before_seconds + increment_seconds >= clock_after_seconds
            THEN clock_before_seconds + increment_seconds - clock_after_seconds
        END AS estimated_time_spent_seconds,
        CASE WHEN mover_color = 'White' THEN MAX(0, eval_before_cp_white - eval_after_cp_white)
             ELSE MAX(0, eval_after_cp_white - eval_before_cp_white) END AS centipawn_loss
    FROM move_inputs
)
SELECT
    calculated.*,
    CASE WHEN centipawn_loss IS NOT NULL THEN centipawn_loss >= 200 END AS is_blunder
FROM calculated;

CREATE VIEW IF NOT EXISTS blunder_model_data AS
SELECT
    m.game_id, m.ply, m.speed, m.increment_seconds, m.mover_color,
    m.mover_rating, m.mover_rating_gap, m.clock_before_seconds,
    CASE WHEN m.mover_color = 'White' THEN m.eval_before_cp_white
         ELSE -m.eval_before_cp_white END AS mover_eval_before_cp,
    g.eco_code,
    m.is_blunder AS target_blunder
FROM move_features AS m
JOIN game_details AS g ON g.game_id = m.game_id
WHERE m.ply > 20
  AND m.clock_before_seconds IS NOT NULL
  AND m.mover_rating IS NOT NULL
  AND m.mover_rating_gap IS NOT NULL
  AND m.is_blunder IS NOT NULL;

CREATE VIEW IF NOT EXISTS outcome_model_data AS
SELECT
    g.game_id, g.played_at_utc, g.speed, g.initial_time_seconds,
    g.increment_seconds, g.white_rating_gap, g.eco_code,
    w.clock_after_seconds - b.clock_after_seconds AS white_clock_gap,
    b.eval_after_cp_white AS position_eval_cp_white,
    g.result AS target_result
FROM game_details AS g
JOIN moves AS w ON w.game_id = g.game_id AND w.ply = 19
JOIN moves AS b ON b.game_id = g.game_id AND b.ply = 20
JOIN moves AS next_move ON next_move.game_id = g.game_id AND next_move.ply = 21
WHERE g.white_rating_gap IS NOT NULL
  AND w.clock_after_seconds IS NOT NULL
  AND b.clock_after_seconds IS NOT NULL
  AND b.eval_after_cp_white IS NOT NULL;

COMMIT;
