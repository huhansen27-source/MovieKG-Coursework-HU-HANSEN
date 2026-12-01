# Independent Evaluation Annotation Guidelines

Version 1.0.0. Freeze these instructions before held-out text collection.

## Human role and blinding

A human must read and annotate all 30 locked passages. The annotation packet shows source text, source revision, film identity and the frozen identity registry, but no machine predictions. Do not copy predictions into gold labels. Annotate every relevant mention and supported relation, including facts missed by either method. The five pilot documents and all development articles are excluded.

Each passage remains pending until the human supplies a reviewer name, actual UTC review timestamp and explicit approval. Empty arrays are not completed annotations. Confirm separately when a passage contains no eligible mentions or no positive adaptation relations. A second reviewer can inspect disagreements if available; no inter-annotator agreement is claimed without actual second annotations.

## Entity scope and exact spans

Label Movie for a film title or a clear film-reference phrase/pronoun. Label Work only for a particular literary novel, including clear novel-reference descriptions. Authors, actors, characters, poems, nonfiction books, plays, editions and an entire book series are not target entity types. An older film mentioned alongside the selected film can still be a Movie mention; do not assign it the main article's IMDb ID.

Annotate all eligible mentions in the complete passage, not only those near an extraction cue. Repeated occurrences have separate spans. Use the minimal full referential noun phrase, including title, year or author modifiers that identify the work; exclude trailing casting, screenplay, box-office or plot clauses. A named title is its displayed title text; a descriptive phrase can include the determiner and author qualifier. Include a pronoun only if a Movie or novel referent is clear. Do not label a character's pronoun as a Movie.

Offsets count Python Unicode code points, start inclusive/end exclusive. Copy exact text; never repair grammar, names or punctuation. The annotation page converts browser selection offsets to Unicode code points. Entity IDs are local within one passage and only connect annotations; canonical IDs identify real entities.

## Entity identity

Use IMDb tconst for films. The article's provided tconst is available for its main film only; another film needs its own identity or an explicit uncertain identity. The raw source collection checked the selected movie ID against its Wikipedia external links and the existing IMDb CSV.

For novels, reuse a frozen registry work_id only when source identifier, specific title, author and novel type identify that same work. For a novel absent from the frozen model registry, create one stable reference Work ID and record its identity source URL and author/type/title context. Reuse that reference ID only after identity is established. Do not merge by title alone or force an unseen work onto a known registry entry. A series-page redirect requires specific-book evidence and context; a series URL alone is not sufficient.

If identity cannot be resolved, leave canonical_id null and record the reason in identity_context or passage notes. The mention still counts for entity extraction. Such reference identities are explicitly excluded from matching accuracy and grounded-relation scoring; exclusion and coverage counts remain visible. Do not hide missing reference work by treating uncertain items as correct.

## Positive relations and negative cases

Add BASED_ON from a Movie mention to a Work mention only when the passage explicitly supports that this film adapts this novel. Any unambiguous expression can support gold, including expressions absent from both rule vocabularies. Preserve a supporting span and exact evidence text; the whole paragraph is permitted when needed for context.

Do not add positive relations for a denial, hypothetical proposal, shared character/franchise, sequel/prequel, or a mere remake statement. If a relative clause says the earlier remade film was based on a novel, do not transfer that claim to the new film. Annotate the actual supported subject if it is identifiable in the passage. Explicit novel mentions can remain entities even when the relation is negated. A paragraph without a positive relation can still contain Movie or Work entities.

## Scoring definitions

Entity Precision, Recall and F1 use exact document/type/span matches, with Movie and Work also reported separately. Primary relation metrics require BASED_ON direction, exact typed endpoint mentions and correct resolved canonical IDs. Text-relation metrics without identity IDs are a separate diagnostic, not a substitute for grounded relations.

Entity matching counts are per predicted mention: correct, incorrect-resolved and unresolved among all checkable predictions. False-positive resolved mentions count as incorrect. Reference mentions with unresolved identities are excluded from matching accuracy and counted separately. Total predicted unresolved mentions are reported even before correctness can be judged.

Completed micro scores use TP/(TP+FP), TP/(TP+FN) and 2TP/(2TP+FP+FN). A zero denominator uses 0.0 and its count is retained. Before all human annotation is complete, final metrics are null rather than zero. No accuracy is inferred from automatic acceptance counts.

## Saving and review

Export evaluation_gold.jsonl from the annotation page. Keep reviewer metadata truthful. Import the completed or partial file with scripts/import_evaluation_annotations.py, which validates exact text identity and preserves the previous annotation version. Then run scripts/evaluate_extraction.py. Partial annotation remains pending and does not produce final scores.

Machine raw candidates, accept/reject/unresolved decisions and entity/relation predictions are immutable. Correct gold labels in a new recorded annotation version; do not repair machine predictions before scoring. Do not tune rules, aliases, registry entries or thresholds using these held-out texts or scores. A later changed method needs a new independent held-out sample.
