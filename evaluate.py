import csv
from pathlib import Path

from grammar_engine import GrammarEngine
from evaluation_service import evaluate_benchmark


def main():
    engine = GrammarEngine()
    summary, results = evaluate_benchmark(engine)
    rows = [
        {
            "original": row["original"],
            "expected": row["expected"],
            "predicted": row["predicted"],
            "detected_error": row["detected_error"],
            "exact_match": row["exact_match"],
            "cumulative_precision": row["cumulative"]["precision"],
            "cumulative_recall": row["cumulative"]["recall"],
            "cumulative_f05": row["cumulative"]["f05"],
            "cumulative_exact_match": row["cumulative"]["exact_match"],
        }
        for row in results
    ]

    output_dir = Path("evaluation")
    output_dir.mkdir(exist_ok=True)
    with (output_dir / "test_results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("Sentence count:", summary["processed"])
    print("Precision:", f"{summary['precision']:.3f}")
    print("Recall:", f"{summary['recall']:.3f}")
    print("F0.5:", f"{summary['f05']:.3f}")
    print("Exact-match accuracy:", f"{summary['exact_match']:.3f}")
    print("Overcorrection rate:", f"{summary['overcorrection_rate']:.3f}")
    print("Saved:", output_dir / "test_results.csv")


if __name__ == "__main__":
    main()
