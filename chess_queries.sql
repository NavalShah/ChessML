
SELECT *
FROM game_details
ORDER BY played_at_utc, game_id
LIMIT 20;

SELECT game_id, ply, mover_color, san, clock_before_seconds, clock_after_seconds,
       increment_seconds, estimated_time_spent_seconds, eval_before_cp_white,
       eval_after_cp_white, mate_after_white, centipawn_loss, is_blunder
FROM move_features
ORDER BY game_id, ply
LIMIT 50;

WITH clock_bands AS (
    SELECT
        speed,
        is_blunder,
        CASE
            WHEN clock_before_seconds < 10 THEN 0
            WHEN clock_before_seconds < 30 THEN 10
            WHEN clock_before_seconds < 60 THEN 30
            ELSE 60
        END AS band_start_seconds
    FROM move_features
    WHERE ply > 2 AND clock_before_seconds IS NOT NULL
)
SELECT
    speed,
    CASE band_start_seconds
        WHEN 0 THEN '0-9'
        WHEN 10 THEN '10-29'
        WHEN 30 THEN '30-59'
        ELSE '60+'
    END AS seconds_remaining,
    COUNT(*) AS moves_with_clock,
    COUNT(is_blunder) AS labeled_moves,
    SUM(is_blunder) AS blunders,
    ROUND(100.0 * AVG(is_blunder), 1) AS blunder_pct
FROM clock_bands
GROUP BY speed, band_start_seconds
ORDER BY speed, band_start_seconds;

SELECT
    speed,
    eco_code,
    opening_name,
    COUNT(*) AS game_count,
    ROUND(AVG(white_rating_gap), 1) AS avg_white_rating_gap,
    SUM(result = '1-0') AS white_wins,
    SUM(result = '0-1') AS black_wins,
    SUM(result = '1/2-1/2') AS draws,
    ROUND(100.0 * AVG(result = '1-0'), 1) AS white_win_pct
FROM game_details
GROUP BY speed, eco_code, opening_name
ORDER BY speed, game_count DESC, eco_code, opening_name;

SELECT *
FROM blunder_model_data
ORDER BY game_id, ply;

SELECT *
FROM outcome_model_data
ORDER BY played_at_utc, game_id;
