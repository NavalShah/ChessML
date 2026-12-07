"""Extract annotated rated blitz and rapid games from a Lichess archive prefix."""

import argparse
from compression.zstd import ZstdDecompressor
import hashlib
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_prefix", type=Path)
    parser.add_argument("pgn", type=Path)
    args = parser.parse_args()
    compressed = args.archive_prefix.read_bytes()
    remaining = compressed
    chunks = []
    while remaining:
        frame = ZstdDecompressor()
        chunks.append(frame.decompress(remaining))
        remaining = frame.unused_data
    pgn = b"".join(chunks).decode("utf-8", errors="ignore")
    # The HTTP range can end in the middle of a record. A following Event tag
    # is the boundary used to retain only complete records.
    games = re.split(r"(?m)(?=^\[Event )", pgn)[1:-1]
    accepted = [
        game for game in games
        if re.match(r'\[Event "Rated (Blitz|Rapid) game"\]', game) and "[%eval" in game
    ]
    with args.pgn.open("w", encoding="utf-8", newline="\n") as target:
        target.writelines(accepted)
    print(json.dumps({
        "archive_prefix_bytes": len(compressed),
        "archive_prefix_sha256": hashlib.sha256(compressed).hexdigest(),
        "pgn_sha256": hashlib.sha256(args.pgn.read_bytes()).hexdigest(),
        "complete_games_scanned": len(games),
        "annotated_blitz_rapid_games": len(accepted),
    }, indent=2))


if __name__ == "__main__":
    main()
