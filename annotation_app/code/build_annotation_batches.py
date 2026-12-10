#!/usr/bin/env python3
"""Build or verify the six annotation batches derived from the RadEval CSV.

The original CSV row number is retained in every case ID. This makes the
annotation files directly traceable to the source row:

    julie_case_0001_prediction_1
    roger_case_0100_prediction_1

Use --verify-existing for a non-destructive reproducibility check. Writing
requires an explicit --output-dir and refuses to replace existing files unless
--overwrite is provided.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any


BATCH_PLAN = [
    ("Julie", 1, "batch_01_julie_prediction1.json"),
    ("Roger", 1, "batch_02_roger_prediction1.json"),
    ("Julie", 2, "batch_03_julie_prediction2.json"),
    ("Roger", 2, "batch_04_roger_prediction2.json"),
    ("Julie", 3, "batch_05_julie_prediction3.json"),
    ("Roger", 3, "batch_06_roger_prediction3.json"),
]

REQUIRED_COLUMNS = {
    "annotator",
    "ground_truth",
    "prediction1",
    "prediction2",
    "prediction3",
}


class BatchError(ValueError):
    """Raised when batches cannot be generated reproducibly."""


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def load_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames or [])
        if missing:
            raise BatchError(
                f"{csv_path}: missing columns: {', '.join(sorted(missing))}"
            )
        return list(reader)


def build_samples_for_group(
    rows: list[dict[str, str]],
    annotator_name: str,
    prediction_num: int,
) -> list[dict[str, Any]]:
    prediction_column = f"prediction{prediction_num}"
    samples: list[dict[str, Any]] = []

    for row_number, row in enumerate(rows, start=1):
        if clean(row.get("annotator")) != annotator_name:
            continue

        prediction = clean(row.get(prediction_column))
        if not prediction:
            continue

        ground_truth = clean(row.get("ground_truth"))
        if not ground_truth:
            raise BatchError(
                f"RadEval row {row_number} has an empty ground_truth value"
            )

        samples.append(
            {
                "id": (
                    f"{annotator_name.lower()}_case_{row_number:04d}"
                    f"_prediction_{prediction_num}"
                ),
                "data": {
                    "annotator": annotator_name,
                    "ground_truth": ground_truth,
                    "prediction": prediction,
                    "prediction_num": prediction_num,
                },
            }
        )

    return samples


def serialize(samples: list[dict[str, Any]]) -> bytes:
    text = json.dumps(samples, indent=4, ensure_ascii=False) + "\n"
    return text.encode("utf-8")


def build_all_batches(
    csv_path: Path,
) -> list[tuple[str, list[dict[str, Any]], bytes]]:
    rows = load_rows(csv_path)
    batches = []
    for annotator, prediction_num, filename in BATCH_PLAN:
        samples = build_samples_for_group(rows, annotator, prediction_num)
        batches.append((filename, samples, serialize(samples)))
    return batches


def verify_existing(
    batches: list[tuple[str, list[dict[str, Any]], bytes]],
    directory: Path,
) -> None:
    mismatches = []
    for filename, samples, expected_bytes in batches:
        path = directory / filename
        if not path.is_file():
            mismatches.append(f"{filename}: missing")
            continue
        if path.read_bytes() != expected_bytes:
            mismatches.append(f"{filename}: content differs")
            continue
        print(f"OK  {filename}: {len(samples)} cases")

    if mismatches:
        raise BatchError(
            "Batch verification failed:\n  - " + "\n  - ".join(mismatches)
        )


def write_batches(
    batches: list[tuple[str, list[dict[str, Any]], bytes]],
    directory: Path,
    overwrite: bool,
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    existing = [directory / filename for filename, _, _ in batches]
    blocked = [path for path in existing if path.exists() and not overwrite]
    if blocked:
        names = ", ".join(path.name for path in blocked)
        raise BatchError(
            f"Refusing to overwrite existing files: {names}. "
            "Use --overwrite only when replacement is intentional."
        )

    for filename, samples, content in batches:
        path = directory / filename
        path.write_bytes(content)
        print(f"Wrote {len(samples):3d} cases -> {path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create or verify the six deterministic RadEval JSON batches."
    )
    parser.add_argument(
        "--input-csv",
        type=Path,
        required=True,
        help="Path to reader_study_final_with_annotationsv3.csv",
    )
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument(
        "--output-dir",
        type=Path,
        help="Directory in which to create the six batch files",
    )
    destination.add_argument(
        "--verify-existing",
        type=Path,
        metavar="DIR",
        help="Regenerate in memory and compare with six existing batch files",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow --output-dir to replace existing files",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.overwrite and args.output_dir is None:
        print("Error: --overwrite is only valid with --output-dir", file=sys.stderr)
        return 2

    try:
        batches = build_all_batches(args.input_csv)
        if args.verify_existing is not None:
            verify_existing(batches, args.verify_existing)
            print("All six batch files are reproducible.")
        else:
            write_batches(batches, args.output_dir, args.overwrite)
    except (OSError, csv.Error, BatchError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
