import unittest
import tempfile
import os

from app import app
from grammar_engine import GrammarEngine


class GrammarEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = GrammarEngine()

    def test_illustrative_corrections(self):
        cases = {
            "She go to college every day.": "She goes to college every day.",
            "He have completed the assignment.": "He has completed the assignment.",
            "They was playing cricket.": "They were playing cricket.",
            "I am interested on NLP.": "I am interested in NLP.",
            "He bought an university book.": "He bought a university book.",
            "I have seen him yesterday.": "I saw him yesterday.",
            "There is three books on the table.": "There are three books on the table.",
        }
        for original, expected in cases.items():
            with self.subTest(original=original):
                result = self.engine.correct(original)[0]
                self.assertEqual(result["corrected"], expected)

    def test_control_sentence_is_not_modified(self):
        original = "The students completed their assignments."
        result = self.engine.correct(original)[0]
        self.assertEqual(result["corrected"], original)


class FlaskApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "history.sqlite3")
        self.previous_database_path = app.config["HISTORY_DATABASE"]
        app.config["HISTORY_DATABASE"] = self.database_path
        self.client = app.test_client()

    def tearDown(self):
        app.config["HISTORY_DATABASE"] = self.previous_database_path
        self.temp_dir.cleanup()

    def test_correct_endpoint(self):
        response = self.client.post("/correct", json={"text": "She go to college."})
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["results"][0]["corrected"], "She goes to college.")
        self.assertEqual(data["history"][0]["original"], "She go to college.")
        self.assertEqual(data["summary"]["changed"], 1)
        self.assertIsNone(data["history"][0]["metrics"])

    def test_reference_correction_returns_sentence_metrics(self):
        response = self.client.post(
            "/correct",
            json={
                "text": "She go to college every day.",
                "references": ["She goes to college every day."],
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        metrics = data["history"][0]["metrics"]
        self.assertEqual(metrics["precision"], 1.0)
        self.assertEqual(metrics["recall"], 1.0)
        self.assertEqual(metrics["f05"], 1.0)
        self.assertTrue(metrics["exact_match"])
        self.assertEqual(data["summary"]["labeled"], 1)

    def test_reference_count_must_match_sentence_count(self):
        response = self.client.post(
            "/correct",
            json={"text": "She go. They was ready.", "references": ["She goes."]},
        )
        self.assertEqual(response.status_code, 400)

    def test_history_is_shared_and_clearable(self):
        self.client.post("/correct", json={"text": "The students completed their assignments."})
        second_client = app.test_client()

        response = second_client.get("/history")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["history"][0]["original"], "The students completed their assignments.")

        response = second_client.delete("/history")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["summary"]["processed"], 0)

    def test_history_keeps_only_latest_30_sentences(self):
        text = " ".join(f"Sentence number {index} is correct." for index in range(31))
        response = self.client.post("/correct", json={"text": text})
        self.assertEqual(response.status_code, 200)
        history = response.get_json()["history"]
        self.assertEqual(len(history), 30)
        self.assertEqual(history[0]["original"], "Sentence number 30 is correct.")

    def test_empty_input(self):
        response = self.client.post("/correct", json={"text": " "})
        self.assertEqual(response.status_code, 400)

    def test_invalid_json_field(self):
        response = self.client.post("/correct", json={"text": 42})
        self.assertEqual(response.status_code, 400)

    def test_evaluate_returns_benchmark_and_cumulative_metrics(self):
        response = self.client.get("/evaluate")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["summary"]["processed"], 30)
        self.assertEqual(len(data["results"]), 30)
        self.assertIn("f05", data["results"][0]["cumulative"])
        self.assertIn("overcorrection_rate", data["summary"])
        self.assertEqual(data["results"][-1]["cumulative"], data["summary"])


if __name__ == "__main__":
    unittest.main()
