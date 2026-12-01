"""Reconstruct the reviewed coursework graph in a fresh Neo4j database and verify seven queries."""


import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone

from neo4j import GraphDatabase

from graph_io import ROOT, parser, password
from import_text_facts import assertion, counts
from integrate_expansion50 import credentials
from local_graph_network import install
from run_live_questions import CORPUS, FORMAL, collect, corpus_ids


SUPPLEMENT = ROOT / "outputs/submission_review/current_graph_supplement.json"
EXPECTED_VERIFICATION = ROOT / "outputs/handover_verification/20261129T193236150836Z/question_results.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canonical_rows(rows):
    """Serialize complete rows with sorted keys for exact comparison."""
    return json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def resolve_secret(args):
    """Read the database password from local settings or the interactive prompt."""
    if args.use_local_config and not os.getenv("NEO4J_PASSWORD"):
        try:
            user, secret = credentials()
            if user == args.user and secret:
                return secret
        except (OSError, ValueError, KeyError, SyntaxError):
            pass
    return password()


def apply_supplement(tx, supplement):
    """Merge the reviewed works and adaptation edges, including the withdrawn audit record."""
    nodes_created = 0
    rels_created = 0
    for w in supplement["works"]:
        c = tx.run(
            """
            MERGE (w:Work {work_id: $work_id})
            ON CREATE SET w.title = $title,
                          w.kind = $kind,
                          w.author = $author,
                          w.author_status = $author_status,
                          w.aliases = []
            """,
            **w,
        ).consume().counters
        nodes_created += c.nodes_created

    for rel in supplement["relations"]:
        assert rel["assertion_id"] == assertion(rel["movie_id"], rel["work_id"])
        c = tx.run(
            """
            MATCH (m:Movie {tconst: $movie_id}), (w:Work {work_id: $work_id})
            MERGE (m)-[r:BASED_ON]->(w)
            ON CREATE SET r.assertion_id = $assertion_id,
                          r.status = $status,
                          r.schema_version = '1.0.0',
                          r.evidence_id = $primary_evidence_id,
                          r.evidence_ids = $evidence_ids,
                          r.relation_type = $relation_type,
                          r.withdrawal_reason = $withdrawal_reason
            """,
            movie_id=rel["movie_id"],
            work_id=rel["work_id"],
            assertion_id=rel["assertion_id"],
            status=rel["status"],
            primary_evidence_id=rel["evidence_ids"][0],
            evidence_ids=rel["evidence_ids"],
            relation_type=rel["relation_type"],
            withdrawal_reason=rel["withdrawal_reason"],
        ).consume().counters
        rels_created += c.relationships_created
    return {"nodes_created": nodes_created, "relationships_created": rels_created}


