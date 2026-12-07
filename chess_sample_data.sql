PRAGMA foreign_keys = ON;
BEGIN;

INSERT OR ROLLBACK INTO players (player_id, username) VALUES
    (1, 'DemoKnight'),
    (2, 'DemoRook'),
    (3, 'DemoBishop'),
    (4, 'DemoPawn');

INSERT OR ROLLBACK INTO openings (opening_id, eco_code, opening_name) VALUES
    (1, 'B20', 'Sicilian Defense'),
    (2, 'C51', 'Italian Game: Evans Gambit'),
    (3, 'B20', 'Sicilian Defense: Bowdler Attack');

INSERT OR ROLLBACK INTO games (
    game_id, played_at_utc, speed, initial_time_seconds, increment_seconds,
    white_player_id, black_player_id, white_rating, black_rating, opening_id,
    result, initial_eval_cp_white
) VALUES
    ('demo_blitz_01', '2026-11-01T18:00:00Z', 'blitz', 120, 2, 1, 2, 1620, 1490, 1, '1-0', 20),
    ('demo_blitz_02', '2026-11-02T18:00:00Z', 'blitz', 180, 0, 3, 1, 1540, 1628, 2, '0-1', NULL),
    ('demo_rapid_01', '2026-11-03T18:00:00Z', 'rapid', 600, 0, 2, 4, 1580, 1580, 3, '1/2-1/2', 20),
    ('demo_rapid_02', '2026-11-04T18:00:00Z', 'rapid', 600, 0, 4, 3, 1584, 1620, NULL, '0-1', 20);

INSERT OR ROLLBACK INTO moves (
    game_id, ply, san, clock_after_seconds, eval_after_cp_white, mate_after_white
) VALUES
    ('demo_blitz_01',  1, 'e4',   120,   35, NULL),
    ('demo_blitz_01',  2, 'c5',   120,   25, NULL),
    ('demo_blitz_01',  3, 'Nf3',   28,   18, NULL),
    ('demo_blitz_01',  4, 'd6',    76,   34, NULL),
    ('demo_blitz_01',  5, 'd4',     8,    8, NULL),
    ('demo_blitz_01',  6, 'cxd4',  31,   20, NULL),
    ('demo_blitz_01',  7, 'Nxd4',   5, -200, NULL),
    ('demo_blitz_01',  8, 'Nf6',   22,   35, NULL),
    ('demo_blitz_01',  9, 'Nc3',    4,   28, NULL),
    ('demo_blitz_01', 10, 'Nc6',    7,   24, NULL),
    ('demo_blitz_02',  1, 'e4',   180,   22, NULL),
    ('demo_blitz_02',  2, 'e5',   180,   18, NULL),
    ('demo_blitz_02',  3, 'Nf3',  110, NULL, NULL),
    ('demo_blitz_02',  4, 'Nc6', NULL,   24, NULL),
    ('demo_blitz_02',  5, 'Bc4',   55,   29, NULL),
    ('demo_blitz_02',  6, 'Bc5',   48,   25, NULL),
    ('demo_blitz_02',  7, 'b4',    24, -175, NULL),
    ('demo_blitz_02',  8, 'Bxb4',  32, -162, NULL),
    ('demo_blitz_02',  9, 'c3',    19, -147, NULL),
    ('demo_blitz_02', 10, 'Ba5',   12, -128, NULL),
    ('demo_rapid_01',  1, 'e4',   600,   27, NULL),
    ('demo_rapid_01',  2, 'c5',   600,   18, NULL),
    ('demo_rapid_01',  3, 'Bc4',  594,   -8, NULL),
    ('demo_rapid_01',  4, 'Nc6',  588,  -20, NULL),
    ('demo_rapid_01',  5, 'c3',   583,  -34, NULL),
    ('demo_rapid_01',  6, 'Nf6',  576,  -26, NULL),
    ('demo_rapid_01',  7, 'd3',   574,  -33, NULL),
    ('demo_rapid_01',  8, 'd5',   553,  -43, NULL),
    ('demo_rapid_01',  9, 'exd5', 558,  -24, NULL),
    ('demo_rapid_01', 10, 'Nxd5', 546,  -32, NULL),
    ('demo_rapid_02',  1, 'f3',   600,  -95, NULL),
    ('demo_rapid_02',  2, 'e5',   600, -100, NULL),
    ('demo_rapid_02',  3, 'g4',   597, NULL,   -1),
    ('demo_rapid_02',  4, 'Qh4#', 596, NULL,    0);

COMMIT;
