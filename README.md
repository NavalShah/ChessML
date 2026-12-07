# Chess under time pressure

CS 210 final project by Naval Shah and Aditya Joshi. See the [final report](final_report.md) for the research questions, evaluation, and limitations.

## Run with Python 3.15

The commands below use PowerShell. If the Windows launcher is unavailable, replace `py -3.15` with the full path to your Python 3.15 executable. Python 3.15 includes SQLite and the Zstandard decompressor used to recreate the input sample.

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe import_games.py lichess-annotated.pgn chess.sqlite3
.\.venv\Scripts\python.exe analyze.py chess.sqlite3 results
```

The importer expects a new database path and validates foreign keys before committing. To run the import again, use a new path and pass that path to the analysis command. The analysis writes charts, data counts, the test game IDs, model metrics, confusion matrices, and coefficients to the output directory.

## Recreate the input sample

The included PGN was extracted from the first 16,000,000 compressed bytes of the January 2024 standard rated archive. The sample uses only complete records with a rated blitz or rapid event tag and an engine annotation. Source games are released under CC0. [Lichess Open Database](https://database.lichess.org/#standard_games)

```powershell
curl.exe -fL --range 0-15999999 https://database.lichess.org/standard/lichess_db_standard_rated_2024-01.pgn.zst -o lichess-2024.pgn.zst
.\.venv\Scripts\python.exe prepare_sample.py lichess-2024.pgn.zst lichess-annotated.pgn
```

The extractor should report 49,323 complete source games and 2,888 annotated blitz or rapid games, with PGN SHA-256 `4a4cf7f29ae3ed9b3b0dff32f9a3773d66d5bcfbcbe190193b50869304eeeec9`.

## Inspect the SQL

Open `chess.sqlite3` with SQLite 3.37 or newer and run `chess_queries.sql`. Its six queries show game metadata, move features, clock-band blunder rates, opening outcomes, and the two modeling tables.

For the synthetic SQL demo, run `chess_schema.sql`, then `chess_sample_data.sql`, then `chess_queries.sql` in a separate blank database. The demo has four games and 34 plies. Its short games exercise the underlying view logic. The real-data queries for prediction use move 10 or later and produce rows on the imported data.
