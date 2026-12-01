# Movie Knowledge Graph: 50-Film Coursework Submission

HU HANSEN | English submission | 1 December 2026

Start with [START_HERE.md](START_HERE.md). This repository combines IMDb principal credits with reviewed adaptations extracted from English prose. The 50-film text roster is the scope of the extension, not the size of the structured graph.

- [Revised 50-film project plan](docs/MovieKG_50_Film_Project_Plan_HU_HANSEN.docx)
- [Task 1 report](docs/MovieKG_Task1_Report_HU_HANSEN.pdf) and [Task 2 report](docs/MovieKG_Task2_Report_HU_HANSEN.pdf)
- [Plan-to-deliverable checklist](SUBMISSION_CHECKLIST.md)
- [Data provenance and access](docs/data_access_and_quality.md) and [exact snapshot hashes](snapshot_manifest.json)

## Run the current web application

With Python 3.11+ and a populated local Neo4j instance:

```powershell
python -m pip install -r requirements-coursework.txt fastapi uvicorn
Copy-Item .env.example .env
# Set the Neo4j password privately in .env.
.\Start_MovieKG.cmd
```

Keep the launcher window open while using the frontend at http://127.0.0.1:8080/. The backend serves API docs at http://127.0.0.1:8000/docs. To run a one-time startup and solver check, use `.\Start_MovieKG.cmd --check`. The fixed benchmark questions can also be run from the terminal with `.\Run_Live_Questions.cmd --corpus`.

## Rebuild the latest graph and replay the held-out scoring

The six exact IMDb-derived CSVs are not committed. Place authorized copies as listed in [snapshot_manifest.json](snapshot_manifest.json). A new upstream download is not a substitute for the pinned snapshots. The live graph rebuild uses the three baseline CSVs under `outputs/task1`. The held-out scorer verifies the pinned `outputs/task1/movies_nodes.csv`; the original root CSVs support the independent source audit. Request the required files from the project owner as described in the data access notes.

Use a local Neo4j instance with multiple-database support. Copy the environment template and supply the password privately. Then:

```powershell
python scripts/rebuild_coursework_v2.py --use-local-config
python scripts/run_fresh_evaluation.py --gold data/annotations/expansion50/fresh_evaluation_20261109/fresh_evaluation_gold.jsonl
```

The rebuild creates an independent test database. The archived v2 run verifies 24 Work nodes, 25 accepted BASED_ON edges and one withdrawn record, with all seven query answers matching the saved result. Scoring replays the frozen predictions without calling a model. Archived results can be reviewed without a database or the six CSV files.

The [evidence index](docs/submission_index.md) identifies current results and earlier checkpoints. The [English slides and speaking notes](docs/presentation/README.md) accompany the reports.
