# Grammar Error Correction

A small web application that detects and corrects selected English grammar errors. It uses a Flask API, a browser-based interface, and a hybrid correction engine: built-in rules handle common patterns, with LanguageTool used when available.

## Features

- Corrects common subject-verb agreement, tense, article, preposition, pronoun, singular/plural, and word-choice errors.
- Splits paragraphs into sentences and returns corrections with error categories and explanations.
- Provides a responsive web interface and a JSON API.
- Keeps the latest 30 sentence checks in a shared SQLite history for the running app.
- Evaluates corrections when you provide reference sentences, and includes a fixed 30-sentence benchmark.
- Falls back to rule-based corrections if the spaCy English model or LanguageTool is unavailable.

This is a rule-based learning project, not a general-purpose grammar checker. It may miss errors or suggest an imperfect correction; review suggestions before using them.

## Requirements

- Python 3.10 or newer
- Git
- Internet access for the initial Python package and optional spaCy model downloads
- Java is optional. LanguageTool requires a working Java runtime; without it, the application uses its built-in rules.

## Setup

Clone the repository and enter the project directory:

```shell
git clone https://github.com/PRAT-22-ROY/NLP_Application_Assignment_1.git
cd NLP_Application_Assignment_1
```

Create and activate a virtual environment.

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```shell
python3 -m venv .venv
source .venv/bin/activate
```

Install the Python dependencies:

```shell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The spaCy English model improves sentence splitting. Install it if desired:

```shell
python -m spacy download en_core_web_sm
```

Without this model, the app uses a basic sentence-splitting fallback. LanguageTool is also optional at runtime; install Java if you want its additional grammar checks.

## Run the application

From the project directory, with the virtual environment active:

```shell
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser. Stop the server with `Ctrl+C`.

The Flask development server is intended for local use and testing. Do not expose it directly to the public internet; use a production WSGI server and appropriate access controls for a deployment.

## Try these examples

Paste the following into **Text to check**:

```text
She go to college every day.
They was playing cricket.
I am interested on NLP.
He bought an university book.
The students completed their assignments.
```

Expected results for the first four sentences:

```text
She goes to college every day.
They were playing cricket.
I am interested in NLP.
He bought a university book.
```

The last sentence is a control example and should remain unchanged. The rules cover selected patterns, so results can vary for sentences outside those patterns.

To see sentence-level evaluation, paste one reference correction per input sentence into **Expected corrections**, in the same order. For example, for the first two test sentences use:

```text
She goes to college every day.
They were playing cricket.
```

Choose **Check Grammar** to see corrections and the recent-check history. Choose **Performance Evaluation** to view metrics for entries that have reference corrections. The app keeps only the latest 30 sentences; the history and its clear button are shared by all users of the same running instance.

## API

`POST /correct` accepts JSON containing `text`. An optional `references` array must have one non-empty string per input sentence.

Example request:

```json
{
  "text": "She go to college every day.",
  "references": ["She goes to college every day."]
}
```

Example using `curl`:

```shell
curl -X POST http://127.0.0.1:5000/correct \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"She go to college every day.\"}"
```

Other endpoints:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Check whether the app is running and see the active engine |
| `GET` | `/history` | Read the latest shared checks and summary |
| `DELETE` | `/history` | Clear the shared check history |
| `GET` | `/evaluate` | Run the fixed benchmark and return its metrics |

History is stored in `instance/grammar_history.sqlite3` by default. Set `GRAMMAR_HISTORY_DB` to use another database path. Anyone with access to the running app can view the shared history, so do not submit private text to an instance you do not control.

## Tests and benchmark

Run the unit and API tests:

```shell
python -m unittest discover -s tests
```

Run the fixed 30-sentence benchmark:

```shell
python evaluate.py
```

The benchmark prints precision, recall, F0.5, exact-match accuracy, and overcorrection rate, then writes per-sentence results to `evaluation/test_results.csv`.
