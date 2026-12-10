# RadEval-MF: Matched-Finding Annotations

RadEval-MF adds finding-level annotations to the
[RadEval Expert Dataset](https://huggingface.co/datasets/IAMJB/RadEvalExpertDataset).
For 208 pairs of reference and generated report, two radiologists marked every
finding that both reports share and labelled it `normal` or `abnormal`.

**In this directory**

- [Annotations](results/ochre_finding_annotations_offsets.csv): the matched findings as character spans with their labels
- Annotation tools: [Step 1, matching](step1_matching.html) and [Step 2, classification](step2_classification.html)
- Reader guidelines: [matching](guidelines/finding_matching_guidelines.md) and [classification](guidelines/finding_classification_guidelines.md)
- [Scripts](code/) to combine the annotations with RadEval and to export new ones
- [Data format](docs/DATA_FORMAT.md): columns, IDs and file formats

> **The reports are not included.** RadEval draws its reports from MIMIC-CXR,
> CheXpert-Plus and ReXGradient-160K, whose data use agreements do not permit
> sharing the report text. We therefore publish only our annotations, as
> character offsets into the reports. You download RadEval yourself, and one
> script puts the two together.

If you use RadEval-MF, cite both OCHRE and RadEval (see [Citation](#citation)).

## Quick Start

Requires Python 3.10 or newer, no extra packages.

```bash
# 1. Download the RadEval Expert Dataset
curl -L -O https://huggingface.co/datasets/IAMJB/RadEvalExpertDataset/resolve/main/reader_study_final_with_annotationsv3.csv

# 2. Combine it with the annotations
python3 code/rebuild_from_radeval.py \
  --radeval-csv reader_study_final_with_annotationsv3.csv \
  --output-dir radeval_mf_full
```

`radeval_mf_full/` then contains:

| File | Content |
|---|---|
| `results/ochre_finding_annotations.csv` | The dataset: one row per matched finding, with both reports, the matched phrases, their spans and the label |
| `results/annotations_reader_1.json`<br>`results/annotations_reader_2.json` | The same annotations in the format of the tools |
| `data/batch_*.json` | The reports in the format of the tools |

## The Annotations

RadEval has 208 rows with three generated reports each. The annotations cover
the first generated report of every row.

| Reader | Cases | Cases with matches | Matches | Normal | Abnormal |
|---|---:|---:|---:|---:|---:|
| Reader 1 | 99 | 82 | 181 | 96 | 85 |
| Reader 2 | 109 | 76 | 143 | 60 | 83 |
| **Total** | **208** | **158** | **324** | **156** | **168** |

Annotation had two steps:

1. **Matching:** mark the findings that both reports share
   ([guidelines](guidelines/finding_matching_guidelines.md)).
2. **Classification:** label each match as normal or abnormal
   ([guidelines](guidelines/finding_classification_guidelines.md)).

The reports are split into six batches for the tools, by RadEval's `annotator`
column and by generated report. Two of the six are annotated:

| Batch | RadEval rows | Generated report | Cases | Status |
|---|---|:---:|---:|---|
| `batch_01_julie_prediction1.json` | `Julie` | 1 | 99 | ✅ annotated by Reader 1 |
| `batch_02_roger_prediction1.json` | `Roger` | 1 | 109 | ✅ annotated by Reader 2 |
| `batch_03_julie_prediction2.json` | `Julie` | 2 | 99 | not annotated |
| `batch_04_roger_prediction2.json` | `Roger` | 2 | 109 | not annotated |
| `batch_05_julie_prediction3.json` | `Julie` | 3 | 99 | not annotated |
| `batch_06_roger_prediction3.json` | `Roger` | 3 | 109 | not annotated |

Columns, IDs and file formats are described in
[`docs/DATA_FORMAT.md`](docs/DATA_FORMAT.md).

## View the Annotations in the Tools

The tools are single HTML files that run locally in your browser; nothing is
uploaded. They need the files from `radeval_mf_full/` (see
[Quick Start](#quick-start)) on the same machine as the browser.

1. Open `step2_classification.html` in Chrome or Edge.
2. Click the three buttons in this order and select the file for your reader:

   | Button | Reader 1 | Reader 2 |
   |---|---|---|
   | **Load Dataset JSON** | `data/batch_01_julie_prediction1.json` | `data/batch_02_roger_prediction1.json` |
   | **Load Step 1 Annotations** | `results/annotations_reader_1.json` | `results/annotations_reader_2.json` |
   | **Import Step 2 Classifications** | the same file again | the same file again |

3. Pick a case from the list. The matched spans are highlighted in both
   reports, and each match is marked normal or abnormal.

## Make Your Own Annotations

The four batches without annotations (see [the table above](#the-annotations))
are a natural place to start.

1. **Match** in `step1_matching.html`: load a batch from `data/`, click
   **Set Autosave File**, then add matches (`M`) and select the corresponding
   text in both reports. Keys `1` to `9` switch between matches. Export when
   done.
2. **Classify** in `step2_classification.html`: load the same batch and your
   Step 1 file, set an autosave file, then label each match as normal (`N`) or
   abnormal (`A`). Export when done.
3. **Convert** the Step 2 file to the table format. Save your export in a
   folder named `reader_<number>` first: the script takes the reader name for
   the `finding_annotator` column from that folder, and stops if there is none.

   ```text
   reader_3/my_step2_export.json     ->  finding_annotator = reader_3
   my_step2_export.json              ->  error: cannot determine finding annotator
   ```

   ```bash
   python3 code/export_finding_annotations_to_csv.py \
     --radeval-csv reader_study_final_with_annotationsv3.csv \
     --output my_annotations.csv \
     reader_3/my_step2_export.json
   ```

   Several files can be passed at once, one folder per reader. Unlabelled
   matches are rejected unless you pass `--allow-incomplete`. Add
   `--offsets-output <file>` to also write the table without report text, in
   the format of the published annotations.

   The same rule applies to the rebuilt `results/annotations_reader_*.json`:
   to run them through this script, copy each into a `reader_<number>` folder.

To resume a session, load the dataset, import your latest export, and set the
autosave file again. Autosave needs Chrome or Edge; in Firefox and Safari only
the manual export works.

## Citation

Cite OCHRE (see the top-level README) and RadEval:

```bibtex
@inproceedings{xu-etal-2025-radeval,
    title = "{R}ad{E}val: A framework for radiology text evaluation",
    author = "Xu, Justin  and
      Zhang, Xi  and
      Abderezaei, Javid  and
      Bauml, Julie  and
      Boodoo, Roger  and
      Haghighi, Fatemeh  and
      Ganjizadeh, Ali  and
      Brattain, Eric  and
      Van Veen, Dave  and
      Meng, Zaiqiao  and
      Eyre, David W  and
      Delbrouck, Jean-Benoit",
    booktitle = "Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing: System Demonstrations",
    month = nov,
    year = "2025",
    address = "Suzhou, China",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2025.emnlp-demos.40/",
    doi = "10.18653/v1/2025.emnlp-demos.40",
    pages = "546--557",
}
```
