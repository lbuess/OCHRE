# Annotation Results

`ochre_finding_annotations_offsets.csv` holds the RadEval-MF annotations: one
row per matched finding, plus one row with `has_match=false` for each case
without a match.

- 208 cases, 158 with at least one match and 50 without
- 324 matched findings: 156 normal, 168 abnormal

The file has no report text. Findings are character spans into the RadEval
reports. `code/rebuild_from_radeval.py` adds the reports and phrases from your
RadEval download; see the [package README](../README.md).
