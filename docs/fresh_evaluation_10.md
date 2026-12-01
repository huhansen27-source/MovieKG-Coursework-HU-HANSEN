# Independent evaluation on ten newly held-out films

HU HANSEN | 7 November 2026

**Current status (9 November 2026):** all 30 passages were approved by HU HANSEN and scored against the five frozen prediction sets. Ten original Qwen responses are retained. Archive hashes, text and evidence offsets, and equal passage coverage passed verification.

The submitted reference contains 22 exact entity mentions and 11 adaptation
relations. It was prepared from an AI draft and human-approved; the approved
entity and relation labels are identical to that draft. The results use held-out
texts and frozen predictions, but the reference was not independently
double-annotated or created entirely from scratch by a human.

| Method | Entity P / R / F1 (%) | Text relation P / R / F1 (%) | Grounded relation P / R / F1 (%) |
| --- | ---: | ---: | ---: |
| Baseline rules | 62.5 / 45.5 / 52.6 | 40.0 / 18.2 / 25.0 | 0.0 / 0.0 / 0.0 |
| Improved rules | 50.0 / 50.0 / 50.0 | 40.0 / 18.2 / 25.0 | 0.0 / 0.0 / 0.0 |
| Contextual rules | 63.2 / 54.5 / 58.5 | 100.0 / 45.5 / 62.5 | 0.0 / 0.0 / 0.0 |
| Local Qwen3.5-9B | 36.4 / 36.4 / 36.4 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 |
| Qwen with contextual screening | 36.4 / 36.4 / 36.4 | 0.0 / 0.0 / 0.0 | 0.0 / 0.0 / 0.0 |

## Error analysis

Contextual rules detected five of the eleven reference relations with no false
positives at the exact text span level. In all five cases the movie had an IMDb
ID, but the novel had no Work ID in the prediction. Across the five methods,
all 19 predicted relations had a movie ID and lacked a Work ID. None of the
seven reference Work IDs appeared in either frozen development registry.
For example, the contextual rules correctly selected the complete novel
mention in *It Ends with Us*. Qwen selected only the word “novel,” which
failed the exact endpoint span check as well as leaving the Work ID unresolved.

Raw Qwen returned four text relations, all false positives under the exact
span criterion. Contextual screening removed all four without changing the
entity predictions or recovering any reference relation. Both Qwen variants
therefore had relation F1 of zero, but for different reasons.

The latest uploaded reference was byte-identical to the scored reference
(SHA-256 `926330996aa92f276590491ed5836a9a9ea37786e17987ca2af6e4e97ddde301`).
See [per-prediction grounding diagnostics](../outputs/task2/expansion50/fresh_evaluation_10/scoring/926330996aa92f276590491ed5836a9a9ea37786e17987ca2af6e4e97ddde301/grounding_diagnostics.csv).
These findings suggest testing a separate source-backed resolver for unseen
novels. Develop it on development data and evaluate it on a new held-out
set; do not add these seven reference works to the frozen registries and
rescore this benchmark as if it were independent.

See [full metrics and identity matching counts](../outputs/task2/expansion50/fresh_evaluation_10/scoring/926330996aa92f276590491ed5836a9a9ea37786e17987ca2af6e4e97ddde301/metrics.json)
and the per-method matching files in the same run directory. The scoring run
does not overwrite the earlier evaluation or modify Neo4j.

This benchmark uses the ten newly reserved evaluation films in the approved 50-film roster. The original ten evaluated films are kept as historical evidence and are excluded from the fresh score. The development set, the earlier evaluation set and the fresh evaluation set are checked for overlap by movie ID, article and text hash.

Before any fresh passages were collected, the five methods, their development-only registries, IMDb snapshot, model digest, prompt, settings and scoring rules were frozen. The methods are baseline rules, improved rules, contextual rules, local Qwen3.5-9B, and Qwen with additional contextual-rule screening. The last method is a hybrid, not an independent second model run.

Passages come from fixed Wikipedia revisions. Three complete article paragraphs per film are selected by structural rules (lead, plot and production, with fixed fallback), not by whether they mention an adaptation. One page-title correction was logged after the original title returned a missing-page error. It retained the film's IMDb identity and did not change the methods, roster or paragraph-selection rules.

## Blind annotation

Open `outputs/task2/expansion50/fresh_evaluation_10/annotation/annotation_review.html`. The page shows the source text and film metadata, without predictions. Enter reviewer **HU HANSEN**, label actual Movie and novel Work mention spans, and add a directed BASED_ON relation only when the text supports that specific film-to-novel statement.

- For resolved movies, use IMDb tconst. For resolved novels, supply a stable Work ID, an identity source and the work title/author context. Uncertain identities may remain blank with a reason.
- Exclude poetry, nonfiction, remake-only chains and unconfirmed projects from the novel adaptation relation set. If no positive relation is present, explicitly mark that after checking the full passage.
- Approve each reviewed passage and export `fresh_evaluation_gold.jsonl`. The export can also be reloaded to resume annotation. Do not use the historical gold file for this set.

## Scoring

Run from the coursework root after the predictions are locked and all 30 reference passages have human approval:

```powershell
python scripts/run_fresh_evaluation.py --gold PATH_TO_FRESH_EVALUATION_GOLD.jsonl
```

The scorer reports micro Precision, Recall and F1 separately for exact typed entity mentions, text relations with exact endpoint spans, and grounded relations with canonical IDs. It also reports correct, incorrect and unresolved entity matching and counts reference relationships that have unresolved IDs. New novels may be outside the frozen development registry, so low grounded coverage must be interpreted separately from text relation detection.

Reference labels are not read during prediction. Raw outputs, validation decisions and checksums are retained. Evaluation outputs do not go into Neo4j. The purposive, single-publisher sample does not establish performance across the full movie graph. No scores are reported until the reference annotation is complete.
