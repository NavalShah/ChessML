import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3

import chess.pgn


def speed_for(headers):
    event = headers.get("Event", "").lower()
    for speed in ("blitz", "rapid"):
        if event == f"rated {speed} game":
            return speed
    return None


def load_game(db, game):
    headers = game.headers
    speed = speed_for(headers)
    if not speed or headers.get("Variant", "Standard") != "Standard" or "FEN" in headers:
        return "wrong format or speed"
    if game.errors:
        return "PGN parse error"
    game_id = re.fullmatch(r"https://lichess\.org/([a-zA-Z0-9]{8})", headers.get("Site", ""))
    control = re.fullmatch(r"(\d+)\+(\d+)", headers.get("TimeControl", ""))
    result = headers.get("Result")
    white, black = (headers.get(color, "").strip() for color in ("White", "Black"))
    if (
        not game_id or not control or result not in {"1-0", "0-1", "1/2-1/2"}
        or headers.get("Termination") not in {"Normal", "Time forfeit"}
        or white in {"", "?"} or black in {"", "?"} or white.lower() == black.lower()
    ):
        return "invalid or incomplete metadata"
    try:
        white_rating, black_rating = (int(headers[color + "Elo"]) for color in ("White", "Black"))
        played = datetime.strptime(headers["UTCDate"] + " " + headers["UTCTime"], "%Y.%m.%d %H:%M:%S")
    except (KeyError, ValueError):
        return "invalid ratings or date"
    initial, increment = map(int, control.groups())
    if min(white_rating, black_rating) <= 0 or initial + increment == 0:
        return "invalid ratings or time control"
    game_id = game_id[1]
    if db.execute("SELECT 1 FROM games WHERE game_id = ?", (game_id,)).fetchone():
        return "duplicate game"

    rows = []
    board = game.board()
    for ply, node in enumerate(game.mainline(), 1):
        clock = node.clock()
        evaluation = node.eval()
        score = evaluation.white() if evaluation is not None else None
        rows.append((
            game_id, ply, board.san(node.move), round(clock) if clock is not None else None,
            score.score() if score is not None else None,
            score.mate() if score is not None else None,
        ))
        board.push(node.move)
    if len(rows) < 20:
        return "fewer than 20 plies"
    if not any(row[4] is not None or row[5] is not None for row in rows):
        return "no engine annotations"

    db.executemany("INSERT OR IGNORE INTO players (username) VALUES (?)", [(white,), (black,)])
    opening_id = None
    eco, opening = headers.get("ECO", ""), headers.get("Opening", "").strip()
    if re.fullmatch(r"[A-E][0-9]{2}", eco) and opening and opening != "?":
        db.execute("INSERT OR IGNORE INTO openings (eco_code, opening_name) VALUES (?, ?)", (eco, opening))
        opening_id = db.execute(
            "SELECT opening_id FROM openings WHERE eco_code = ? AND opening_name = ?", (eco, opening)
        ).fetchone()[0]
    db.execute(
        """INSERT INTO games (
               game_id, played_at_utc, speed, initial_time_seconds, increment_seconds,
               white_player_id, black_player_id, white_rating, black_rating, opening_id, result
           ) VALUES (?, ?, ?, ?, ?,
               (SELECT player_id FROM players WHERE username = ?),
               (SELECT player_id FROM players WHERE username = ?), ?, ?, ?, ?)""",
        (game_id, played.isoformat() + "Z", speed, initial, increment,
         white, black, white_rating, black_rating, opening_id, result),
    )
    db.executemany(
        """INSERT INTO moves
           (game_id, ply, san, clock_after_seconds, eval_after_cp_white, mate_after_white)
           VALUES (?, ?, ?, ?, ?, ?)""",
        rows,
    )
    return "imported"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pgn", type=Path)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    if args.database.exists():
        parser.error("Choose a new database path.")
    schema = Path(__file__).with_name("chess_schema.sql").read_text(encoding="utf-8-sig")
    counts = Counter()
    with args.pgn.open(encoding="utf-8-sig") as source, sqlite3.connect(args.database) as db:
        db.executescript(schema)
        while (game := chess.pgn.read_game(source)) is not None:
            counts[load_game(db, game)] += 1
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Foreign key validation failed.")
    print(json.dumps(dict(counts), indent=2))


if __name__ == "__main__":
    main()
