"""Read a judge's analysis: the counts it states, and whether the reader
found them where the format puts them.

This is the only place the analysis text is read. `ochre.scoring.parse_counts`
returns the counts of `diagnose` under their column names.

The reader is deliberately forgiving: a missing section becomes zeros, a count
written without its trailing period is picked up by a looser pattern. That is
right for scoring, but it hides format failures: a truncated generation and a
genuine "0 matched findings" produce the same counts. So `diagnose` also
records, per analysis, which of those paths the reader took.

    from ochre.parsing import diagnose
    diagnose(analysis)
    -> {"ok": False, "missing_sections": [], "missing_counts": ["sig (c)"],
        "fallbacks": ["matched"], "inconsistent": ["sig (a) split != count"],
        "omitted": [...], "counts": {...}}

Each entry of a list names one place in the analysis:
    missing_sections  a "[...]:" header that was not found, so all its counts
                      default to 0; a missing "Matched Findings" is the usual
                      sign of a truncated generation
    missing_counts    a category line was found but no number was read
    fallbacks         the number was read, but only by the looser pattern
                      (no trailing period)
    inconsistent      the "-- Normal/Abnormal findings" split is absent for a
                      count > 0, or does not add up to the count
    omitted           informational, not a failure: error categories the
                      analysis left out, which the format defines as 0

`ok` is True when the first four lists are empty.
"""

import re

SECTIONS = ("Clinically Significant Errors", "Clinically Insignificant Errors", "Matched Findings")
CATEGORIES = "abcdef"

_COUNT_AFTER_COLON = re.compile(r":\s*(\d+)\b(?=\.)")
_COUNT_AFTER_COLON_LOOSE = re.compile(r":\s*(\d+)\b")
_LEADING_COUNT = re.compile(r"^\s*(\d+)(?=\.)")
_LEADING_COUNT_LOOSE = re.compile(r"^\s*(\d+)\b")
_DETAIL = {label: re.compile(rf"-- {label} findings:\s*(\d+)") for label in ("Normal", "Abnormal")}


def find_section(text, name):
    """The body of "[name]:" up to the next blank line, or None."""
    m = re.search(rf"\[{name}\]:\s*(.*?)(?:\n\s*\n|\Z)", text or "", re.DOTALL)
    return m.group(1) if m else None


def read_count_after_colon(line):
    """"(a) ...: 3. text" -> (3, "primary"); "(a) ...: 3" -> (3, "fallback");
    nothing readable -> (None, None)."""
    m = _COUNT_AFTER_COLON.search(line)
    if m:
        return int(m.group(1)), "primary"
    m = _COUNT_AFTER_COLON_LOOSE.search(line)
    if m:
        return int(m.group(1)), "fallback"
    return None, None


def read_leading_count(text):
    """"2. finding; finding" -> (2, "primary"); "2 finding" -> (2, "fallback")."""
    m = _LEADING_COUNT.match(text)
    if m:
        return int(m.group(1)), "primary"
    m = _LEADING_COUNT_LOOSE.match(text)
    if m:
        return int(m.group(1)), "fallback"
    return None, None


def read_detail(block, label):
    m = _DETAIL[label].search(block)
    return int(m.group(1)) if m else None


def _category_blocks(content):
    """Split a section body into per-category blocks, keyed by letter: by the
    "(a) " markers, with the numbered "(1) " variant as fallback."""
    for markers in ([f"({c}) " for c in CATEGORIES], [f"({i}) " for i in range(1, 7)]):
        positions = sorted((content.find(m), i) for i, m in enumerate(markers) if content.find(m) != -1)
        if positions:
            blocks = {}
            for n, (start, i) in enumerate(positions):
                end = positions[n + 1][0] if n + 1 < len(positions) else len(content)
                blocks[CATEGORIES[i]] = content[start:end]
            return blocks
    return {}


def _category_lines(content):
    """The "(a) ..." lines of a section body, sorted, keyed by letter; judges
    that number the categories "(1) ..." are read the same way."""
    for pattern, markers in (
        (r"\([a-f]\) .*", [f"({c}) " for c in CATEGORIES]),
        (r"\([1-6]\) .*", [f"({i}) " for i in range(1, 7)]),
    ):
        lines = sorted(re.findall(pattern, content))
        if lines:
            break
    return {c: [line for line in lines if line.startswith(m)] for c, m in zip(CATEGORIES, markers)}


