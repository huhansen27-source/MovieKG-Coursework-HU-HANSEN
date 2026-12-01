# Completed Human-Checked Evaluation and Error Analysis

Date: 24 October 2026. Reviewer: HANSEN HU.
Human reference annotations: 30/30 passages approved. Task 1 source-versus-saved-graph review: 30/30 facts approved separately.
Teacher confirmation of corpus size, sample and submission scope remains pending. Graph enrichment and Q4-Q5 before/after execution are complete; see graph_enrichment_results.md.

## Annotation process and limits

The reviewer read every full held-out paragraph in chat and supplied entity mentions, identities, relations and explicit empty-set decisions. ChatGPT/Codex helped explain the frozen guidelines, identify omissions, normalize exact spans and serialize offsets. Corrections were presented for human confirmation before approval. This is AI-assisted, human-checked reference annotation, not independent double annotation or an inter-annotator-agreement study. Exact assistant backend version was not available in the session.

No frozen evaluation predictions were displayed to the reviewer or copied into reference labels. The method code, development registry, dataset, prediction artifacts and scoring policy remained frozen. Source text and prior same-article context supported identities; unresolved film identities were preserved. New human reference Work IDs were used only in gold, not added to the frozen model registry.

The final per-passage decisions and their timestamps appear in [evaluation_gold.jsonl](../data/annotations/evaluation_gold.jsonl). Original preparatory chat records were retained in the working archive. Prior gold versions are retained under data/annotations/history. Each completed scoring run snapshots the exact gold and matching details under outputs/task2/evaluation/scoring_runs.

Reference: 102 mentions (83 Movie, 19 Work), 78 with resolved canonical IDs and 24 unresolved. There are 15 positive text relations, of which 13 have resolved endpoints; 2 remain excluded from grounded relation scoring because an older film's identity is unresolved. These reference-coverage exclusions differ from the per-prediction matching exclusions, which happen to be zero for both methods. The sample is purposive, from one publisher, and contains only 10 held-out film articles; paragraphs from an article are not statistically independent.

## Actual results

Entity extraction uses exact type and character-span matches. Primary relation scores additionally require correct canonical endpoint IDs and direction.

| Method | Entity TP / FP / FN | Entity P | Entity R | Entity F1 | Grounded relation TP / FP / FN | Grounded relation F1 |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| Baseline | 16 / 5 / 86 | 76.19% | 15.69% | 26.02% | 0 / 0 / 13 | 0.00% |
| Expanded cues | 17 / 10 / 85 | 62.96% | 16.67% | 26.36% | 0 / 0 / 13 | 0.00% |

Grounded relation precision and recall are also 0.00% under the predeclared zero-denominator policy. Neither method asserted any fully grounded held-out relation. This is a coverage failure, not evidence that the source texts contain no adaptations.

| Method | Text-relation TP / FP / FN | Text P | Text R | Text F1 | Correct entity matches / checked | Unresolved predictions |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| Baseline | 5 / 2 / 10 | 71.43% | 33.33% | 45.45% | 8 / 21 | 13 |
| Expanded cues | 5 / 3 / 10 | 62.50% | 33.33% | 43.48% | 8 / 27 | 19 |

Text-relation scores are a diagnostic without canonical IDs, not a replacement for grounded relation scores.
Matching accuracy over all checked predicted mentions is 38.10% versus 29.63%. Both methods resolve 8 correct and 0 incorrect identities; resolved-only accuracy is 100% over just 8 mentions and must not be presented as overall matching success.

The change increases entity recall slightly and entity F1 by about 0.34 percentage points, but lowers entity precision, text-relation F1 and all-checked matching accuracy. It does not improve grounded relation extraction. No broad improvement or statistically meaningful gain is established by this small sample.

## Source-traceable representative errors

- Passage 1, Persuasion lead: both methods miss the Movie mentions It and The film. Cue-local extraction is not a full-passage mention recognizer. Missing repeated references lowers entity recall.
- Passage 3, Persuasion production: both methods predict a spurious Movie span it and overextend the Work span through , with Netflix set to distribute. The strict gold ends at by Jane Austen. This produces exact-span false positives and false negatives and can prevent a relation from matching even when adaptation vocabulary is detected.
- Passage 7, A Haunting in Venice lead: both methods miss the descriptive film phrase, installment description, pronoun and earlier-film mentions. A single detected title near a cue does not cover every entity reference required by the evaluation.
- Passage 19, The Call of the Wild lead: the relation sentence contains It, while the title and several other references occur elsewhere. Both methods miss the title, descriptive phrase and repeated film references under full-passage scoring.
- Passage 24, The Secret Garden production: both methods miss a new movie version and the book, expressed with adapt ... into. The expanded method's limited added cue list still does not cover every supported adaptation expression.
- Passage 27, The Witches development: the expanded method overextends Dahl's novel through the rest of the sentence. Gold retains the minimal novel mention and records the early proposed adaptation only as a note, without a positive adaptation of an identified released film.

The closed, development-only Work registry and conservative identity gates leave unseen evaluation works unresolved. That protects against unsupported merges but prevents grounded novel adaptation edges. Human gold Work identities were not fed back into matching to improve these scores.

## Effects on the graph and answers

Neither held-out run automatically accepts a grounded adaptation fact, so these predictions alone would add no accepted BASED_ON edge and would not enable Q4/Q5. Development evidence may still support a separately checked graph-enrichment demonstration; evaluation outputs must remain unchanged. The graph application step is separately complete using eight accepted development facts; see graph_enrichment_results.md. This does not change the held-out predictions or scores.

Retain the measured comparison. Any later method revision motivated by these errors requires a new independent evaluation set. Remaining external work: agree scope with the teacher, verify the public submission and complete the defense. Full-chain independent reconstruction is documented in clean_rebuild.md.

Authoritative numerical details: outputs/task2/evaluation/evaluation_report.json.

