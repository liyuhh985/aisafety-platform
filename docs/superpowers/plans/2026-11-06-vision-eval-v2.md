# Vision Evaluation V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a small, human-reviewed, reproducible visual evaluation benchmark that supports honest interview-level claims about binary hazard detection and eight major-category classification.

**Architecture:** Keep the existing v1 evaluation untouched as a pilot. Create a separate `ai-module/eval/vision/v2/` workspace with a frozen protocol, manifest, human-reviewable labels, a one-time frozen test split, and metric/report scripts. The v2 benchmark uses the same taxonomy and prompt for labeling and evaluation; it never treats the evaluated model as ground truth.

**Tech Stack:** Python 3.11+, standard-library `json`/`hashlib`/`statistics`, existing vision client only for pre-labeling, pytest for deterministic unit tests, Markdown for the final report.

## Global Constraints

- Do not modify or delete existing v1 artifacts under `ai-module/eval/vision/` except for an explicitly documented compatibility fix.
- V2 scope is **binary hazard detection** plus **eight major categories**; all 25 subcategories may appear, but subcategory metrics are reported only when `n >= 10`.
- Final labels are human-reviewed. AI pre-labeling is optional input and must never be labeled as ground truth.
- The evaluated model must not contribute final labels to its own benchmark.
- Labeling and evaluation must use the same taxonomy and task definition.
- `test` must be frozen before evaluation and must not be used to change prompts, thresholds, labels, or selection rules.
- Report recall, precision, false-positive rate, and accuracy separately; never describe test negative FPR as production FPR.
- The public dataset must be described as **public-scene benchmark**, not real-user production traffic.
- Every claim in the final interview text must map to a file, count, or metric in the v2 report.
- If a go/no-go condition fails, v2 remains a diagnostic experiment and must not be used as a core resume claim.

---

## Progress

- [x] Task 1: freeze the V2 protocol
- [x] Task 2: build the 100 positive + 100 negative manifest with unique hashes
- [x] Task 3: create the 200-row human review worksheet
- [x] Task 4/5/6 scaffolding: label validation, frozen-test validation, and metric tests are implemented
- [ ] Human review: fill `review_worksheet.csv`
- [ ] Finalize labels from the reviewed worksheet
- [ ] Freeze the 60-item test split
- [ ] Run the frozen evaluation once and write `REPORT.md`
- [ ] Write interview notes

## File Structure

### New workspace

- `ai-module/eval/vision/v2/PROTOCOL.md` — frozen task definition, sampling rules, label rules, split rules, metrics, limitations, and claim boundaries.
- `ai-module/eval/vision/v2/dataset_manifest.json` — selected files, labels, source paths, hashes, split assignment, and review status.
- `ai-module/eval/vision/v2/review_worksheet.csv` — human review queue generated from the manifest.
- `ai-module/eval/vision/v2/frozen_test_manifest.json` — immutable test split with file hashes and label hashes.
- `ai-module/eval/vision/v2/predictions/` — evaluated-model outputs, separate from labels and frozen test manifest.
- `ai-module/eval/vision/v2/REPORT.md` — final evidence report with metrics, confusion matrix, limitations, and interview-safe claims.
- `ai-module/eval/vision/v2/build_manifest.py` — select and validate candidate samples.
- `ai-module/eval/vision/v2/make_review_worksheet.py` — convert candidates into a human review CSV.
- `ai-module/eval/vision/v2/finalize_labels.py` — validate reviewed CSV and create final labels.
- `ai-module/eval/vision/v2/freeze_test.py` — create the frozen test split and hashes.
- `ai-module/eval/vision/v2/score_v2.py` — calculate binary and major-category metrics.
- `ai-module/eval/vision/v2/tests/test_manifest.py` — manifest and split invariants.
- `ai-module/eval/vision/v2/tests/test_metrics.py` — metric definitions and edge cases.
- `ai-module/eval/vision/v2/tests/test_freeze.py` — test immutability and hash checks.

### Existing files to inspect, not modify

- `ai-module/eval/vision/pool/` — source image pool.
- `ai-module/eval/vision/test_set_annotations.json` — v1 pilot labels; use only as historical evidence, not v2 ground truth.
- `ai-module/eval/vision/REPORT_FINAL.md` — v1 report; retain as pilot evidence.
- `ai-module/prompts.py` — current production prompt; v2 must copy or explicitly reference a frozen task definition.

---

## Task 1: Freeze the V2 protocol

**Files:**
- Create: `ai-module/eval/vision/v2/PROTOCOL.md`
- Read: `ai-module/eval/vision/ANNOTATION_RULES.md`
- Read: `ai-module/eval/vision/_taxonomy_final.json`
- Read: `ai-module/prompts.py`

**Interfaces:**
- Produces: exact task definition, label fields, inclusion/exclusion rules, and claim boundaries used by later tasks.

