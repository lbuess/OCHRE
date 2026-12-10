"""The counts of a judge's analysis and the OCHRE score.

This module needs no model and no GPU: it turns the text a judge wrote into
counts and the counts into a score. `ochre.parsing` reads the text.

    from ochre import parse_counts, score_analysis
    counts = parse_counts(analysis)      # dict, keyed by COUNT_COLUMNS
    score = score_analysis(analysis)     # float in [0, 1]

The score is

    credit  = 2w * matched_abnormal + 2(1 - w) * matched_normal
    penalty = a_abnormal + b_abnormal + c + d + e + f     (significant errors)
    score   = credit / (credit + penalty)

and 0 when the judge states no matched finding. A falsely reported or missed
*normal* finding carries no penalty. `w` weights abnormal over normal matched
findings.
"""

from ochre.parsing import COUNT_KEYS, diagnose

# The abnormal-finding weight w, selected on RaTE-Eval Task 2 (train).
DEFAULT_WEIGHT = 0.75

ERROR_CATEGORIES = (
    "(a) False report of a finding in the candidate",
    "(b) Missing a finding present in the reference",
    "(c) Misidentification of a finding's anatomic location/position",
    "(d) Misassessment of the severity of a finding",
    "(e) Mentioning a comparison that isn't in the reference",
    "(f) Omitting a comparison detailing a change from a prior study",
)

# Every count read from an analysis, as the judge wrote it.
COUNT_COLUMNS = (
    *ERROR_CATEGORIES,
    *(f"Insignificant {category}" for category in ERROR_CATEGORIES),
    "Matched Findings",
    "Total Significant Errors",
    "Total Insignificant Errors",
    "Matched Findings Normal",
    "Matched Findings Abnormal",
    f"{ERROR_CATEGORIES[0]} Normal",
    f"{ERROR_CATEGORIES[0]} Abnormal",
    f"{ERROR_CATEGORIES[1]} Normal",
    f"{ERROR_CATEGORIES[1]} Abnormal",
)

# The columns the reader fills, in the order of its COUNT_KEYS; the two totals
# are sums.
_READ_COLUMNS = tuple(column for column in COUNT_COLUMNS if not column.startswith("Total"))


def parse_counts(analysis):
    """The counts a judge wrote in one analysis, as a dict keyed by COUNT_COLUMNS.

    The reader is forgiving: a missing section or an unreadable count becomes
    0. `ochre.parsing.diagnose` reports where that happened.
    """
    read = diagnose(analysis)["counts"]
    counts = {column: read[key] for column, key in zip(_READ_COLUMNS, COUNT_KEYS)}
    counts["Total Significant Errors"] = sum(counts[category] for category in ERROR_CATEGORIES)
    counts["Total Insignificant Errors"] = sum(counts[f"Insignificant {category}"] for category in ERROR_CATEGORIES)
    return {column: counts[column] for column in COUNT_COLUMNS}


def error_count(counts):
    """The significant errors that count against the score: false and missed
    abnormal findings, and categories (c) to (f)."""
    a, b, c, d, e, f = ERROR_CATEGORIES
    return (
        counts[f"{a} Abnormal"]
        + counts[f"{b} Abnormal"]
        + counts[c]
        + counts[d]
        + counts[e]
        + counts[f]
    )


def score_from_counts(counts, weight=DEFAULT_WEIGHT):
    """The OCHRE score from the counts of one analysis."""
    credit = (
        2 * weight * counts["Matched Findings Abnormal"]
        + 2 * (1 - weight) * counts["Matched Findings Normal"]
    )
    penalty = error_count(counts)
    # The stated total decides "no matches": at 0 the split can be a parser
    # artifact ("-- Normal findings: 1. There are no matched findings ...").
    if counts["Matched Findings"] == 0 or credit == 0 or credit + penalty == 0:
        return 0.0
    return credit / (credit + penalty)


def score_analysis(analysis, weight=DEFAULT_WEIGHT):
    """The OCHRE score of one analysis."""
    return score_from_counts(parse_counts(analysis), weight)
