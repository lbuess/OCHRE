"""Score report pairs with OCHRE and print the judge's counts, score and analysis.

From the repository root:
    python examples/run_ochre.py
"""

import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repo root

from ochre import OCHRE, score_analysis
from ochre.scoring import ERROR_CATEGORIES
from ochre.summary import summarize

# --- edit these ------------------------------------------------------------
MODEL = "lbuess/OCHRE-8B"  # or lbuess/OCHRE-4B, lbuess/OCHRE-1.7B, or a local checkpoint dir

# (reference, candidate)
PAIRS = [
    # A missed abnormal finding.
    ("Small right pleural effusion. No pneumothorax. Heart size is normal.",
     "No pleural effusion. No pneumothorax. Heart size is normal."),
    # Same findings, different wording.
    ("Mild cardiomegaly. No focal consolidation.",
     "The cardiac silhouette is mildly enlarged. No focal consolidation."),
    # A falsely reported abnormal finding and a wrong severity.
    ("Mild pulmonary edema. No pleural effusion.",
     "Severe pulmonary edema. Left lower lobe pneumonia. No pleural effusion."),
]
BATCH_SIZE = 8
WEIGHT = 0.75  # abnormal-finding weight w of the score
# ---------------------------------------------------------------------------

references, candidates = (list(x) for x in zip(*PAIRS))

scorer = OCHRE(MODEL, batch_size=BATCH_SIZE, weight=WEIGHT)
results = scorer(references, candidates)  # pandas DataFrame, one row per pair

wrap = lambda text: textwrap.fill(text, width=100, subsequent_indent=" " * 14)
a, b = ERROR_CATEGORIES[:2]

print("=" * 100)
print(f"{len(PAIRS)} pairs with {MODEL}")
print("=" * 100)
for i, row in results.iterrows():
    errors = "  ".join(f"{category[1]}={row[category]}" for category in ERROR_CATEGORIES)
    print(f"\nPair {i + 1}")
    print(f"  reference : {wrap(row['reference'])}")
    print(f"  candidate : {wrap(row['candidate'])}")
    print(f"  errors    : {errors}   (clinically significant)")
    print(f"              a: normal={row[f'{a} Normal']} abnormal={row[f'{a} Abnormal']}   "
          f"b: normal={row[f'{b} Normal']} abnormal={row[f'{b} Abnormal']}")
    print(f"  matched   : normal={row['Matched Findings Normal']}  "
          f"abnormal={row['Matched Findings Abnormal']}")
    print(f"  score     : {row['ochre_score']:.4f}")

# --- the judge's written analysis --------------------------------------------
print("\n" + "=" * 100)
print("Analysis of pair 1")
print("=" * 100)
print(results["ochre_analysis"][0].strip())

# --- another weight: no model needed ------------------------------------------
print("\n" + "=" * 100)
print("Scores at another weight, computed from the same analyses")
print("=" * 100)
for i, analysis in enumerate(results["ochre_analysis"], 1):
    print(f"  Pair {i}: w={WEIGHT}: {score_analysis(analysis, WEIGHT):.4f}   "
          f"w=0.5: {score_analysis(analysis, 0.5):.4f}")

# --- dataset level -------------------------------------------------------------
summary = summarize(results)
print("\n" + "=" * 100)
print("Dataset summary")
print("=" * 100)
print(f"  mean score : {summary['mean']:.4f} (std {summary['std']:.4f}, n={summary['n']})")
print("  abnormal findings : " + "  ".join(f"{k}={v:.3f}" for k, v in summary["abnormal_findings"].items()))

results.to_csv("ochre_results.csv", index=False)
print("\nFull table written to ochre_results.csv")
