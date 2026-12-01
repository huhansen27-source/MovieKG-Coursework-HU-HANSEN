# Coursework Evidence Index

HU HANSEN | 1 December 2026

| Area | Evidence |
| --- | --- |
| Plan and graph model | [Revised plan](MovieKG_50_Film_Project_Plan_HU_HANSEN.docx), [schema](schema.md), [schema contract](schema_contract.json), [five questions](project_questions.md) |
| Task 1 | [Report](MovieKG_Task1_Report_HU_HANSEN.pdf), [structured importer](../scripts/import_structured.py), [baseline manifest](../outputs/task1/baseline_manifest.json), [graph checks and exceptions](../outputs/task1/checks/), [recorded empty import](../outputs/task1/empty_database_import.json), [repeat import](../outputs/task1/reimport_verification.json) |
| Task 1 source review | [Q1–Q3 results and independent source joins](../outputs/task1/questions/), [30 human-reviewed facts](../outputs/task1/checks/manual_review_worksheet.csv), [review metadata](../outputs/task1/checks/manual_review_metadata.json) |
| Task 2 corpus and extraction | [Report](MovieKG_Task2_Report_HU_HANSEN.pdf), [50-film roster](../data/processed/corpus_manifest_50.csv), [attributed source records](../data/raw/), [extraction and matching](text_extraction_and_matching.md), [raw candidates and decisions](../outputs/task2/), [reviewed graph supplement](../outputs/submission_review/current_graph_supplement.json) |
| Q4 and Q5 | [Cypher](../queries/), [Q4 director coverage](../outputs/submission_evidence/q4_director_coverage.csv), [Q5 evidence for both films](../outputs/submission_evidence/q5_shared_work_evidence.csv), [formal before-and-after results](../outputs/submission_evidence/formal_before_after.csv), [all seven recorded results](../outputs/handover_verification/20261129T193236150836Z/question_results.json) |
| Independent evaluation | [Fresh evaluation report](fresh_evaluation_10.md), [approved 30-passage gold reference](../data/annotations/expansion50/fresh_evaluation_20261109/fresh_evaluation_gold.jsonl), [frozen protocol, raw outputs and scoring](../outputs/task2/expansion50/fresh_evaluation_10/), [historical 30-passage benchmark](../outputs/task2/evaluation/evaluation_report.md) |
| Rebuild and demonstration | [Setup](../README.md), [v2 runner](../scripts/rebuild_coursework_v2.py), [archived v2 run](../outputs/full_rebuild_v2/latest_run.json), [snapshot access and provenance](data_access_and_quality.md), [English slides and speaking notes](presentation/README.md) |

The 29 November v2 archive is the current graph reference. It records 24 Work nodes and 26 BASED_ON edges, of which 25 are accepted and one is withdrawn. The original October proposal, graph build and evaluation describe earlier checkpoints. The 30-film development split and 20-film evaluation roster belong to the revised plan. The historical and fresh held-out results cover 30 passages each and are reported separately.

The English submission includes the approved annotation records, signed decisions, current graph supplement and frozen evaluation artifacts. Localized preparatory chat transcripts and intermediate review imports remain in the working archive. The current reconstruction uses the reviewed supplement and saved input snapshots. See [AI disclosure](ai_usage.md) and the [submission checklist](../SUBMISSION_CHECKLIST.md).
