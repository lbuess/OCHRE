"""Dataset-level summary of a result table.

    from ochre.summary import summarize
    summarize(results)
"""

from ochre.scoring import ERROR_CATEGORIES


def summarize(results):
    """Summary statistics of a result table returned by `OCHRE`.

    Returns a dict with
        n, mean, std         number of pairs, mean and standard deviation of the score
        error_free           per error category, the share of pairs without a
                             clinically significant error of that kind; as in
                             the score, false and missed normal findings are
                             not counted in (a) and (b)
        abnormal_findings    precision, recall and F1 over abnormal findings,
                             pooled over all pairs (matched = true positive,
                             falsely reported = false positive, missed = false
                             negative)
    """
    scores = results["ochre_score"]
    a, b = ERROR_CATEGORIES[:2]
    tp = int(results["Matched Findings Abnormal"].sum())
    fp = int(results[f"{a} Abnormal"].sum())
    fn = int(results[f"{b} Abnormal"].sum())
    # The errors that count against the score: (a) and (b) only for abnormal findings.
    counted = {a: f"{a} Abnormal", b: f"{b} Abnormal"}
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    return {
        "n": len(results),
        "mean": float(scores.mean()),
        "std": float(scores.std(ddof=0)),
        "error_free": {
            category: float((results[counted.get(category, category)] == 0).mean())
            for category in ERROR_CATEGORIES
        },
        "abnormal_findings": {"precision": precision, "recall": recall, "f1": f1},
    }