- [ ] **Step 1: Write protocol sections**

Add sections for purpose, evaluation units, data source, positive/negative definitions, inclusion/exclusion rules, human review, dev/test freeze, metrics, limitations, and interview-safe claims.

- [ ] **Step 2: State the primary evaluation objective verbatim**

Write:

> The primary objective is binary hazard detection and eight-major-category classification. Subcategory accuracy is diagnostic only when the number of positive samples for that subcategory is at least 10. The benchmark uses public-scene images and is not a production-distribution estimate.

- [ ] **Step 3: Define the target population**

Write these constraints:

```text
- Source: public news/news-like images from the existing pool.
- Scope: city safety hazards visible in a single image.
- Exclude: illustrations, screenshots, posters, advertisements, AI-generated images, repair-in-progress images, and images whose label depends only on overlay text.
- Positive: the image visibly contains the target hazard under the current taxonomy.
- Negative: a normal or unrelated scene with none of the target hazards.
- Ambiguous images are excluded rather than forced into a category.
```

- [ ] **Step 4: Define human review**

Write:

```text
Every image must have label_status=reviewed before entering the frozen test set.
AI pre-labels are allowed only as review aids and must not be copied into final labels without human confirmation.
Required fields: reviewer, review_time, has_hazard, major_category, subcategory, difficulty, text_in_image, notes.
```

- [ ] **Step 5: Define forbidden claims**

Write:

```text
Forbidden: production accuracy, real-user distribution, human-expert gold labels, all 25 subcategories statistically evaluated, 53.5% online false-positive rate.
Required: small public-scene benchmark, human-reviewed AI-assisted labels, diagnostic pilot, limited sample size.
```

## Task 2: Build candidate manifest

**Files:**
- Create: `ai-module/eval/vision/v2/build_manifest.py`
- Create: `ai-module/eval/vision/v2/dataset_manifest.json`
- Read: `ai-module/eval/vision/pool/`
- Read: `ai-module/eval/vision/test_set_annotations.json`

**Interfaces:**
- Consumes: source image paths and source-category metadata.
- Produces: `dataset_manifest.json` with `file`, `source_path`, `sha256`, `source_category`, `split`, and `label_status`.

- [ ] **Step 1: Write failing manifest tests**

Tests must verify unique hashes, no v1 test overlap, target counts, and eight major-category coverage.

- [ ] **Step 2: Run tests and verify failure**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_manifest.py -q
```

Expected: FAIL because v2 does not exist.

- [ ] **Step 3: Implement deterministic selection**

Use:

```python
TARGET_POS = 100
TARGET_NEG = 100
MIN_POS_PER_MAJOR = 10
SPLIT_RATIO = 0.30
RANDOM_SEED = 20261106
```

Exclude v1 test keys, duplicate SHA-256 hashes, unreadable images, and files below 20 KB.

- [ ] **Step 4: Fail loudly on insufficient data**

Raise:

```python
raise RuntimeError("v2 candidate pool is insufficient for the agreed scope")
```

Do not silently lower the target sample size.

- [ ] **Step 5: Write manifest fields**

Every item must contain `file`, `source_path`, `source_category`, `sha256`, `split`, and `label_status=pending_review`.

- [ ] **Step 6: Run manifest tests**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_manifest.py -q
```

Expected: PASS with exactly 200 candidates.

- [ ] **Step 7: Commit**

```powershell
git add ai-module/eval/vision/v2/build_manifest.py ai-module/eval/vision/v2/dataset_manifest.json ai-module/eval/vision/v2/tests/test_manifest.py
git commit -m "feat: add vision evaluation v2 manifest"
```

## Task 3: Create human review worksheet

**Files:**
- Create: `ai-module/eval/vision/v2/make_review_worksheet.py`
- Create: `ai-module/eval/vision/v2/review_worksheet.csv`
- Modify: `ai-module/eval/vision/v2/PROTOCOL.md`

**Interfaces:**
- Consumes: `dataset_manifest.json`.
- Produces: CSV columns `file`, `source_path`, `source_category`, `has_hazard`, `major_category`, `subcategory`, `difficulty`, `text_in_image`, `notes`, `label_status`.

- [ ] **Step 1: Write failing worksheet tests**

Tests must verify one row per manifest item, `pending_review` status, and no AI label in human label columns.

- [ ] **Step 2: Run tests and verify failure**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_manifest.py -q
```

Expected: FAIL because worksheet generator does not exist.

- [ ] **Step 3: Implement worksheet generator**

Generate one row per manifest item, leave all human label fields empty, set `label_status=pending_review`, and preserve source traceability.

- [ ] **Step 4: Run worksheet tests**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_manifest.py -q
```

Expected: PASS and CSV has 200 rows.