def _check_split(where, count, block, diag):
    normal, abnormal = read_detail(block, "Normal"), read_detail(block, "Abnormal")
    if count > 0 and normal is None and abnormal is None:
        diag["inconsistent"].append(f"{where} split missing")
    elif (normal or 0) + (abnormal or 0) != count and (normal is not None or abnormal is not None):
        diag["inconsistent"].append(f"{where} split != count")
    return normal or 0, abnormal or 0


def _read_significant(content, diag):
    """A category spans from its marker to the next one, so that the split
    lines of (a) and (b) belong to it. Of a category listed twice, the first
    is read."""
    counts = diag["counts"]
    blocks = _category_blocks(content)
    for c in CATEGORIES:
        where = f"sig ({c})"
        if c not in blocks:
            # Not a failure: an analysis may list only the categories with
            # errors, and an omitted category is 0.
            diag["omitted"].append(where)
            continue
        count, how = read_count_after_colon(blocks[c].split("\n")[0])
        if count is None:
            diag["missing_counts"].append(where)
        else:
            counts[f"sig_{c}"] = count
            if how == "fallback":
                diag["fallbacks"].append(where)
        # The split lines are read whenever the block exists, even if the
        # count line itself was unreadable.
        if c in "ab":
            counts[f"sig_{c}_normal"], counts[f"sig_{c}_abnormal"] = _check_split(where, count or 0, blocks[c], diag)


def _read_insignificant(content, diag):
    """A category is one line. Of a category listed twice, the last readable
    line in sorted order is read."""
    counts = diag["counts"]
    for c, lines in _category_lines(content).items():
        where = f"insig ({c})"
        if not lines:
            diag["omitted"].append(where)
            continue
        readable = [(count, how) for count, how in map(read_count_after_colon, lines) if count is not None]
        if not readable:
            diag["missing_counts"].append(where)
            continue
        counts[f"insig_{c}"], how = readable[-1]
        if how == "fallback":
            diag["fallbacks"].append(where)


def _read_matched(content, diag):
    counts = diag["counts"]
    count, how = read_leading_count(content)
    if count is None:
        diag["missing_counts"].append("matched")
    else:
        counts["matched"] = count
        if how == "fallback":
            diag["fallbacks"].append("matched")
    counts["matched_normal"], counts["matched_abnormal"] = _check_split("matched", count or 0, content, diag)


COUNT_KEYS = (
    *(f"sig_{c}" for c in CATEGORIES),
    *(f"insig_{c}" for c in CATEGORIES),
    "matched",
    "matched_normal",
    "matched_abnormal",
    "sig_a_normal",
    "sig_a_abnormal",
    "sig_b_normal",
    "sig_b_abnormal",
)


def diagnose(response):
    """The counts of one analysis, keyed by COUNT_KEYS, and its format diagnostics."""
    diag = {"missing_sections": [], "missing_counts": [], "fallbacks": [], "inconsistent": [], "omitted": []}
    diag["counts"] = dict.fromkeys(COUNT_KEYS, 0)
    for name, read in zip(SECTIONS, (_read_significant, _read_insignificant, _read_matched)):
        content = find_section(response, name)
        if content is None:
            diag["missing_sections"].append(name)
        elif not content.startswith("No"):  # "No errors." is all zeros, by design
            read(content, diag)
    diag["ok"] = not (diag["missing_sections"] or diag["missing_counts"] or diag["fallbacks"] or diag["inconsistent"])
    return diag


# Columns added to the result table, in this order.
CSV_COLUMNS = ("parse_ok", "parse_missing_sections", "parse_missing_counts", "parse_fallbacks", "parse_inconsistent")


def diagnose_rows(responses):
    """One flat dict per analysis for the result table: a bool and four
    ';'-joined lists (empty string when nothing happened)."""
    rows = []
    for r in responses:
        d = diagnose(r)
        rows.append(
            {
                "parse_ok": d["ok"],
                "parse_missing_sections": ";".join(d["missing_sections"]),
                "parse_missing_counts": ";".join(d["missing_counts"]),
                "parse_fallbacks": ";".join(d["fallbacks"]),
                "parse_inconsistent": ";".join(d["inconsistent"]),
            }
        )
    return rows

