# NLP Application Assignment 1: Grammar Error Correction

Flask and JavaScript application for grammar error detection and correction.

## Features

- REST endpoint: `POST /correct`
- Sentence splitting and hybrid correction
- Subject-verb agreement, tense, articles, prepositions, pronouns, singular/plural, and some word-choice checks
- Optional LanguageTool integration
- Responsive frontend with fetch, highlighting, explanations, and validation
- Server-persisted shared history table of the latest 30 checked sentences
- Performance panel with cumulative activity counts based on submitted sentences

## Setup

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m spacy download en_core_web_sm
py app.py
```

Open <http://127.0.0.1:5000> on the host computer. To let other devices on the same network use the app, share the host computer's local IP address at port 5000 (for example, `http://192.168.1.20:5000`). The host firewall must allow access. For internet access, deploy the app to a reachable server with persistent storage; do not expose Flask's development server directly to the internet.

The “Recent checks” table stores the latest 30 sentence results in a server-side SQLite database, shared by all users of that running app. Set `GRAMMAR_HISTORY_DB` to choose a persistent database path. Everyone with access to the app can view these submitted sentences, and “Clear shared history” removes them for everyone.

The optional **Expected corrections** field accepts one reference sentence per input sentence, in the same order. **Performance Evaluation** displays those same recent entries and calculates sentence-level precision, recall, F0.5, and exact match only when a reference was supplied. Rows without references show “Reference needed”; undefined per-sentence precision or recall is shown as N/A. The overall cards aggregate only labeled recent entries. The separate `py evaluate.py` command still runs the fixed 30-sentence labeled benchmark and writes its metrics and per-sentence results under `evaluation\`.

Java is required if the optional LanguageTool package is installed. The app continues to work with the built-in rule engine if spaCy, the spaCy model, Java, or LanguageTool is unavailable.

## API example

```json
POST /correct
{"text":"She go to college every day. They was playing cricket."}
```