- [ ] **Step 5: Commit**

```powershell
git add ai-module/eval/vision/v2/make_review_worksheet.py ai-module/eval/vision/v2/review_worksheet.csv ai-module/eval/vision/v2/PROTOCOL.md ai-module/eval/vision/v2/tests/test_manifest.py
git commit -m "feat: add vision evaluation v2 review worksheet"
```

## Task 4: Finalize and validate human labels

**Files:**
- Create: `ai-module/eval/vision/v2/finalize_labels.py`
- Modify: `ai-module/eval/vision/v2/dataset_manifest.json`
- Create: `ai-module/eval/vision/v2/tests/test_labels.py`

**Interfaces:**
- Consumes: reviewed `review_worksheet.csv`.
- Produces: final manifest labels with `label_status=reviewed`, review metadata, and validation report.

- [ ] **Step 1: Write failing label tests**

Tests must cover positive major/subcategory requirements, negative empty subcategory, reviewer/review time, no pending records, and taxonomy membership.

- [ ] **Step 2: Run tests and verify failure**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_labels.py -q
```

Expected: FAIL because finalizer does not exist.

- [ ] **Step 3: Implement strict validation**

Reject rows when `label_status != reviewed`, a positive lacks major/subcategory, a negative has a subcategory, taxonomy membership fails, reviewer/time is missing, or SHA-256 changed.

- [ ] **Step 4: Write final label fields**

Write `has_hazard`, `major_category`, `subcategory`, `difficulty`, `text_in_image`, `reviewer`, `review_time`, and `label_status=reviewed`.

- [ ] **Step 5: Run tests**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_labels.py -q
```

Expected: PASS only when all records are valid.

- [ ] **Step 6: Commit**

```powershell
git add ai-module/eval/vision/v2/finalize_labels.py ai-module/eval/vision/v2/dataset_manifest.json ai-module/eval/vision/v2/tests/test_labels.py
git commit -m "feat: validate human-reviewed vision labels"
```

## Task 5: Freeze the test split

**Files:**
- Create: `ai-module/eval/vision/v2/freeze_test.py`
- Create: `ai-module/eval/vision/v2/frozen_test_manifest.json`
- Create: `ai-module/eval/vision/v2/tests/test_freeze.py`

**Interfaces:**
- Consumes: final reviewed manifest.
- Produces: immutable test manifest with file hashes, label hashes, split counts, and protocol version.

- [ ] **Step 1: Write failing freeze tests**

Verify 60 test items, 30 positive and 30 negative, no dev hash overlap, immutability after freeze, and protocol version recording.

- [ ] **Step 2: Run tests and verify failure**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_freeze.py -q
```

Expected: FAIL because no frozen manifest exists.

- [ ] **Step 3: Implement freeze operation**

Select exactly 60 reviewed items, require 30 positives and 30 negatives, require no SHA-256 overlap with dev, write file/label hashes, and record `frozen_at`, `protocol_version`, and `dataset_version`.

- [ ] **Step 4: Refuse overwrite**

Require `--force` before replacing an existing frozen manifest. Record the actual timestamp in `PROTOCOL.md`.

- [ ] **Step 5: Run freeze tests**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_freeze.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add ai-module/eval/vision/v2/freeze_test.py ai-module/eval/vision/v2/frozen_test_manifest.json ai-module/eval/vision/v2/PROTOCOL.md ai-module/eval/vision/v2/tests/test_freeze.py
git commit -m "chore: freeze vision evaluation v2 test split"
```

## Task 6: Implement v2 scoring contract

**Files:**
- Create: `ai-module/eval/vision/v2/score_v2.py`
- Create: `ai-module/eval/vision/v2/tests/test_metrics.py`
- Read: `ai-module/eval/vision/_taxonomy_final.json`

**Interfaces:**
- Consumes: `frozen_test_manifest.json` and `predictions/`.
- Produces: `metrics.json` with binary and major-category metrics, confusion matrix, per-major-category stats, confidence intervals, and limitation flags.

- [ ] **Step 1: Write failing metric tests**

Cover binary precision/recall/FPR/F1, major-category accuracy, subcategory suppression below 10 samples, and Wilson interval bounds.

- [ ] **Step 2: Run tests and verify failure**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_metrics.py -q
```

Expected: FAIL because scorer does not exist.

- [ ] **Step 3: Implement exact formulas**

Use:

```text
TP = positive gold and positive prediction
TN = negative gold and negative prediction
FP = negative gold and positive prediction
FN = positive gold and negative prediction
Recall = TP / (TP + FN)
Precision = TP / (TP + FP)
FPR = FP / (FP + TN)
F1 = 2 * Precision * Recall / (Precision + Recall)
Accuracy = (TP + TN) / (TP + TN + FP + FN)
```

- [ ] **Step 4: Reject incomplete predictions**

If any frozen test item lacks a valid prediction, write a failure report and exit nonzero. Do not silently drop failures.

- [ ] **Step 5: Run metric tests**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests/test_metrics.py -q
```

