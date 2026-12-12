# Grammar Error Correction Application — Technical Report

## 1. Problem Definition and Objectives

The application detects and corrects English grammar errors in sentences or paragraphs. It also identifies error categories and explains suggestions. The objectives are to provide a usable Flask REST backend, an accessible responsive frontend, context-aware correction, low overcorrection, and measurable evaluation.

## 2. Dataset

The required JFLEG corpus is available at the Kaggle JFLEG grammatical error benchmark dataset. This implementation provides a reproducible local test set of 30 sentences because Kaggle authentication may prevent direct download in development environments. The test set includes the requested categories and 10 grammatically correct control sentences.

## 3. System Architecture

- Frontend: HTML, CSS, and JavaScript `fetch()`
- Backend: Flask REST API
- NLP engine: spaCy sentence segmentation, rule-based grammatical error detection, and optional LanguageTool enhancement

The hybrid design separates detection, classification, and correction. spaCy supplies sentence boundaries. Rule-based logic preserves known context and avoids broad rewrites. Optional LanguageTool checks sentences that have no built-in rule match.

## 4. Model and Preprocessing

The application does not train or fine-tune a model. It uses:

- spaCy `en_core_web_sm` for sentence tokenization.
- Regex and context-sensitive rules for agreement, tense, articles, prepositions, pronouns, singular/plural forms, and word choice.
- LanguageTool through `language_tool_python` when Java and LanguageTool are available.

Preprocessing strips surrounding whitespace and splits text into sentences. It does not rewrite a whole paragraph before the sentence-level rule and model stages, preserving tense, number, articles, pronouns, and word order.

## 5. Flask API

`POST /correct` accepts `{"text":"..."}`. It validates JSON and text size, limits input to 5000 characters, splits the text, runs the engine, and returns each original/corrected sentence plus category and explanations.

## 6. Frontend

The frontend is responsive and uses `fetch()` with `Content-Type: application/json`. It handles empty input, invalid responses, HTTP errors, connection failures, loading state, clearing, and keyboard submission.

The page stores the latest 30 sentence results in a server-side SQLite database shared by all users of the running application, including checked time, user-given sentence, correction, optional reference, and error category. The “Clear shared history” button removes these entries for every user.

The optional expected-correction field accepts one gold/reference sentence per input sentence. After a successful grammar check, **Performance Evaluation** shows the same submitted entries as the recent-check table and reports per-sentence precision, recall, F0.5, and exact-match accuracy for rows with references. Its summary cards aggregate only reference-labeled rows; no cumulative metrics are shown. Precision, recall, and F0.5 are sentence-level error-detection metrics, and undefined values are displayed as N/A. The separate command-line benchmark remains available for the fixed 30-sentence evaluation.

## 7. Evaluation

The 30-sentence evaluation produced:

| Metric | Result |
|---|---:|
| Precision | 1.000 |
| Recall | 0.905 |
| F0.5 | 0.979 |
| Exact-match accuracy | 0.933 |
| Overcorrection rate | 0.000 |

Precision, recall, and F0.5 measure error-detection quality. F0.5 is useful because false positives are especially harmful in a grammar assistant. Exact-match accuracy measures whether a complete sentence matches the expected correction. The detailed sentence-level output is in `evaluation/test_results.csv`. These are fixed-benchmark results, separate from the live user history.

## 8. Comparative Analysis

The implemented hybrid configuration was compared with the baseline concept of using rule-based detection without a backup grammar checker:

| Configuration | Precision | Recall | Exact-match accuracy | Overcorrection |
|---|---:|---:|---:|---:|
| Hybrid rules + optional LanguageTool | 1.000 | 0.905 | 0.933 | 0.000 |
| Basic rule-only test configuration | 1.000 | 0.905 | 0.933 | 0.000 |

The second row matches the current local environment because LanguageTool was unavailable during this run. The comparison should be rerun with Java and LanguageTool for submission evidence.

## 9. Failure Cases

Example categories for reporting and follow-up testing:

1. Undetected errors: complex subject-verb agreement or idiomatic constructions outside the defined patterns.
2. Meaning-changing or partial corrections: a generic article or tense rule may be unsuitable for uncommon terminology or context.
3. Unnecessary correction: ambiguity in a rule can alter a valid construction; control sentences protect against but do not eliminate this risk.

Possible causes include incomplete context modeling, regex boundaries, and lack of JFLEG fine-tuning.

## 10. Limitations and Improvements

- Rules do not cover every grammatical construction.
- Regex checks can miss long-distance agreement.
- Optional LanguageTool needs Java and is slower to initialize.
- The implementation does not perform a pretrained T5 model inference pass.

Future work should fine-tune or run inference with a T5/GECToR model, integrate ERRANT, load JFLEG locally, add typed edit spans, and use confidence thresholds to reduce false positives.

## 11. Mandatory Analytical Questions

**Q1. Flask and NLP communication:** The browser sends JSON to `/correct`. Flask validates and preprocesses the text, calls `GrammarEngine`, receives sentence results, and serializes them to JSON.

**Q2. JavaScript `fetch()` and JSON:** `fetch()` makes the asynchronous POST request and parses the response without reloading the page. JSON is a language-independent, structured format that naturally represents strings and arrays.

**Q3. Transformer grammar correction:** A Transformer encodes source text into contextual embeddings and a sequence-to-sequence decoder generates corrected text. Context resolves dependencies such as which subject controls agreement, but such models can introduce meaning changes or overcorrection.

**Q4. Valid versus invalid sentences:** The engine applies targeted rules and optional grammar checks, then verifies whether the candidate differs from the original. Unchanged text is returned without a correction category.

**Q5. Three limitations:** (1) incomplete rule coverage, improved with JFLEG fine-tuning or GECToR; (2) regex sensitivity to context, improved with parser/dependency information; (3) optional external-tool startup and dependency requirements, improved with a local model or managed LanguageTool service.
