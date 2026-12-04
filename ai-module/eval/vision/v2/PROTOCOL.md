# Vision Evaluation V2 Protocol

> Status: draft for implementation. This protocol must be frozen before the v2 test set is created.

## 1. Purpose

Build a small, human-reviewed visual benchmark for the city-safety project.

Primary objective:

> The primary objective is binary hazard detection and eight-major-category classification. Subcategory accuracy is diagnostic only when the number of positive samples for that subcategory is at least 10. The benchmark uses public-scene images and is not a production-distribution estimate.

## 2. Non-goals

- This is not a real-user production-traffic estimate.
- This is not an academic gold-standard benchmark.
- This does not prove that all 25 subcategories have statistically reliable accuracy.
- This is not evidence of online false-positive rate.
- This does not authorize automatic formal work-order creation based on the vision model alone.

## 3. Evaluation units

For each image, record:

- `has_hazard`: whether a target hazard is visibly present;
- `major_category`: one of the eight major categories when `has_hazard=true`;
- `subcategory`: the taxonomy code when `has_hazard=true`;
- `difficulty`: `easy`, `medium`, or `hard`;
- `text_in_image`: whether text is materially present and relevant to the hazard decision; media watermarks, account logos, timestamps, and camera stamps do not count.
- `notes`: short reason for the decision;
- `reviewer`, `review_time`, and `label_status`.

## 4. Data source and target population

- Source: public news/news-like images from the existing image pool.
- Scope: one city safety hazard visible in the image.
- The dataset is a **public-scene benchmark**, not real-user production traffic.
- Prefer images not used by the v1 test set or the v1 dev/decision set.
- Exclude illustrations, screenshots, posters, advertisements, AI-generated images, repair-in-progress images, and images whose answer depends only on overlay text.
- Ambiguous images are excluded rather than forced into a class.

## 5. Positive and negative definitions

A positive image visibly contains one target hazard under the current taxonomy.

A negative image is a normal or unrelated scene that contains none of the target hazards.

Negative images must be reviewed by a human because v1 negative pools may contain duplicates or mislabeled samples.

## 6. Human review

Every image must have `label_status=reviewed` before entering the frozen test set.

AI pre-labels are allowed only as review aids. They must not be copied into final labels without human confirmation.

Required final fields:

```text
reviewer
review_time
has_hazard
major_category
subcategory
difficulty
text_in_image
notes
label_status=reviewed
```

## 7. Dev/test split and freeze

- Target total: 200 reviewed images: 100 positive and 100 negative.
- Target test: 60 images: 30 positive and 30 negative.
- Dev: the remaining 140 images, used for error analysis and prompt iteration.
- `test` must be frozen before model evaluation.
- After freeze, do not change labels, prompts, thresholds, or selection rules for the same evaluation run.
- Record file SHA-256 and label SHA-256 in the frozen manifest.

## 8. Metrics

Report separately:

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

Also report:

- major-category accuracy on positive samples;
- per-major-category counts and accuracy;
- confusion matrix;
- Wilson confidence intervals;
- subcategory metrics only when positive samples `n >= 10`.

## 9. Known limitations to state in every summary

- Public news images are not real-user traffic.
- The sample size is small and confidence intervals are wide.
- Human review is not equivalent to expert consensus.
- Some subcategories are underrepresented.
- The benchmark measures diagnostics, not production readiness.

## 10. Interview-safe claims

Allowed:

> I built a small public-scene, human-reviewed benchmark for binary hazard detection and eight-major-category classification. It is intended for diagnostic comparison, not production accuracy.

Forbidden:

- production accuracy;
- real-user distribution;
- human-expert gold labels;
- all 25 subcategories statistically evaluated;
- 53.5% online false-positive rate.

## 11. Freeze record

- Protocol version: `v2.0-draft`
- Frozen at: not yet frozen
- Dataset version: not yet frozen
