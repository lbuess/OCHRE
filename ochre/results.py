"""The result table: one row per report pair."""

import pandas as pd

from ochre.parsing import CSV_COLUMNS, diagnose_rows
from ochre.scoring import (
    COUNT_COLUMNS,
    DEFAULT_WEIGHT,
    ERROR_CATEGORIES,
    error_count,
    parse_counts,
    score_from_counts,
)

RESULT_COLUMNS = [
    "reference",
    "candidate",
    "ochre_analysis",
    "ochre_score",
    "ochre_error_count",
    "Total Significant Errors",
    # (a) and (b) are also split into normal and abnormal findings.
    *(
        column
        for category in ERROR_CATEGORIES[:2]
        for column in (category, f"{category} Normal", f"{category} Abnormal")
    ),
    *ERROR_CATEGORIES[2:],
    "Total Insignificant Errors",
    *(f"Insignificant {category}" for category in ERROR_CATEGORIES),
    "Matched Findings",
    "Matched Findings Normal",
    "Matched Findings Abnormal",
]


def build_results(references, candidates, analyses, weight=DEFAULT_WEIGHT):
    """The result table for a list of analyses: one row per report pair with
    the analysis, the score, the counts and the parser diagnostics."""
    counts = [parse_counts(analysis) for analysis in analyses]
    table = pd.DataFrame(counts, columns=list(COUNT_COLUMNS))
    table["reference"] = list(references)
    table["candidate"] = list(candidates)
    table["ochre_analysis"] = list(analyses)
    table["ochre_score"] = [score_from_counts(row, weight) for row in counts]
    table["ochre_error_count"] = [error_count(row) for row in counts]
    diagnostics = pd.DataFrame(diagnose_rows(analyses), columns=list(CSV_COLUMNS))
    return pd.concat([table[RESULT_COLUMNS], diagnostics], axis=1)
