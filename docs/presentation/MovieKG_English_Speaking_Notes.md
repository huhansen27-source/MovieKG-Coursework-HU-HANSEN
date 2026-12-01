# Movie Knowledge Graph — English Speaking Notes

HU HANSEN

## Slide 1

Hello everyone. My name is Hu Hansen. Today I will present my movie knowledge graph project. It connects movies, people, and novels. I use structured IMDb records and facts from text. The goal is to answer questions about film teams and literary adaptations, with evidence for each new fact.

*Evidence.* See START_HERE.md, the revised 50-film plan and the Task 1 and Task 2 reports.

## Slide 2

The project has five main questions. The first three ask about the people in Dune, people shared by two films, and collaborations between an actor and directors. The last two ask which films adapt novels, and which films share the same novel. These questions need connections between several entities.

*Evidence.* docs/project_questions.md and queries/q1 through q5. Years 2020–2025 for Q3–Q5; principal credits only.

## Slide 3

The graph has three node types: Person, Movie, and Work. A person participates in a movie, and a movie can be based on a literary work. Task 1 has about 123,000 movies and 745,000 people. The current text extension contains 24 literary works and 25 accepted adaptation links. It also retains one withdrawn link for audit.

*Evidence.* See outputs/task1/baseline_manifest.json and outputs/full_rebuild_v2/latest_run.json. The current graph includes 23 novels, one poem, and one withdrawn adaptation record.

## Slide 4

I first save the passage and its source. Rules look for phrases such as based on or adapted from. I match the film and the literary work using the title, year, author, and context. If an identity is uncertain, it stays unresolved. Each accepted link keeps its original evidence and source.

*Evidence.* See the frozen extraction protocol, the reviewed graph supplement, and the fresh evaluation report. The 25 accepted edges come from reviewed development evidence.

## Slide 5

This figure shows Q1 in the Task 1 report. The answer table lists principal actors, directors, and writers for Dune: Part One. The subgraph shows the film, the people, and their credit links. The table and graph display the same query evidence.

*Evidence.* Source: docs/images/task1_automated_q1_verifier.png, also shown in the Task 1 report. Q1 has 15 person-role rows across 14 people.

## Slide 6

Here is a live query example for the text extension. Dune: Part One and Dune: Part Two both connect to Frank Herbert's novel Dune. The director credits come from IMDb. The adaptation links come from saved text. The two films share one Work node, but each link has its own evidence. This is a mixed-source answer.

*Evidence.* Read-only query view is separate from original frontend. live_query_capture.json at 2026-10-27T20:59:20Z. Q4/Q5 run against live neo4j. Evidence traces: outputs/task2/enrichment/execution/q4_evidence_trace.json. Saved Wikipedia sources retain CC BY-SA attribution.

## Slide 7

I ran all five questions before and after expansion. The first three answers stayed the same. The fourth question changed from no rows to two films. The fifth found one pair of films sharing the same novel. No rows before expansion means the graph did not store the required knowledge. It does not mean the adaptations did not exist.

*Evidence.* See outputs/submission_evidence/formal_before_after.csv. All Q1–Q3 rows match. Q4 returned two rows and Q5 returned one supported pair.

## Slide 8

For the fresh evaluation, I used 30 passages from 10 held-out films. Contextual rules scored 62.5 percent F1 for text-level adaptation relations, compared with 25 percent for the baseline. Grounded relation F1 was zero. The predicted novel identifiers remained unresolved. Improving that matching step is the main follow-up.

*Evidence.* See docs/fresh_evaluation_10.md for all five methods, precision, recall and F1. The ten historical evaluation films are reported separately.

## Slide 9

The November rebuild started in a new empty Neo4j database and reproduced all seven archived query results. Running the text import again added no duplicates. The Task 1 quality audit still records a missing film title, a missing person name, and credit rows with absent source endpoints.

*Evidence.* See outputs/full_rebuild_v2/latest_run.json and outputs/task1/checks/data_quality_findings.md. The v2 archive reports an empty start, seven query matches, and zero growth on text reimport.

## Slide 10

This project shows how structured records and text facts can work together in one graph. The system supports useful queries and source tracing. The main next step is better entity matching, tested on new independent data. Thank you for listening. I am happy to answer your questions.

*Evidence.* Teacher scope approval, public submission and defense remain separate. New method tuning requires new independent test data; frozen evaluation unchanged.
