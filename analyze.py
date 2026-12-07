import argparse
from pathlib import Path
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp


CLOCK_BANDS = ["0–9", "10–29", "30–59", "60+"]
BLUNDER_BASE = ["ply", "mover_rating", "mover_rating_gap", "mover_eval_before_cp"]
BLUNDER_CLOCK = BLUNDER_BASE + ["clock_before_seconds", "increment_seconds"]
OUTCOME_BASE = ["white_rating_gap"]
OUTCOME_POSITION = OUTCOME_BASE + ["position_eval_cp_white"]
OUTCOME_CLOCK = OUTCOME_POSITION + ["initial_time_seconds", "increment_seconds", "white_clock_gap"]


def explore(games, moves, openings, output):
    clock = moves.assign(clock_band=pd.cut(
        moves.clock_before_seconds, [-1, 9, 29, 59, float("inf")], labels=CLOCK_BANDS,
    )).groupby(["clock_band", "speed"], observed=True).target_blunder.agg(
        moves="size", blunders="sum", rate="mean",
    ).reset_index()
    clock.to_csv(output / "clock_bands.csv", index=False)
    fig, ax = plt.subplots(figsize=(8.5, 4.8), layout="constrained")
    widths = {"blitz": (-0.19, "#22688c"), "rapid": (0.19, "#ce692e")}
    for speed, (offset, color) in widths.items():
        rows = clock[clock.speed == speed]
        bars = ax.bar(
            [CLOCK_BANDS.index(band) + offset for band in rows.clock_band],
            rows.rate * 100, width=0.36, label=speed.title(), color=color,
        )
        ax.bar_label(bars, labels=[f"{count:,}" for count in rows.moves], padding=3, fontsize=8)
    ax.set(xticks=range(4), xticklabels=CLOCK_BANDS, xlabel="Seconds before the move",
           ylabel="Blunders (%)", title="Blunder rate by remaining clock and game speed")
    ax.margins(y=0.2)
    ax.legend(title="Labels show eligible moves")
    fig.savefig(output / "clock_bands.png", dpi=170)
    plt.close(fig)

    results = games.groupby(["speed", "result"]).size().unstack(fill_value=0)
    results = results.reindex(columns=["1-0", "1/2-1/2", "0-1"], fill_value=0)
    results.columns = ["White win", "Draw", "Black win"]
    results.to_csv(output / "game_results.csv")
    ax = results.plot.bar(stacked=True, rot=0, color=["#22688c", "#d8ad55", "#52596c"])
    ax.set(xlabel="Game speed", ylabel="Games", title="Results of imported annotated games")
    ax.figure.tight_layout()
    ax.figure.savefig(output / "game_results.png", dpi=170)
    plt.close(ax.figure)
    openings.to_csv(output / "opening_results.csv", index=False)
    popular = openings.head(10).set_index("eco_code").iloc[::-1]
    rates = popular[["white_wins", "draws", "black_wins"]].div(popular.games, axis=0) * 100
    rates.columns = ["White win", "Draw", "Black win"]
    ax = rates.plot.barh(stacked=True, color=["#22688c", "#d8ad55", "#52596c"], xlim=(0, 100))
    ax.set(xlabel="Share of results (%)", ylabel="Opening ECO and sample size",
           title="Results for the ten most common openings")
    ax.set_yticks(range(len(popular)), [f"{eco} ({count})" for eco, count in popular.games.items()])
    ax.figure.tight_layout()
    ax.figure.savefig(output / "opening_results.png", dpi=170)
    plt.close(ax.figure)


def predict_probabilities(train, test, y_train, features, categorical, balanced):
    """Fit L2-regularized logistic regression with a reference class."""
    n_classes = y_train.shape[1]
    prevalence = y_train.mean(axis=0)
    if not features:
        return np.tile(prevalence, (len(test), 1)), None

    def design(frame):
        numeric = (frame[features] - means) / scales
        indicators = {
            f"{column}={level}": (frame[column] == level).astype(float)
            for column in categorical for level in sorted(train[column].unique())[1:]
        }
        return numeric.assign(**indicators).assign(intercept=1.0)

    means = train[features].mean()
    scales = train[features].std(ddof=0).replace(0, 1)
    design_train = design(train)
    x = design_train.to_numpy()
    weights = y_train @ (1 / (n_classes * prevalence)) if balanced else np.ones(len(train))
    penalty = 1 / len(train)

    def log_probabilities(matrix, slope):
        logits = np.column_stack([np.zeros(len(matrix)), matrix @ slope])
        return logits - logsumexp(logits, axis=1, keepdims=True)

    def objective(parameters):
        slope = parameters.reshape(x.shape[1], n_classes - 1)
        log_probs = log_probabilities(x, slope)
        loss = -np.mean(weights * (y_train * log_probs).sum(axis=1))
        loss += 0.5 * penalty * np.square(slope[:-1]).sum()
        residuals = weights[:, None] * (np.exp(log_probs) - y_train)
        gradient = x.T @ residuals[:, 1:] / len(train)
        gradient[:-1] += penalty * slope[:-1]
        return loss, gradient.ravel()

    fit = minimize(objective, np.zeros(x.shape[1] * (n_classes - 1)), jac=True, method="L-BFGS-B")
    if not fit.success:
        raise RuntimeError(f"Logistic regression fit failed: {fit.message}")
    slope = fit.x.reshape(x.shape[1], n_classes - 1)
    coefficients = pd.DataFrame(slope, index=design_train.columns)
    return np.exp(log_probabilities(design(test).to_numpy(), slope)), coefficients


