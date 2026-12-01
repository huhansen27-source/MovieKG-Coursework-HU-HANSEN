# Text Extraction and Entity Matching

Current implementation: rule extractor 1.0.2; frozen comparison and graph enrichment executed.

## Controlled comparison

The baseline detects based on; the changed method additionally detects adapted from, adapts and adaptation of. Both share object/sentence boundaries, movie title/year guards, novel registry, matching and negation/hypothesis/subject checks. The only controlled change is cue vocabulary.

The first five development snippets are short positive examples and contain no baseline cue. Their 0-versus-5 candidate counts are development behavior, not held-out accuracy. The expanded development corpus covers 15 films. Its changed-method run has 16 candidates: 8 accepted, 8 unresolved. Eight accepted facts were imported into the original graph as 7 Works and 8 BASED_ON edges.

## Source handling and identities

Raw records preserve document IDs, exact text, source revision, hash, passages and body links. Sentences never stitch separate source excerpts. Offsets are Python Unicode code points, start inclusive/end exclusive. Literal mentions, anaphors and article-metadata identities are distinguished; metadata-only names do not receive invented text offsets.

Movies must match existing IMDb tconst, article title and year. Explicit other-film subjects, ambiguous relative clauses and conflicting identities remain unresolved. Work identity uses title, author, novel type and scoped source identifiers; title spelling alone is insufficient. The original four-work registry and development-only 12-work expansion remain separate saved versions. Enola Holmes resolves to the specific first novel, not its series.

Negations, hypothetical proposals and unsupported target types do not become positive adaptation facts. Remakes, sequels and shared franchises do not establish BASED_ON without explicit source support.

## Archives and decisions

Each run retains raw candidates, accepted/rejected/unresolved CSVs, evidence, exact rules/code/input copies and execution metadata. accepted means automatic guards passed, not human approval.

The admitted development run is outputs/task2/development_expanded/runs/20261023T214715Z_e16c7667_improved. The checked import bundle is outputs/task2/enrichment/prepared. Two accepted Work spans extend into cast clauses; underlying passages support their registry identities. Raw records were not repaired. These caveats are recorded in the import manifest and result report.

The development run contains no rejected candidates and eight unresolved candidates. Evaluation does contain a rejected candidate. Empty category files retain headers; absence of a case is explained, not fabricated.

## Independent evaluation

Thirty held-out paragraphs from 10 other films were collected after method/registry/scoring freeze. Both uncorrected methods were archived before human reference checks. HANSEN HU reviewed every paragraph with AI-assisted span/scope clarification and explicit confirmation; no double-annotation claim is made.

Entity F1 is 26.02% baseline and 26.36% changed method; grounded relation F1 is zero for both. Text-relation F1 decreases from 45.45% to 43.48%. Unresolved predicted mentions are 13 versus 19. Read completed_evaluation_and_error_analysis.md for TP/FP/FN, identity coverage and source-traceable errors. No development success is presented as evaluation accuracy.

## Reproduction

Archive replay needs no database, model or external API call. scripts/import_text_facts.py verifies the admitted archive and prepared hashes without a graph write by default. scripts/run_graph_comparison.py performs the guarded import and query comparison on the chosen local database.

scripts/evaluate_extraction.py scores the unchanged frozen predictions and saved human gold. Do not rerun extraction, alter the registry or tune rules on held-out texts to improve these scores. A later method revision needs new independent evaluation data.
