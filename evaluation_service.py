from evaluation_data import TEST_CASES


def _metrics(tp, fp, fn, exact_matches, count, controls, overcorrections):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f05 = (1.25 * precision * recall / (0.25 * precision + recall)) if precision + recall else 0.0
    return {
        "processed": count,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f05": f05,
        "exact_match": exact_matches / count if count else 0.0,
        "controls": controls,
        "overcorrections": overcorrections,
        "overcorrection_rate": overcorrections / controls if controls else 0.0,
    }


def evaluate_benchmark(engine):
    tp = fp = fn = exact_matches = controls = overcorrections = 0
    rows = []

    for index, (original, expected) in enumerate(TEST_CASES, 1):
        result = engine.correct(original)[0]
        predicted = result["corrected"]
        needs_correction = original != expected
        detected_correction = predicted != original
        exact_match = predicted == expected

        if not needs_correction:
            controls += 1
            if detected_correction:
                overcorrections += 1

        if needs_correction and detected_correction:
            tp += 1
        elif detected_correction:
            fp += 1
        elif needs_correction:
            fn += 1

        if exact_match:
            exact_matches += 1

        rows.append({
            "index": index,
            "original": original,
            "expected": expected,
            "predicted": predicted,
            "detected_error": detected_correction,
            "exact_match": exact_match,
            "cumulative": _metrics(tp, fp, fn, exact_matches, index, controls, overcorrections),
        })

    return _metrics(tp, fp, fn, exact_matches, len(TEST_CASES), controls, overcorrections), rows
