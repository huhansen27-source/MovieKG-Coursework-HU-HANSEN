# Independent Evaluation

Current status: 30/30 paragraphs human approved and both frozen methods scored. Teacher scope confirmation remains pending.

## Dataset and independence

The corpus covers 25 films: 15 development films and 10 held-out films. The latter contribute 30 complete paragraphs selected structurally from lead, plot and production sections (with documented fallbacks). Film/article/text identities are disjoint between groups. Method code, development registry and scoring definitions were frozen before held-out collection.

This is a purposive single-publisher sample, not a random film-domain benchmark. Paragraphs from the same article are not independent samples. The teacher must agree the scale and submission scope.

## Actual human process

HANSEN HU read each full passage in chat, supplied mentions, identities, relations and explicit empty-set decisions, and confirmed proposed corrections. AI assisted instructions, completeness checks, spans and serialization. The resulting references are human checked with AI assistance, not independent double annotation. No frozen prediction was shown or used to create the labels. See ai_usage.md and completed_evaluation_and_error_analysis.md.

All 30 annotations and timestamps are in data/annotations/evaluation_gold.jsonl. Previous gold versions are retained under data/annotations/history. Preparatory chat records are retained in the working archive. The frozen annotation guidelines remain unchanged; guidance describes the procedure, not a claim that annotation is still pending.

## Results

| Method | Entity P | Entity R | Entity F1 | Grounded relation F1 | Text relation F1 | Correct / checked matches | Unresolved predictions |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| Baseline | 76.19% | 15.69% | 26.02% | 0% | 45.45% | 8 / 21 | 13 |
| Expanded cues | 62.96% | 16.67% | 26.36% | 0% | 43.48% | 8 / 27 | 19 |

There are 102 reference mentions, 78 with resolved IDs. Of 15 reference text relations, 13 have resolved endpoints; two are excluded from grounded scoring because an older movie identity is unresolved. Exact typed mention spans define entity matches. Grounded relations additionally require correct canonical endpoints and direction. Zero-denominator scores use the predeclared zero policy. Matching exclusions/denominators are reported explicitly.

Neither method accepts a grounded held-out adaptation. Expanded cues do not establish overall improvement. The analysis reports representative span/coreference/coverage errors and their effects on graph answers. Do not repair predictions before scoring.

## Authoritative evidence

- outputs/task2/evaluation/freeze.json, frozen_code/ and frozen_work_registry.jsonl.
- protocol.json and annotation_guidelines_frozen.md.
- dataset_lock.json and predictions_lock.json.
- predictions/runs/: unchanged raw candidates, decision files and adapted predictions.
- evaluation_report.json and evaluation_report.md: actual metrics and scope status.
- scoring_runs/: exact scored gold versions and per-mention matching decisions.
- data/annotations/evaluation_gold.jsonl: current human-checked references.
- docs/completed_evaluation_and_error_analysis.md: full interpretation.

## Re-score

From the project root, run python scripts/evaluate_extraction.py. It needs saved artifacts, no graph writes, new extraction or model calls. It verifies frozen hashes and snapshots the scored gold. If a reference correction is needed, record a new human-reviewed version and rescore both unchanged methods; do not use the test set for tuning.

Graph enrichment is separately complete using eight accepted DEVELOPMENT facts. It does not alter the above metrics or import held-out gold facts. Historical review ZIPs describe their creation checkpoint; use the submission index for current files.
