# Data Format

RadEval-MF comes in two file types:

- **CSV**: the annotation table, one row per matched finding. This is the
  dataset. See [Annotation Table (CSV)](#annotation-table-csv).
- **JSON**: the files the two HTML tools read and write. You only need these
  to view or create annotations in the tools. See
  [Tool Files (JSON)](#tool-files-json).

Case IDs and character spans mean the same in both; the first two sections
describe them. The example values below are invented.

## Case IDs

Used in the CSV column `case_id` and in the JSON field `id`.

```text
<annotator>_case_<row>_prediction_<n>      e.g. julie_case_0001_prediction_1
```

- `annotator`: the RadEval `annotator` value of the row, in lower case
- `row`: position of the row in the RadEval CSV, starting at 1, without the header
- `n`: which generated report, i.e. the RadEval column `prediction<n>`

The RadEval row order must stay unchanged for the IDs to be valid.

## Character Spans

Used in the CSV columns and JSON fields `ground_truth_char_spans` and
`prediction_char_spans`.

A span `[start, end]` marks a piece of a report: characters are counted from 0,
`start` is the first marked character and `end` is the one after the last. The
report is the RadEval cell with leading and trailing whitespace removed.

```text
report:  "Small left pleural effusion. No pneumothorax."
span:    [6, 27]
selects: "left pleural effusion"
```

A reader can mark one finding as several separate pieces of the same report.
This happens when a sentence covers more than one finding. Below, the finding
"no pneumothorax" shares the word "No" with the pleural effusion, so the reader
marks two pieces. The finding then has one span per piece, and its phrase is
written with ` | ` between the pieces:

```text
report:  "No pleural effusion or pneumothorax."
spans:   [[0, 2], [23, 35]]
phrase:  "No | pneumothorax"
```

Where the two file types differ:

| | CSV | JSON |
|---|---|---|
| Spans | Text of a JSON array, e.g. `"[[0,2],[23,35]]"` | Nested array, e.g. `[[0, 2], [23, 35]]` |
| Phrase | Columns `ground_truth_finding` and `prediction_finding` | Fields `ground_truth_text` and `prediction_text` |

## Annotation Table (CSV)

One row per matched finding. A case without matches has one row with
`has_match=false` and empty match columns.

There are two versions of this CSV:

- `results/ochre_finding_annotations_offsets.csv`, in this repository: without
  the columns marked * below, so without any report text.
- `results/ochre_finding_annotations.csv`, created by the rebuild: all columns.

| Column | Description |
|---|---|
| `annotation_id` | `<case_id>_<match_id>`; empty for cases without matches |
| `case_id` | Case ID |
| `radeval_row_number` | Row in the RadEval CSV, starting at 1 |
| `radeval_annotator` | RadEval `annotator` value of the row |
| `finding_annotator` | Reader who made the annotation (`reader_1` or `reader_2`) |
| `report_type` * | RadEval `type` value |
| `images_path` * | RadEval image path(s) |
| `prediction_number` | Which generated report |
| `ground_truth_report` * | Reference report |
| `prediction_report` * | Generated report |
| `radeval_annotation` * | RadEval's error annotation for this generated report |
| `has_match` | `true` for a matched finding, `false` for a case without matches |
| `match_id` | Match ID within the case (`M1`, `M2`, ...) |
| `finding_class` | `normal` or `abnormal` |
| `ground_truth_finding` * | Matched phrase in the reference report |
| `prediction_finding` * | Matched phrase in the generated report |
| `ground_truth_char_spans` | Spans in the reference report |
| `prediction_char_spans` | Spans in the generated report |

Reports contain commas and line breaks, so read the file with a CSV parser.

## Tool Files (JSON)

These JSON files are read and written by the two HTML tools. None of them is in
the repository; the rebuild creates them.

### Dataset Batch JSON

`data/batch_*.json`: the reports to annotate.

```json
[
  {
    "id": "julie_case_0001_prediction_1",
    "data": {
      "annotator": "Julie",
      "ground_truth": "Full reference report",
      "prediction": "Full generated report",
      "prediction_num": 1
    }
  }
]
```

### Annotations JSON

`results/annotations_reader_*.json`, and the files the tools export.

```json
{
  "classified_at": "YYYY-MM-DD HH:MM:SS",
  "cases": [
    {
      "id": "julie_case_0001_prediction_1",
      "matches": [
        {
          "match_id": "M1",
          "classification": "abnormal",
          "comment": "",
          "color": "#fecaca",
          "ground_truth_char_spans": [[44, 71]],
          "prediction_char_spans": [[0, 21]],
          "ground_truth_text": "Small left pleural effusion",
          "prediction_text": "Left pleural effusion"
        }
      ]
    }
  ]
}
```

- The Step 1 tool writes this JSON without `classification` and with `exported_at` instead
  of `classified_at`. The Step 2 tool adds `classification`: `normal`, `abnormal`, or
  empty if not yet labelled.
- Autosave files can also contain `autosaved_at`.
- An empty span list means no text was selected on that side. The released
  annotations have no such match.
- The rebuilt `results/annotations_reader_*.json` files have no timestamp and no
  `color`; the tools assign colours on import. Both tools accept them.
