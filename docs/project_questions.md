# Five Formal Questions

Current executed status: 24 October 2026. Wording, IDs and dataset-year bounds remain fixed. Domain relationships, not document links, count as graph hops.

| ID | Question | Phase / path | Saved before / after rows |
| --- | --- | --- | --- |
| Q1 | Which actors, directors and writers are recorded for Dune: Part One (2021) in the Task 1 baseline? | Task 1; Person -> Movie | 15 / 15 |
| Q2 | Which people participate in both Dune: Part One (2021) and Dune: Part Two (2024), with what roles in each? | Task 1; Movie <- Person -> Movie | 15 / 15 |
| Q3 | Which directors worked with Javier Bardem through films dated 2020-2025, and which films connect them? | Task 1; Actor -> Movie <- Director | 9 / 9 |
| Q4 | Which films dated 2020-2025 and directed by Denis Villeneuve are supported by selected texts as adaptations of literary novels, and which novels? | Task 2; Director -> Movie -> Work; mixed sources | 0 / 2 |
| Q5 | Which different films dated 2020-2025 adapt Frank Herbert's Dune, with which principal cast and crew? | Task 2; Movie -> Work <- Movie, joined to staff | 0 / 1 |

## Stable anchors and identity

- Dune: Part One: tt1160419, year 2021.
- Dune: Part Two: tt15239678, year 2024.
- Javier Bardem: nm0000849.
- Denis Villeneuve: nm0898288.
- Frank Herbert's Dune: work:frank-herbert:dune, a persisted local literary-work ID, not an external authority ID.

Movie/person IMDb IDs are preserved. Novel identity uses author, title, type and scoped source context. A shared spelling alone does not merge works. The second Dune film is linked to Dune, not Dune Messiah, on its own saved evidence.

## Verification and interpretation

Q1 returns 15 person-role rows for 14 people. Categories actor/actress/director/writer are IMDb principal-credit categories; writer does not necessarily mean screenwriter.

Q2 returns 15 shared people, retaining role sets separately for each film. It does not claim full end-credit overlap.

Q3 returns 9 director-film combinations over 8 films and 8 directors. Every result requires an acting credit and a director credit on the same movie, with dataset year 2020-2025.

Q4 returns Dune: Part One and Dune: Part Two, both linked to Dune by Frank Herbert. Director/year facts come from IMDb; adaptation facts come from saved source text and accepted evidence.

Q5 returns one unordered film pair, the two Dune films. Their saved principal staff lists have 25 and 23 person-role entries. Common personnel are not adaptation evidence: each film independently links to the same Work.

Before-expansion Q4/Q5 are unsupported because the baseline has no literary-adaptation facts; empty answers are not negative real-world claims.

Q1-Q3 match independent source CSV joins and their original saved results. Q4 matches the original director CSV joined with accepted development evidence. Q5's shared Work pair and staff were checked against evidence and original principal-credit CSVs.

## Runnable files and evidence

Use queries/q1_dune_cast_and_crew.cypher, q2_dune_shared_people.cypher, q3_javier_bardem_directors.cypher, q4_villeneuve_literary_adaptations.cypher and q5_dune_shared_novel.cypher. The .planned files are dated design artifacts, not the execution entry point.

All before/after CSV and JSON answers: outputs/task2/enrichment/execution/before and after.
Comparison/checks: outputs/task2/enrichment/execution/comparison.json.
Mixed-source traces: outputs/task2/enrichment/execution/q4_evidence_trace.json.
Original Task 1 source joins: outputs/task1/questions/source_csv_question_checks.json.

Reproduce using scripts/run_graph_comparison.py with the intended database and a distinct output directory for a new run. Preserve a genuine unexpanded before-state.

## Development versus evaluation

Question-design Dune excerpts are development examples, not final evaluation passages. The 30 final passages come from 10 other film articles. Frozen methods and predictions were scored against human-checked references without tuning on those labels. New graph edges come only from the accepted development archive. Corpus and sample scope still need teacher agreement.
