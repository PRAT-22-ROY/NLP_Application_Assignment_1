import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from flask import Flask, jsonify, request, send_from_directory

from grammar_engine import GrammarEngine
from evaluation_service import evaluate_benchmark


app = Flask(__name__, static_folder="static", static_url_path="")
app.config["HISTORY_DATABASE"] = os.environ.get(
    "GRAMMAR_HISTORY_DB",
    os.path.join(app.instance_path, "grammar_history.sqlite3"),
)
engine = GrammarEngine()
HISTORY_LIMIT = 30


def _connect_history_db():
    database_dir = os.path.dirname(os.path.abspath(app.config["HISTORY_DATABASE"]))
    os.makedirs(database_dir, exist_ok=True)
    connection = sqlite3.connect(app.config["HISTORY_DATABASE"], timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS grammar_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original TEXT NOT NULL,
            corrected TEXT NOT NULL,
            category TEXT NOT NULL,
            expected TEXT,
            checked_at TEXT NOT NULL
        )
        """
    )
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(grammar_history)").fetchall()
    }
    if "expected" not in columns:
        connection.execute("ALTER TABLE grammar_history ADD COLUMN expected TEXT")
    return connection


@contextmanager
def _history_connection():
    connection = _connect_history_db()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def _history_payload():
    with _history_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, original, corrected, category, expected, checked_at
            FROM grammar_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (HISTORY_LIMIT,),
        ).fetchall()

    history = []
    for row in rows:
        original = row["original"]
        corrected = row["corrected"]
        expected = row["expected"]
        metrics = _sentence_metrics(original, corrected, expected) if expected is not None else None
        history.append({
            "id": row["id"],
            "original": original,
            "corrected": corrected,
            "category": row["category"],
            "expected": expected,
            "checked_at": row["checked_at"],
            "changed": original != corrected,
            "metrics": metrics,
        })

    changed = sum(item["changed"] for item in history)
    category_counts = {}
    for item in history:
        category_counts[item["category"]] = category_counts.get(item["category"], 0) + 1

    processed = len(history)
    labeled = [item for item in history if item["metrics"] is not None]
    tp = sum(item["metrics"]["tp"] for item in labeled)
    fp = sum(item["metrics"]["fp"] for item in labeled)
    fn = sum(item["metrics"]["fn"] for item in labeled)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f05 = (
        1.25 * precision * recall / (0.25 * precision + recall)
        if precision is not None and recall is not None and 0.25 * precision + recall
        else None
    )
    controls = [item for item in labeled if item["expected"] == item["original"]]
    return {
        "history": history,
        "summary": {
            "processed": processed,
            "changed": changed,
            "unchanged": processed - changed,
            "change_rate": changed / processed if processed else 0.0,
            "category_counts": category_counts,
            "labeled": len(labeled),
            "precision": precision,
            "recall": recall,
            "f05": f05,
            "exact_match": (
                sum(item["metrics"]["exact_match"] for item in labeled) / len(labeled)
                if labeled else None
            ),
            "controls": len(controls),
            "overcorrection_rate": (
                sum(item["changed"] for item in controls) / len(controls)
                if controls else None
            ),
        },
    }


def _sentence_metrics(original, corrected, expected):
    needs_correction = original != expected
    detected_correction = corrected != original
    true_positive = int(needs_correction and detected_correction)
    false_positive = int(not needs_correction and detected_correction)
    false_negative = int(needs_correction and not detected_correction)
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive else None
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative else None
    )
    f05 = (
        1.25 * precision * recall / (0.25 * precision + recall)
        if precision is not None and recall is not None and 0.25 * precision + recall
        else None
    )
    return {
        "tp": true_positive,
        "fp": false_positive,
        "fn": false_negative,
        "precision": precision,
        "recall": recall,
        "f05": f05,
        "exact_match": corrected == expected,
    }


def _save_history(results, references):
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _history_connection() as connection:
        connection.executemany(
            """
            INSERT INTO grammar_history (original, corrected, category, expected, checked_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    item["original"],
                    item["corrected"],
                    item.get("error_category") or "Grammar",
                    references[index] if references else None,
                    checked_at,
                )
                for index, item in enumerate(results)
            ],
        )
        connection.execute(
            """
            DELETE FROM grammar_history
            WHERE id NOT IN (
                SELECT id FROM grammar_history ORDER BY id DESC LIMIT ?
            )
            """,
            (HISTORY_LIMIT,),
        )


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.post("/correct")
def correct():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "Request body must be valid JSON."}), 400

    text = payload.get("text")
    if not isinstance(text, str):
        return jsonify({"error": "The 'text' field must be a string."}), 400

    text = text.strip()
    if not text:
        return jsonify({"error": "Please enter some text to check."}), 400
    if len(text) > 5000:
        return jsonify({"error": "Text is limited to 5000 characters."}), 400

    results = engine.correct(text)
    references = payload.get("references", [])
    if not isinstance(references, list) or any(not isinstance(item, str) for item in references):
        return jsonify({"error": "The 'references' field must be an array of strings."}), 400
    if references and len(references) != len(results):
        return jsonify({
            "error": f"Provide one reference correction for each of the {len(results)} input sentences."
        }), 400
    references = [item.strip() for item in references]
    if any(not item for item in references):
        return jsonify({"error": "Reference corrections cannot be blank."}), 400

    _save_history(results, references)
    history_data = _history_payload()
    return jsonify({"results": results, **history_data})


@app.get("/history")
def history():
    return jsonify(_history_payload())


@app.delete("/history")
def clear_history():
    with _history_connection() as connection:
        connection.execute("DELETE FROM grammar_history")
    return jsonify(_history_payload())


@app.get("/evaluate")
def evaluate():
    summary, results = evaluate_benchmark(engine)
    return jsonify({"summary": summary, "results": results})


@app.get("/health")
def health():
    return jsonify({"status": "ok", "model": engine.model_name})


if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=False)
