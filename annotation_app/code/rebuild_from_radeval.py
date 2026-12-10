#!/usr/bin/env python3
"""Rebuild the full RadEval-MF annotations from a local RadEval copy.

The repository ships the annotations without any report text: case IDs, match
IDs, character spans and labels. This script joins them with the RadEval
reader-study CSV, which you obtain from its original source, and writes:

    <output-dir>/
        data/batch_*.json                       annotation inputs (full reports)
        results/ochre_finding_annotations.csv   final table used by the evaluation
        results/annotations_reader_*.json       the same annotations, loadable in the tools

The spans are checked against the length of each report, and the case IDs
against the RadEval annotator column, so a reordered or truncated RadEval CSV
is rejected. Use the unmodified reader-study file.

Example:
    python3 code/rebuild_from_radeval.py \
        --radeval-csv /path/to/reader_study_final_with_annotationsv3.csv \
        --output-dir /path/to/radeval_mf_full
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path
from typing import Any

from build_annotation_batches import build_all_batches
from export_finding_annotations_to_csv import (
    OUTPUT_COLUMNS,
    case_context,
    clean,
    load_radeval_rows,
)

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
OFFSETS_CSV = "results/ochre_finding_annotations_offsets.csv"
FINAL_CSV = "results/ochre_finding_annotations.csv"


class RebuildError(Exception):
    pass


def slice_spans(spans: list[list[int]], source: str, label: str) -> str:
    """Return the phrase selected by the spans, joined the way the tools do."""
    pieces = []
    for start, end in spans:
        if start < 0 or end <= start or end > len(source):
            raise RebuildError(
                f"{label}: span [{start}, {end}] is outside a report of "
                f"length {len(source)}; the RadEval CSV does not match"
            )
        pieces.append(source[start:end])
    return " | ".join(pieces)


def restore_rows(
    path: Path, radeval_rows: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Join the text-free final table with the RadEval reports."""
    with path.open("r", encoding="utf-8", newline="") as handle:
        offset_rows = list(csv.DictReader(handle))

    output_rows: list[dict[str, Any]] = []
    for offsets in offset_rows:
        case_id = offsets["case_id"]
        _, prediction_number, source_row, ground_truth, radeval_annotation = (
            case_context(case_id, radeval_rows)
        )
        prediction = clean(source_row.get(f"prediction{prediction_number}"))
        row = dict(offsets)
        row.update(
            {
                "report_type": clean(source_row.get("type")),
                "images_path": clean(source_row.get("images_path")),
                "ground_truth_report": ground_truth,
                "prediction_report": prediction,
                "radeval_annotation": radeval_annotation,
                "ground_truth_finding": "",
                "prediction_finding": "",
            }
        )
        if offsets["has_match"] == "true":
            label = offsets["annotation_id"]
            row["ground_truth_finding"] = slice_spans(
                json.loads(offsets["ground_truth_char_spans"]),
                ground_truth,
                f"{label} (ground truth)",
            )
            row["prediction_finding"] = slice_spans(
                json.loads(offsets["prediction_char_spans"]),
                prediction,
                f"{label} (prediction)",
            )
        output_rows.append(row)
    return output_rows


def to_csv(output_rows: list[dict[str, Any]]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(output_rows)
    return buffer.getvalue().encode("utf-8")


def to_tool_json(output_rows: list[dict[str, Any]]) -> dict[str, bytes]:
    """Write the annotations per reader in the JSON format of the two tools."""
    readers: dict[str, dict[str, dict[str, Any]]] = {}
    for row in output_rows:
        cases = readers.setdefault(row["finding_annotator"], {})
        case = cases.setdefault(row["case_id"], {"id": row["case_id"], "matches": []})
        if row["has_match"] == "true":
            case["matches"].append(
                {
                    "match_id": row["match_id"],
                    "classification": row["finding_class"],
                    "comment": "",
                    "ground_truth_char_spans": json.loads(
                        row["ground_truth_char_spans"]
                    ),
                    "prediction_char_spans": json.loads(row["prediction_char_spans"]),
                    "ground_truth_text": row["ground_truth_finding"],
                    "prediction_text": row["prediction_finding"],
                }
            )
    return {
        f"results/annotations_{reader}.json": json.dumps(
            {"cases": list(cases.values())}, indent=2, ensure_ascii=False
        ).encode("utf-8")
        for reader, cases in readers.items()
    }


def rebuild(radeval_csv: Path) -> dict[str, bytes]:
    """Return {relative path: content} for every file of the full package."""
    files: dict[str, bytes] = {}
    for filename, _, content in build_all_batches(radeval_csv):
        files[f"data/{filename}"] = content
    output_rows = restore_rows(
        PACKAGE_ROOT / OFFSETS_CSV, load_radeval_rows(radeval_csv)
    )
    files[FINAL_CSV] = to_csv(output_rows)
    files.update(to_tool_json(output_rows))
    return files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Rebuild the RadEval-MF annotation inputs and the final table from "
            "the text-free release and a local RadEval CSV."
        )
    )
    parser.add_argument(
        "--radeval-csv",
        type=Path,
        required=True,
        help="Path to reader_study_final_with_annotationsv3.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Directory to write the rebuilt package to",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacing files that already exist in --output-dir",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        files = rebuild(args.radeval_csv)
    except (OSError, csv.Error, KeyError, ValueError, RebuildError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    output_dir = args.output_dir
    blocked = [name for name in files if (output_dir / name).exists()]
    if blocked and not args.overwrite:
        print(
            f"Error: {len(blocked)} files already exist in {output_dir}; "
            "use --overwrite to replace them",
            file=sys.stderr,
        )
        return 1

    for name, content in files.items():
        path = output_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"Wrote {len(files)} files to {output_dir}.")
    print(f"Final annotation table: {output_dir / FINAL_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