def main():
    cli = parser(__doc__)
    cli.add_argument("--use-local-config", action="store_true", help="Try local .env / saved config before prompting.")
    cli.add_argument("--drop-after-pass", action="store_true", help="Drop the temporary verification database after passing.")
    args = cli.parse_args()

    install(args.uri)
    secret = resolve_secret(args)
    env = os.environ.copy()
    env["NEO4J_PASSWORD"] = secret

    started = datetime.now(timezone.utc)
    token = started.strftime("%Y%m%dT%H%M%SZ").lower() + "-" + uuid.uuid4().hex[:6]
    db = f"moviekg-v2-{token}"
    assert re.fullmatch(r"[a-z][a-z0-9-]+", db) and len(db) < 63

    parent = ROOT / "outputs/full_rebuild_v2"
    out = parent / token
    latest = parent / "latest_run.json"
    status = {
        "status": "running",
        "started_at_utc": started.isoformat(),
        "database": db,
        "run_directory": str(out.relative_to(ROOT)).replace("\\", "/"),
        "source_database": args.database,
        "original_database_preserved": True,
        "new_model_calls": 0,
        "external_data_downloads": 0,
        "steps": [],
    }

    def save():
        write_json(out / "rebuild_v2_report.json", status)
        write_json(latest, status)

    save()
    try:

        manifest = read_json(ROOT / "outputs/task1/baseline_manifest.json")
        for item in manifest["files"]:
            h = hashlib.sha256()
            with (ROOT / "outputs/task1" / item["file"]).open("rb") as f:
                for block in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(block)
            assert h.hexdigest() == item["sha256"], f"SHA-256 mismatch on {item['file']}"

        supplement = read_json(SUPPLEMENT)
        assert len(supplement["works"]) == 24 and len(supplement["relations"]) == 26


        with GraphDatabase.driver(args.uri, auth=(args.user, secret), telemetry_disabled=True, connection_timeout=10) as driver:
            driver.verify_connectivity()
            with driver.session(database=args.database) as s:
                status["original_counts_before"] = counts(s)
            with driver.session(database="system") as s:
                existing = {r["name"] for r in s.run("SHOW DATABASES YIELD name RETURN name")}
                assert db not in existing
                s.run(f"CREATE DATABASE `{db}` WAIT 30 SECONDS").consume()
            with driver.session(database=db) as s:
                total_nodes = s.run("MATCH (n) RETURN count(n) AS n").single()["n"]
                total_rels = s.run("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"]
                assert total_nodes == 0 and total_rels == 0
                write_json(
                    out / "empty_database_check.json",
                    {
                        "database": db,
                        "empty": True,
                        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
                        "total_nodes": 0,
                        "total_relationships": 0,
                    },
                )
        status["empty_database_verified"] = True
        save()


        print(f"RUN import_structured.py DATABASE {db}", flush=True)
        subprocess.run(
            [
                sys.executable,
                "-u",
                str(ROOT / "scripts/import_structured.py"),
                "--uri",
                args.uri,
                "--user",
                args.user,
                "--database",
                db,
                "--data-dir",
                str(ROOT / "outputs/task1"),
                "--report",
                str(out / "task1_import.json"),
            ],
            check=True,
            env=env,
            cwd=ROOT,
        )
        imported = read_json(out / "task1_import.json")
        baseline = manifest["counts"]
        assert imported["counts_before"] == {k: 0 for k in baseline}
        assert imported["counts_after"] == baseline
        status["steps"].append(
            {"script": "import_structured.py", "status": "passed", "completed_at_utc": datetime.now(timezone.utc).isoformat()}
        )
        save()


        print(f"RUN v2 supplement import & query verification DATABASE {db}", flush=True)
        with GraphDatabase.driver(args.uri, auth=(args.user, secret), telemetry_disabled=True, connection_timeout=10) as driver:
            with driver.session(database=db) as s:
                s.run("CREATE CONSTRAINT work_id_unique IF NOT EXISTS FOR (w:Work) REQUIRE w.work_id IS UNIQUE").consume()
                first_pass = s.execute_write(apply_supplement, supplement)
                second_pass = s.execute_write(apply_supplement, supplement)
                assert first_pass == {"nodes_created": 24, "relationships_created": 26}, first_pass
                assert second_pass == {"nodes_created": 0, "relationships_created": 0}, second_pass

                final_counts = counts(s)
                by_status = {
                    r["status"]: r["c"]
                    for r in s.run("MATCH ()-[r:BASED_ON]->() RETURN r.status AS status, count(r) AS c")
                }
                assert final_counts == {
                    "Movie": 123293,
                    "Person": 745175,
                    "PARTICIPATED_IN": 1538570,
                    "Work": 24,
                    "BASED_ON": 26,
                }
                assert by_status == {"accepted": 25, "withdrawn": 1}

                selected = {**FORMAL, **CORPUS}
                params = {"movie_ids": corpus_ids()}
                queries = [
                    (qid, fn, title, (ROOT / "queries" / fn).read_text(encoding="utf-8-sig"), params if qid in CORPUS else {})
                    for qid, (fn, title) in selected.items()
                ]
                answers = s.execute_read(collect, queries)
                write_json(out / "question_results.json", {"database": db, "questions": answers})


            with driver.session(database=args.database) as s:
                status["original_counts_after"] = counts(s)
            assert status["original_counts_before"] == status["original_counts_after"]

            if args.drop_after_pass:
                with driver.session(database="system") as s:
                    s.run(f"DROP DATABASE `{db}` IF EXISTS WAIT 30 SECONDS").consume()
                status["temporary_database_dropped_after_verification"] = True


        expected = read_json(EXPECTED_VERIFICATION)["questions"]
        for qid, exp in expected.items():
            assert answers[qid]["row_count"] == exp["row_count"], f"Row count mismatch on {qid}"
            assert canonical_rows(answers[qid]["rows"]) == canonical_rows(exp["rows"]), f"Content mismatch on {qid}"

        status["steps"].append(
            {
                "script": "apply_supplement_and_verify_7_queries",
                "status": "passed",
                "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            }
        )
        status.update(
            status="passed",
            completed_at_utc=datetime.now(timezone.utc).isoformat(),
            task1_import_started_empty=True,
            final_counts=final_counts,
            based_on_by_status=by_status,
            zero_growth_text_reimport=True,
            original_graph_counts_unchanged=True,
            query_row_counts={k: v["row_count"] for k, v in answers.items()},
            matches_handover_verification_exact=True,
        )
        save()
        print(f"FULL_V2_EMPTY_DATABASE_REBUILD_PASSED {db}", flush=True)
    except Exception as exc:
        status.update(
            status="failed_or_incomplete",
            error_type=type(exc).__name__,
            error=str(exc),
            recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        )
        save()
        raise


if __name__ == "__main__":
    main()
