#!/usr/bin/env python3
"""Convert stage-2 finding annotations into a publication-ready CSV.

The output is a flat table linked to the original RadEval reader-study CSV.
Each matched finding becomes one row. Cases without matches are retained as
rows with ``has_match=false`` and empty match-level columns.

Example:
    python code/export_finding_annotations_to_csv.py \
        --radeval-csv /path/to/reader_study_final_with_annotationsv3.csv \
        --output outputs/matched_findings.csv \
        /path/to/reader_1/matched_findings_step_02.json \
        /path/to/reader_2/matched_findings_step_02.json

By default, conversion stops if a matched finding has no classification.
Use --allow-incomplete only for draft exports.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any


CASE_ID_PATTERN = re.compile(
    r"^(?P<annotator>.+)_case_(?P<row_number>\d+)_prediction_(?P<prediction_number>\d+)$"
)

OUTPUT_COLUMNS = [
    "annotation_id",
    "case_id",
    "radeval_row_number",
    "radeval_annotator",
    "finding_annotator",
    "report_type",
    "images_path",
    "prediction_number",
    "ground_truth_report",
    "prediction_report",
    "radeval_annotation",
    "has_match",
    "match_id",
    "finding_class",
    "ground_truth_finding",
    "prediction_finding",
    "ground_truth_char_spans",
    "prediction_char_spans",
]

# Columns that hold report text or come from RadEval's own annotation. The
# offsets file in the repository is the full table without them.
TEXT_COLUMNS = {
    "report_type",
    "images_path",
    "ground_truth_report",
    "prediction_report",
    "radeval_annotation",
    "ground_truth_finding",
    "prediction_finding",
}

CLASS_ALIASES = {
    "normal": "normal",
    "normal finding": "normal",
    "abnormal": "abnormal",
    "abnormal finding": "abnormal",
}


class ValidationError(ValueError):
    """Raised when source data cannot be mapped without ambiguity."""


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def exact_text(value: Any) -> str:
    return "" if value is None else str(value)


def load_radeval_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {
            "annotator",
            "type",
            "ground_truth",
            "images_path",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValidationError(
                f"{path}: missing required columns: {', '.join(sorted(missing))}"
            )
        return list(reader)


def load_annotation_file(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise ValidationError(f"{path}: expected an object containing a 'cases' list")

    return data["cases"]


def finding_annotator_from_path(path: Path) -> str:
    for parent in path.parents:
        if re.fullmatch(r"reader_\d+", parent.name):
            return parent.name
    raise ValidationError(
        f"{path}: cannot determine finding annotator; place the file in a "
        "reader_<number> directory"
    )


def parse_case_id(case_id: str) -> tuple[str, int, int]:
    match = CASE_ID_PATTERN.fullmatch(case_id)
    if not match:
        raise ValidationError(
            f"Invalid case ID {case_id!r}; expected "
            "'<annotator>_case_<row>_prediction_<number>'"
        )

    return (
        match.group("annotator"),
        int(match.group("row_number")),
        int(match.group("prediction_number")),
    )


def validate_spans(
    spans: Any,
    source_text: str,
    stored_text: str,
    label: str,
    annotation_id: str,
    allow_incomplete: bool,
) -> str:
    if not isinstance(spans, list):
        raise ValidationError(f"{annotation_id}: {label} spans must be a list")
    if not spans:
        if allow_incomplete and not stored_text:
            return "[]"
        raise ValidationError(f"{annotation_id}: {label} must contain at least one span")

    normalized: list[list[int]] = []
    for span in spans:
        if (
            not isinstance(span, list)
            or len(span) != 2
            or not all(isinstance(value, int) for value in span)
        ):
            raise ValidationError(
                f"{annotation_id}: invalid {label} span {span!r}"
            )
        start, end = span
        if start < 0 or end <= start or end > len(source_text):
            raise ValidationError(
                f"{annotation_id}: {label} span [{start}, {end}] is outside "
                f"a report of length {len(source_text)}"
            )
        normalized.append([start, end])

    reconstructed = " | ".join(source_text[start:end] for start, end in normalized)
    if reconstructed != stored_text:
        raise ValidationError(
            f"{annotation_id}: {label} text does not match its source report"
        )

    return json.dumps(normalized, ensure_ascii=False, separators=(",", ":"))


def normalize_classification(
    value: Any,
    annotation_id: str,
    allow_incomplete: bool,
) -> str:
    raw = clean(value).lower()
    if not raw:
        if allow_incomplete:
            return ""
        raise ValidationError(
            f"{annotation_id}: missing finding classification; "
            "classify it or rerun with --allow-incomplete for a draft export"
        )
    if raw not in CLASS_ALIASES:
        raise ValidationError(
            f"{annotation_id}: unsupported finding classification {value!r}"
        )
    return CLASS_ALIASES[raw]


def case_context(
    case_id: str,
    radeval_rows: list[dict[str, str]],
) -> tuple[int, int, dict[str, str], str, str]:
    id_annotator, row_number, prediction_number = parse_case_id(case_id)
    if not 1 <= row_number <= len(radeval_rows):
        raise ValidationError(
            f"{case_id}: RadEval row {row_number} is outside 1..{len(radeval_rows)}"
        )

    source_row = radeval_rows[row_number - 1]
    source_annotator = clean(source_row.get("annotator"))
    if id_annotator.casefold() != source_annotator.casefold():
        raise ValidationError(
            f"{case_id}: ID annotator {id_annotator!r} does not match "
            f"RadEval annotator {source_annotator!r}"
        )

    prediction_column = f"prediction{prediction_number}"
    annotation_column = f"annotation{prediction_number}"
    if prediction_column not in source_row:
        raise ValidationError(
            f"{case_id}: RadEval CSV has no column {prediction_column!r}"
        )

    ground_truth = clean(source_row.get("ground_truth"))
    prediction = clean(source_row.get(prediction_column))
    if not ground_truth or not prediction:
        raise ValidationError(f"{case_id}: reference report or prediction is empty")

    return (
        row_number,
        prediction_number,
        source_row,
        ground_truth,
        clean(source_row.get(annotation_column)),
    )


def base_output_row(
    *,
    case_id: str,
    row_number: int,
    prediction_number: int,
    source_row: dict[str, str],
    ground_truth: str,
    prediction: str,
    radeval_annotation: str,
    finding_annotator: str,
) -> dict[str, Any]:
    return {
        "annotation_id": "",
        "case_id": case_id,
        "radeval_row_number": row_number,
        "radeval_annotator": clean(source_row.get("annotator")),
        "finding_annotator": finding_annotator,
        "report_type": clean(source_row.get("type")),
        "images_path": clean(source_row.get("images_path")),
        "prediction_number": prediction_number,
        "ground_truth_report": ground_truth,
        "prediction_report": prediction,
        "radeval_annotation": radeval_annotation,
        "has_match": "false",
        "match_id": "",
        "finding_class": "",
        "ground_truth_finding": "",
        "prediction_finding": "",
        "ground_truth_char_spans": "",
        "prediction_char_spans": "",
    }


def convert(
    radeval_csv: Path,
    annotation_files: list[Path],
    output_path: Path,
    allow_incomplete: bool,
) -> tuple[int, int, int]:
    radeval_rows = load_radeval_rows(radeval_csv)
    output_rows: list[dict[str, Any]] = []
    seen_case_ids: set[str] = set()
    case_count = 0
    match_count = 0
    incomplete_count = 0

    for annotation_file in annotation_files:
        cases = load_annotation_file(annotation_file)
        finding_annotator = finding_annotator_from_path(annotation_file)

        for case in cases:
            if not isinstance(case, dict):
                raise ValidationError(f"{annotation_file}: case must be an object")

            case_id = clean(case.get("id"))
            if not case_id:
                raise ValidationError(f"{annotation_file}: case is missing its ID")
            if case_id in seen_case_ids:
                raise ValidationError(
                    f"Duplicate case ID {case_id!r}; do not combine multiple "
                    "snapshots of the same annotation batch"
                )
            seen_case_ids.add(case_id)
            case_count += 1

            (
                row_number,
                prediction_number,
                source_row,
                ground_truth,
                radeval_annotation,
            ) = case_context(case_id, radeval_rows)
            prediction = clean(source_row.get(f"prediction{prediction_number}"))

            base_row = base_output_row(
                case_id=case_id,
                row_number=row_number,
                prediction_number=prediction_number,
                source_row=source_row,
                ground_truth=ground_truth,
                prediction=prediction,
                radeval_annotation=radeval_annotation,
                finding_annotator=finding_annotator,
            )

            matches = case.get("matches")
            if not isinstance(matches, list):
                raise ValidationError(f"{case_id}: 'matches' must be a list")
            if not matches:
                output_rows.append(base_row)
                continue

            seen_match_ids: set[str] = set()
            for finding_match in matches:
                if not isinstance(finding_match, dict):
                    raise ValidationError(f"{case_id}: match must be an object")

                match_id = clean(finding_match.get("match_id"))
                if not match_id:
                    raise ValidationError(f"{case_id}: match is missing match_id")
                if match_id in seen_match_ids:
                    raise ValidationError(f"{case_id}: duplicate match ID {match_id!r}")
                seen_match_ids.add(match_id)

                annotation_id = f"{case_id}_{match_id}"
                classification = normalize_classification(
                    finding_match.get("classification"),
                    annotation_id,
                    allow_incomplete,
                )
                if not classification:
                    incomplete_count += 1

                ground_truth_finding = exact_text(
                    finding_match.get("ground_truth_text")
                )
                prediction_finding = exact_text(finding_match.get("prediction_text"))
                ground_truth_spans = validate_spans(
                    finding_match.get("ground_truth_char_spans"),
                    ground_truth,
                    ground_truth_finding,
                    "ground-truth",
                    annotation_id,
                    allow_incomplete,
                )
                prediction_spans = validate_spans(
                    finding_match.get("prediction_char_spans"),
                    prediction,
                    prediction_finding,
                    "prediction",
                    annotation_id,
                    allow_incomplete,
                )

                row = dict(base_row)
                row.update(
                    {
                        "annotation_id": annotation_id,
                        "has_match": "true",
                        "match_id": match_id,
                        "finding_class": classification,
                        "ground_truth_finding": ground_truth_finding,
                        "prediction_finding": prediction_finding,
                        "ground_truth_char_spans": ground_truth_spans,
                        "prediction_char_spans": prediction_spans,
                    }
                )
                output_rows.append(row)
                match_count += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(output_rows)

    return case_count, match_count, incomplete_count


def write_offsets(full_csv: Path, offsets_csv: Path) -> None:
    """Write the text-free version of the table: the full CSV without TEXT_COLUMNS."""
    columns = [name for name in OUTPUT_COLUMNS if name not in TEXT_COLUMNS]
    with full_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    offsets_csv.parent.mkdir(parents=True, exist_ok=True)
    with offsets_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=columns, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Join stage-2 finding annotations to the original RadEval CSV and "
            "write a validated publication-ready CSV."
        )
    )
    parser.add_argument(
        "annotation_json",
        nargs="+",
        type=Path,
        help="One or more final stage-2 annotation JSON files",
    )
    parser.add_argument(
        "--radeval-csv",
        type=Path,
        required=True,
        help="Original RadEval reader-study CSV",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination CSV path",
    )
    parser.add_argument(
        "--offsets-output",
        type=Path,
        help="Also write the table without report text (offsets only) to this path",
    )
    parser.add_argument(
        "--allow-incomplete",
        action="store_true",
        help="Allow matched findings with an empty classification (drafts only)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        case_count, match_count, incomplete_count = convert(
            radeval_csv=args.radeval_csv,
            annotation_files=args.annotation_json,
            output_path=args.output,
            allow_incomplete=args.allow_incomplete,
        )
        if args.offsets_output:
            write_offsets(args.output, args.offsets_output)
    except (OSError, json.JSONDecodeError, ValidationError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    status = (
        f"Wrote {match_count} matched findings from {case_count} cases "
        f"to {args.output}"
    )
    if incomplete_count:
        status += f" ({incomplete_count} classifications are missing)"
    print(status)
    if args.offsets_output:
        print(f"Wrote the offsets-only table to {args.offsets_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