Expected: PASS on hand-calculated toy datasets.

- [ ] **Step 6: Commit**

```powershell
git add ai-module/eval/vision/v2/score_v2.py ai-module/eval/vision/v2/tests/test_metrics.py
git commit -m "feat: add vision evaluation v2 metrics"
```

## Task 7: Run frozen evaluation and write report

**Files:**
- Create: `ai-module/eval/vision/v2/predictions/`
- Create: `ai-module/eval/vision/v2/metrics.json`
- Create: `ai-module/eval/vision/v2/REPORT.md`

**Interfaces:**
- Consumes: frozen manifest, final labels, predictions.
- Produces: evidence report and approved interview claim set.

- [ ] **Step 1: Verify freeze checklist**

Check frozen manifest exists, all 60 test labels are reviewed, no test/dev hash overlap, protocol version is recorded, and no prompt/label changes happened after freeze.

- [ ] **Step 2: Generate predictions once**

Run the production prompt only against the frozen test set. Store one prediction file per image.

- [ ] **Step 3: Run scoring**

Run:

```powershell
py ai-module/eval/vision/v2/score_v2.py
```

Expected: `metrics.json` contains recall, precision, FPR, F1, major accuracy, per-major stats, confusion matrix, Wilson intervals, and limitation flags.

- [ ] **Step 4: Write report sections**

Include scope, data source, human review, freeze, binary metrics, major-category metrics, error analysis, limitations, and interview-safe summary.

- [ ] **Step 5: Add claim table**

Use columns `Claim | Evidence | Limitation`. Every row must point to a file and metric.

- [ ] **Step 6: Run full v2 test suite**

Run:

```powershell
py -m pytest ai-module/eval/vision/v2/tests -q
```

Expected: all tests pass.

- [ ] **Step 7: Commit**

```powershell
git add ai-module/eval/vision/v2/predictions ai-module/eval/vision/v2/metrics.json ai-module/eval/vision/v2/REPORT.md
git commit -m "feat: add frozen vision evaluation v2 report"
```

## Task 8: Prepare interview-safe wording

**Files:**
- Create: `ai-module/eval/vision/v2/INTERVIEW_NOTES.md`
- Read: `ai-module/eval/vision/v2/REPORT.md`
- Read: `ai-module/eval/vision/v2/metrics.json`

**Interfaces:**
- Consumes: final report and metric evidence.
- Produces: 60-second answer, three follow-up answers, and forbidden-claim list.

- [ ] **Step 1: Write 60-second answer**

Include source, final counts, human review status, binary/major scope, limitations, one finding, and one next step.

- [ ] **Step 2: Write follow-ups**

Answer why the test is small, why Kappa is not human-expert agreement, and why test negative FPR is not production FPR.

- [ ] **Step 3: Write forbidden claims**

Copy forbidden claims from `PROTOCOL.md` and add a one-line explanation for each.

- [ ] **Step 4: Run consistency check**

Run:

```powershell
Select-String -Path ai-module/eval/vision/v2/INTERVIEW_NOTES.md -Pattern '生产准确率|真实业务分布|人工专家|25 类全部|线上误报率'
```

Expected: matches only in the forbidden-claim section.

- [ ] **Step 5: Commit**

```powershell
git add ai-module/eval/vision/v2/INTERVIEW_NOTES.md
git commit -m "docs: add vision evaluation v2 interview notes"
```

---

## Go / No-Go Gate

V2 can be used as an interview claim only if all are true:

- [ ] At least 60 frozen test images exist; target is 30 positives and 30 negatives.
- [ ] Every test label has `label_status=reviewed`.
- [ ] The evaluated model did not provide final labels.
- [ ] Test images do not overlap with dev or v1 decision data.
- [ ] Labeling and evaluation use the same taxonomy and task definition.
- [ ] At least eight major categories are represented in the positive set.
- [ ] Subcategory metrics are suppressed when `n < 10`.
- [ ] The report distinguishes accuracy, recall, precision, and FPR.
- [ ] The report states public-scene and small-sample limitations.
- [ ] The 60-second answer does not claim production readiness.

If any item fails, keep v2 as a diagnostic experiment or continue improving the dataset.

---

## Self-Review

- Spec coverage: protocol, data selection, human review, label validation, frozen testing, metric definitions, reporting, and interview wording are covered.
- Placeholder scan: no `TBD`, `TODO`, or unspecified implementation steps.
- Type consistency: manifest, label, frozen-test, and metric field names are consistent.
- Scope check: full 25-subcategory statistical coverage and production-distribution estimates are intentionally deferred to a separate v3.