def average_precision(actual, scores):
    ordered = np.argsort(-scores, kind="stable")
    ordered_scores = scores[ordered]
    ends = np.r_[np.flatnonzero(np.diff(ordered_scores)), len(ordered) - 1]
    true_positives = np.cumsum(actual[ordered])[ends]
    precision = true_positives / (ends + 1)
    recall = true_positives / true_positives[-1]
    return np.diff(recall, prepend=0) @ precision


def evaluate(data, target, test_ids, models, output, task):
    test = data.game_id.isin(test_ids)
    train_data, test_data = data.loc[~test], data.loc[test]
    y_train, y_test = train_data[target], test_data[target]
    labels = sorted(data[target].unique())
    if set(y_train) != set(labels) or set(y_test) != set(labels) or len(labels) < 2:
        raise ValueError(f"{task} needs every target class in both splits. Use a larger PGN sample.")
    summaries = []
    actual = pd.Categorical(y_test, categories=labels).codes
    encoded_train = np.eye(len(labels))[pd.Categorical(y_train, categories=labels).codes]
    for name, (features, categorical, balanced) in models.items():
        probabilities, coefficients = predict_probabilities(
            train_data, test_data, encoded_train, features, categorical, balanced,
        )
        prediction = probabilities.argmax(axis=1)
        matrix = np.zeros((len(labels), len(labels)), dtype=int)
        np.add.at(matrix, (actual, prediction), 1)
        correct = matrix.diagonal()
        predicted_count = matrix.sum(axis=0)
        support = matrix.sum(axis=1)
        per_class = pd.DataFrame({
            "precision": correct / np.maximum(1, predicted_count),
            "recall": correct / support,
            "f1-score": 2 * correct / (predicted_count + support),
            "support": support,
        }, index=labels)
        summary = {
            "task": task, "model": name, "train_games": train_data.game_id.nunique(),
            "test_games": test_data.game_id.nunique(), "train_rows": len(y_train),
            "test_rows": len(y_test), "accuracy": correct.sum() / len(y_test),
            "macro_f1": per_class["f1-score"].mean(),
            "log_loss": -np.log(probabilities[np.arange(len(actual)), actual].clip(1e-15, 1)).mean(),
        }
        if task == "blunder":
            summary["average_precision"] = average_precision(actual == 1, probabilities[:, 1])
        summaries.append(summary)
        per_class.to_csv(output / f"{task}_{name}_class_metrics.csv", index_label="class")
        pd.DataFrame(matrix, index=labels, columns=labels).to_csv(
            output / f"{task}_{name}_confusion.csv", index_label="actual / predicted",
        )
        if coefficients is not None:
            coefficients.columns = [f"{label} vs {labels[0]}" for label in labels[1:]]
            coefficients.to_csv(output / f"{task}_{name}_coefficients.csv", index_label="feature")
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        games = pd.read_sql_query("SELECT game_id, speed, result FROM game_details ORDER BY game_id", db)
        moves = pd.read_sql_query("SELECT * FROM blunder_model_data ORDER BY game_id, ply", db)
        outcomes = pd.read_sql_query("SELECT * FROM outcome_model_data ORDER BY game_id", db)
        openings = pd.read_sql_query("""
            SELECT eco_code, COUNT(*) AS games,
                   SUM(result = '1-0') AS white_wins, SUM(result = '0-1') AS black_wins,
                   SUM(result = '1/2-1/2') AS draws
            FROM game_details
            WHERE eco_code IS NOT NULL
            GROUP BY eco_code ORDER BY games DESC, eco_code
        """, db)
        coverage = pd.read_sql_query("""
            SELECT speed, COUNT(*) AS plies,
                   SUM(clock_after_seconds IS NOT NULL) AS clock_plies,
                   SUM(eval_after_cp_white IS NOT NULL) AS centipawn_plies,
                   SUM(mate_after_white IS NOT NULL) AS mate_plies
            FROM moves JOIN games USING (game_id) GROUP BY speed ORDER BY speed
        """, db)
    coverage.to_csv(args.output / "data_coverage.csv", index=False)
    explore(games, moves, openings, args.output)
    rng = np.random.default_rng(210)
    test_ids = pd.concat([
        group.game_id.iloc[rng.permutation(len(group))[:round(0.2 * len(group))]]
        for _, group in games.groupby(["speed", "result"])
    ])
    test_ids.to_csv(args.output / "test_game_ids.csv", index=False)
    rows = evaluate(
        moves, "target_blunder", test_ids,
        {
            "majority": ([], [], False),
            "without_clock": (BLUNDER_BASE, ["speed", "mover_color"], True),
            "with_clock": (BLUNDER_CLOCK, ["speed", "mover_color"], True),
        },
        args.output, "blunder",
    )
    rows += evaluate(
        outcomes, "target_result", test_ids,
        {
            "majority": ([], [], False),
            "ratings": (OUTCOME_BASE, [], False),
            "position": (OUTCOME_POSITION, ["speed"], False),
            "checkpoint": (OUTCOME_CLOCK, ["speed"], False),
        },
        args.output, "outcome",
    )
    metrics = pd.DataFrame(rows)
    metrics.to_csv(args.output / "metrics.csv", index=False)
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    main()
