<div align="center">

# OCHRE: Calibrating the Weight of Normal and Abnormal Findings in Radiology Report Evaluation

**Lukas Buess, Tri-Thien Nguyen, Hannah Marie Schuster, Paula Andrea Perez-Toro, Tomas Arias-Vergara, Andreas Maier**

<!-- TODO: add the venue and link the badge to the paper once it is on arXiv. -->

[![Paper](https://img.shields.io/badge/Paper-coming%20soon-b31b1b)](#citation)
[![Model](https://img.shields.io/badge/🤗%20Model-lbuess%2FOCHRE--8B-yellow)](https://huggingface.co/lbuess/OCHRE-8B)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

</div>

OCHRE (**O**pen-weight, **C**alibrated, **H**uman-aligned **R**eport **E**valuation) scores a **candidate** radiology report against a **reference** report, weighing **normal and abnormal findings** differently. A fine-tuned Qwen3 model (the *judge*) reads both reports and writes an analysis: the errors of the candidate in six categories and the findings both reports agree on, each split into normal and abnormal. OCHRE then combines these counts into one score in [0, 1].

## Highlights

- **Normal vs. abnormal**: false, missed and matched findings are split into *normal* and *abnormal* ones. Errors concerning normal findings are not counted, and matched abnormal findings weigh more than matched normal ones.
- **Interpretable**: every score comes with the judge's written analysis.
- **Three sizes**: 8B, 4B and 1.7B judges for different GPU budgets.
- **RadEval-MF**: radiologist annotations of matched findings on RadEval, in [`annotation_app/`](annotation_app/).

## Contents

- [Installation](#installation)
- [Quick Start](#quick-start)
- [Judges](#judges)
- [Details](#details)
- [RadEval-MF](#radeval-mf)
- [Citation](#citation)

## Installation

```bash
pip install git+https://github.com/lbuess/OCHRE.git
```

## Quick Start

```python
from ochre import OCHRE

scorer = OCHRE("lbuess/OCHRE-8B")
results = scorer(
    references=["Small right pleural effusion. No pneumothorax. Heart size is normal."],
    candidates=["No pleural effusion. No pneumothorax. Heart size is normal."],
)                                      # pandas DataFrame, one row per report pair

print(results["ochre_score"])          # OCHRE score in [0, 1]
print(results["ochre_analysis"][0])    # the judge's written analysis
```

A runnable script is in [examples/run_ochre.py](examples/run_ochre.py).

## Judges

| Judge | Base model |
|---|---|
| [`lbuess/OCHRE-8B`](https://huggingface.co/lbuess/OCHRE-8B) (default) | Qwen3-8B |
| [`lbuess/OCHRE-4B`](https://huggingface.co/lbuess/OCHRE-4B) | Qwen3-4B |
| [`lbuess/OCHRE-1.7B`](https://huggingface.co/lbuess/OCHRE-1.7B) | Qwen3-1.7B |

**OCHRE-8B is the official version** and the one the paper refers to.

## Details

[ochre/README.md](ochre/README.md) covers the details:

- **Score**: the error categories and the scoring formula
- **Inference**: the arguments of `OCHRE`, the command line, the result columns and reproducibility
- **Training**: the settings the judges were trained with

## RadEval-MF

RadEval-MF holds matched-finding annotations by two radiologists on 208 report pairs of the [RadEval Expert Dataset](https://huggingface.co/datasets/IAMJB/RadEvalExpertDataset). The annotations are published as character offsets; the reports themselves are downloaded from RadEval. See [annotation_app/README.md](annotation_app/README.md) for the data, the annotation tools and the guidelines.

## Citation

The OCHRE paper is coming soon.

<!-- TODO: add the OCHRE citation. -->

If you use RadEval-MF, please also cite RadEval (see [annotation_app/README.md](annotation_app/README.md#citation)).

## License

The code is released under the [MIT License](LICENSE). The judges are released under Apache-2.0, the license of Qwen3; see the model cards.

**Research use only. Not for clinical use.**

## Acknowledgements

OCHRE builds on [GREEN](https://aclanthology.org/2024.findings-emnlp.21/): `ochre/` is derived from the [GREEN code](https://github.com/Stanford-AIMI/GREEN). The judges are [Qwen3](https://huggingface.co/Qwen) models fine-tuned with [Axolotl](https://github.com/axolotl-ai-cloud/axolotl). RadEval-MF annotates the [RadEval](https://aclanthology.org/2025.emnlp-demos.40/) Expert Dataset. We thank the authors for making their code, models and data available.
