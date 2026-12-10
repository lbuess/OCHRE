"""OCHRE: a metric for evaluating generated radiology reports.

    from ochre import OCHRE
    results = OCHRE()(references, candidates)

`OCHRE` needs torch and transformers, and `build_results` needs pandas. Both
are imported on first use, so the parser and the score (`parse_counts`,
`score_analysis`) work without them.
"""

from ochre.prompt import make_prompt
from ochre.scoring import (
    COUNT_COLUMNS,
    DEFAULT_WEIGHT,
    error_count,
    parse_counts,
    score_analysis,
    score_from_counts,
)

DEFAULT_MODEL = "lbuess/OCHRE-8B"

__all__ = [
    "OCHRE",
    "DEFAULT_MODEL",
    "DEFAULT_WEIGHT",
    "COUNT_COLUMNS",
    "make_prompt",
    "parse_counts",
    "error_count",
    "score_from_counts",
    "score_analysis",
    "build_results",
]


def __getattr__(name):
    # Imported on first use: the judge needs torch, the result table pandas.
    if name == "OCHRE":
        from ochre.judge import OCHRE

        return OCHRE
    if name == "build_results":
        from ochre.results import build_results

        return build_results
    raise AttributeError(f"module 'ochre' has no attribute {name!r}")
