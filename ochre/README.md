# OCHRE: Score, Inference and Training

## Score

The judge counts the clinically significant errors of the candidate in six categories:

| | Error category |
|---|---|
| (a) | False report of a finding in the candidate |
| (b) | Missing a finding present in the reference |
| (c) | Misidentification of a finding's anatomic location or position |
| (d) | Misassessment of the severity of a finding |
| (e) | Mentioning a comparison that is not in the reference |
| (f) | Omitting a comparison detailing a change from a prior study |

It splits (a), (b) and the matched findings into normal and abnormal ones. The score is

```text
credit  = 2w · matched_abnormal + 2(1 − w) · matched_normal
penalty = a_abnormal + b_abnormal + c + d + e + f
score   = credit / (credit + penalty)
```

- `w = 0.75` weights abnormal over normal matched findings.
- A falsely reported or missed *normal* finding carries no penalty.
- The score is 0 when the judge states no matched finding.

The judge never sees `w`, so the same analyses can be scored again with another weight.

## Inference

### Python

```python
from ochre import OCHRE

scorer = OCHRE("lbuess/OCHRE-8B", batch_size=8)
results = scorer(references, candidates)
```

| Argument | Default | Meaning |
|---|---|---|
| `model_name` | `lbuess/OCHRE-8B` | Hub id or local path of a judge |
| `batch_size` | `8` | Report pairs per batch |
| `weight` | `0.75` | The weight `w` of the score |
| `max_new_tokens` | `4096` | Longest analysis the judge may write, in tokens |
| `device` | `cuda` if available | For example `cuda:1` or `cpu` |

Generation is greedy. Reports are read at full length; nothing is cut. An analysis that reaches `max_new_tokens` is incomplete: a warning names the rows, and raising the limit fixes it.

The judges were trained on report pairs of a few hundred words per report at most. Much longer reports are outside what was evaluated.

### Command line

```bash
ochre reports.csv --output results.csv
```

The input is a CSV, TSV, JSON or JSON Lines file with one report pair per row, in the columns `reference` and `candidate`.

### Results

Both return the same table, one row per report pair:

| Column | Content |
|---|---|
| `reference`, `candidate` | The two reports |
| `ochre_analysis` | The judge's analysis |
| `ochre_score` | The OCHRE score |
| `ochre_error_count` | The penalty of the score |
| `(a) …` to `(f) …`, `Total Significant Errors` | Clinically significant errors per category; (a) and (b) also as `… Normal` and `… Abnormal` |
| `Insignificant (a) …` to `(f) …`, `Total Insignificant Errors` | Clinically insignificant errors per category |
| `Matched Findings`, `… Normal`, `… Abnormal` | Findings both reports agree on |
| `parse_ok` and four more `parse_*` columns | Whether the analysis followed the expected format, and where it did not |

### Reproducibility

Generation is greedy, so scores are deterministic for a fixed judge, batch size, order of the report pairs, hardware and software versions. Changing the batch size or the order can change a small share of analyses, because shorter prompts in a batch are padded. Use `batch_size=1` for results that do not depend on batching.

### Dataset summary

```python
from ochre.summary import summarize

summarize(results)   # dict: mean and std of the score, share of error-free pairs per category,
                     # precision, recall and F1 over abnormal findings
```

## Training

The judges are Qwen3 models, fully fine-tuned with [Axolotl](https://github.com/axolotl-ai-cloud/axolotl). The training code is not part of this repository. The main settings, the same for all three judges unless noted:

| Setting | Value |
|---|---|
| Base model | `Qwen/Qwen3-8B`, `Qwen/Qwen3-4B`, `Qwen/Qwen3-1.7B` |
| Optimizer | AdamW (`adamw_torch_fused`) |
| Learning rate | 2e-5, cosine schedule, 5% warm-up |
| Weight decay | 0.1 |
| Micro batch size | 8 (OCHRE-1.7B: 16) |
| Effective batch size | 2,048 |
| Epochs | up to 10 |
| Sequence length | 2,048 tokens |
| Precision | bf16 |
| Released checkpoint | lowest validation loss, evaluated every 25 steps |
