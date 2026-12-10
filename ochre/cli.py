"""Command line: score a file of report pairs.

    ochre reports.csv --output results.csv

The input is a CSV, TSV, JSON or JSON Lines file with one report pair per row.
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from ochre import DEFAULT_MODEL, DEFAULT_WEIGHT


def read_pairs(path, reference_column, candidate_column):
    """The references and candidates of an input file, as two lists."""
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        table = pd.read_csv(path)
    elif suffix == ".tsv":
        table = pd.read_csv(path, sep="\t")
    elif suffix == ".jsonl":
        table = pd.read_json(path, lines=True)
    elif suffix == ".json":
        table = pd.read_json(path)
    else:
        raise ValueError(f"{path}: expected a .csv, .tsv, .json or .jsonl file")

    missing = [c for c in (reference_column, candidate_column) if c not in table]
    if missing:
        raise ValueError(
            f"{path}: no column {', '.join(repr(c) for c in missing)}; "
            f"found {', '.join(repr(c) for c in table.columns)}. "
            "Use --reference-column / --candidate-column."
        )
    pairs = table[[reference_column, candidate_column]]
    if pairs.isna().any().any():
        raise ValueError(f"{path}: {int(pairs.isna().any(axis=1).sum())} rows have an empty report")
    return (
        pairs[reference_column].astype(str).tolist(),
        pairs[candidate_column].astype(str).tolist(),
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ochre",
        description="Score candidate radiology reports against reference reports with OCHRE.",
    )
    parser.add_argument("input", help="CSV, TSV, JSON or JSON Lines file with one report pair per row")
    parser.add_argument("-o", "--output", required=True, help="CSV file to write the result table to")
    parser.add_argument("--reference-column", default="reference", help="column with the reference reports (default: reference)")
    parser.add_argument("--candidate-column", default="candidate", help="column with the candidate reports (default: candidate)")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"hub id or local path of a judge (default: {DEFAULT_MODEL})")
    parser.add_argument("--batch-size", type=int, default=8, help="report pairs per batch (default: 8)")
    parser.add_argument("--weight", type=float, default=DEFAULT_WEIGHT, help=f"abnormal-finding weight w of the score (default: {DEFAULT_WEIGHT})")
    parser.add_argument("--max-new-tokens", type=int, default=4096, help="longest analysis the judge may write (default: 4096)")
    parser.add_argument("--device", default=None, help="for example cuda, cuda:1 or cpu (default: cuda if available)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        references, candidates = read_pairs(args.input, args.reference_column, args.candidate_column)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    from ochre.judge import OCHRE  # loads torch; after the input is checked

    scorer = OCHRE(
        args.model,
        batch_size=args.batch_size,
        weight=args.weight,
        max_new_tokens=args.max_new_tokens,
        device=args.device,
    )
    results = scorer(references, candidates)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(output, index=False)

    scores = results["ochre_score"]
    print(f"OCHRE: {scores.mean():.4f} (std {scores.std(ddof=0):.4f}) over {len(results)} report pairs")
    unreadable = int((~results["parse_ok"]).sum())
    if unreadable:
        print(f"{unreadable} analyses did not follow the expected format; see the parse_* columns")
    print(f"Results written to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
