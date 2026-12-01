"""Read-only Neo4j queries, results export, and evidence subgraphs for MovieKG."""


import csv
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from neo4j import GraphDatabase


ROOT = Path(__file__).resolve().parents[1]


FORMAL_QUESTIONS: dict[str, tuple[str, str]] = {
    "q1": ("q1_dune_cast_and_crew.cypher", "Actors, directors and writers of Dune: Part One"),
    "q2": ("q2_dune_shared_people.cypher", "Shared cast and crew of the two Dune films"),
    "q3": ("q3_javier_bardem_directors.cypher", "Javier Bardem: directors and shared films"),
    "q4": ("q4_villeneuve_literary_adaptations.cypher", "Denis Villeneuve: literary adaptations"),
    "q5": ("q5_dune_shared_novel.cypher", "Films based on Dune and their principal credits"),
}


CORPUS_QUESTIONS: dict[str, tuple[str, str]] = {
    "q4_corpus": ("q4_corpus_literary_works.cypher", "50-film corpus: director, film and literary work"),
    "q5_corpus": ("q5_corpus_shared_literary_works.cypher", "50-film corpus: shared literary works and credits"),
}

ALL_QUESTIONS: dict[str, tuple[str, str]] = {**FORMAL_QUESTIONS, **CORPUS_QUESTIONS}


DYNAMIC_CYPHER_TEMPLATES: dict[str, str] = {

    "q1": """// Dynamic Q1: Principal actors, directors and writers of target movie ($movie_id)
MATCH (p:Person)-[r:PARTICIPATED_IN]->(m:Movie {tconst: $movie_id})
WHERE r.role IN ['actor', 'actress', 'director', 'writer']
RETURN m.tconst AS movie_id, m.title AS movie_title, m.year AS year,
       p.nconst AS person_id, p.name AS person_name, r.role AS role
ORDER BY role, person_id;""",

    "q2": """// Dynamic Q2: Shared cast and crew between target movie ($movie_id) and companion movie ($companion_id)
MATCH (m1:Movie {tconst: $movie_id})<-[r1:PARTICIPATED_IN]-(p:Person)
      -[r2:PARTICIPATED_IN]->(m2:Movie {tconst: $companion_id})
WITH m1, m2, p, r1.role AS role1, r2.role AS role2
ORDER BY role1, role2
RETURN p.nconst AS person_id, p.name AS person_name,
       m1.tconst AS first_movie_id, m1.title AS first_movie,
       collect(DISTINCT role1) AS first_movie_roles,
       m2.tconst AS second_movie_id, m2.title AS second_movie,
       collect(DISTINCT role2) AS second_movie_roles
ORDER BY person_id;""",

    "q3_recent": """// Dynamic Q3: Directors collaborating with selected actor ($actor_id) in 2020-2025
MATCH (actor:Person {nconst: $actor_id})-[acting:PARTICIPATED_IN]->(m:Movie)
      <-[directing:PARTICIPATED_IN]-(director:Person)
WHERE acting.role IN ['actor', 'actress'] AND directing.role = 'director'
      AND m.year >= 2020 AND m.year <= 2025 AND actor.nconst <> director.nconst
RETURN DISTINCT actor.nconst AS actor_id, actor.name AS actor_name,
       director.nconst AS director_id, director.name AS director_name,
       m.tconst AS movie_id, m.title AS movie_title, m.year AS year
ORDER BY year, movie_id, director_id;""",

    "q3_all": """// Dynamic Q3: Directors collaborating with selected actor ($actor_id) across graph
MATCH (actor:Person {nconst: $actor_id})-[acting:PARTICIPATED_IN]->(m:Movie)
      <-[directing:PARTICIPATED_IN]-(director:Person)
WHERE acting.role IN ['actor', 'actress'] AND directing.role = 'director'
      AND actor.nconst <> director.nconst
RETURN DISTINCT actor.nconst AS actor_id, actor.name AS actor_name,
       director.nconst AS director_id, director.name AS director_name,
       m.tconst AS movie_id, m.title AS movie_title, m.year AS year
ORDER BY coalesce(year, 0) DESC, movie_id, director_id
LIMIT 40;""",

    "q4": """// Dynamic Q4: Accepted literary adaptations directed by target movie's director(s)
MATCH (:Movie {tconst: $movie_id})<-[:PARTICIPATED_IN {role: 'director'}]-(director:Person)
MATCH (director)-[credit:PARTICIPATED_IN]->(m:Movie)-[adaptation:BASED_ON]->(w:Work)
WHERE credit.role = 'director' AND w.kind IN ['novel', 'poem']
      AND adaptation.status = 'accepted' AND adaptation.evidence_id IS NOT NULL
RETURN DISTINCT director.nconst AS director_id, director.name AS director_name,
       m.tconst AS movie_id, m.title AS movie_title, m.year AS year,
       w.work_id AS work_id, w.title AS work_title, w.kind AS work_kind,
       w.author AS author, adaptation.evidence_id AS evidence_id,
       coalesce(adaptation.relation_type, 'adaptation_of') AS relation_type
ORDER BY director_id, year, movie_id, work_id;""",

    "q5": """// Dynamic Q5: Other films sharing the same accepted literary Work as target movie ($movie_id)
MATCH (m1:Movie {tconst: $movie_id})-[a1:BASED_ON]->(w:Work)<-[a2:BASED_ON]-(m2:Movie)
WHERE m1.tconst <> m2.tconst AND w.kind IN ['novel', 'poem']
      AND a1.status = 'accepted' AND a2.status = 'accepted'
      AND a1.evidence_id IS NOT NULL AND a2.evidence_id IS NOT NULL
CALL (m1) {
  MATCH (p:Person)-[r:PARTICIPATED_IN]->(m1)
  WITH p, r ORDER BY p.nconst, r.role
  RETURN collect(DISTINCT {person_id: p.nconst, name: p.name, role: r.role}) AS first_movie_staff
}
CALL (m2) {
  MATCH (p:Person)-[r:PARTICIPATED_IN]->(m2)
  WITH p, r ORDER BY p.nconst, r.role
  RETURN collect(DISTINCT {person_id: p.nconst, name: p.name, role: r.role}) AS second_movie_staff
}
RETURN DISTINCT w.work_id AS work_id, w.title AS work_title, w.kind AS work_kind,
       w.author AS author,
       m1.tconst AS first_movie_id, m1.title AS first_movie,
       m2.tconst AS second_movie_id, m2.title AS second_movie,
       first_movie_staff, second_movie_staff,
       a1.evidence_id AS first_evidence_id, a2.evidence_id AS second_evidence_id,
       coalesce(a1.relation_type, 'adaptation_of') AS first_relation_type,
       coalesce(a2.relation_type, 'adaptation_of') AS second_relation_type
ORDER BY second_movie_id, work_id;""",
}


def load_local_env() -> dict[str, str]:
    """Read optional settings from the untracked project .env file."""
    env_path = ROOT / ".env"
    values: dict[str, str] = {}
    if env_path.is_file():
        for raw in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                values[key.strip()] = val.strip().strip('"').strip("'")
    return values


def resolve_neo4j_settings() -> tuple[str, str, str, str]:
    """Resolve connection settings from the environment, then .env, then local defaults."""
    local = load_local_env()
    uri = os.getenv("NEO4J_URI") or local.get("NEO4J_URI") or "bolt://127.0.0.1:7687"
    user = os.getenv("NEO4J_USER") or local.get("NEO4J_USER") or "neo4j"
    password = os.getenv("NEO4J_PASSWORD") or local.get("NEO4J_PASSWORD") or ""
    database = os.getenv("NEO4J_DATABASE") or local.get("NEO4J_DATABASE") or "neo4j"
    return uri, user, password, database


def load_corpus_movie_ids() -> list[str]:
    """Load exactly 50 unique IMDb film IDs from the coursework manifest."""
    manifest = ROOT / "data/processed/corpus_manifest_50.csv"
    with manifest.open(encoding="utf-8-sig", newline="") as stream:
        ids = [r.get("movie_id", "").strip() for r in csv.DictReader(stream)]
    if len(ids) != 50 or len(set(ids)) != 50 or not all(re.fullmatch(r"tt\d+", mid) for mid in ids):
        raise ValueError(f"Expected 50 distinct IMDb movie IDs in {manifest}")
    return ids


def build_question_subgraph(
    qid: str,
    rows: list[dict],
    fallback_context: dict | None = None,
) -> dict[str, list[dict]]:
    """Build an ECharts evidence subgraph from query rows using typed stable IDs."""


    nodes: dict[str, dict] = {}
    links: dict[str, dict] = {}


    def put_movie(tconst: str, title: str, year=None, primary: bool = False):
        nid = f"movie:{tconst}"
        label = f"{title} ({year})" if year else title
        if nid not in nodes:
            nodes[nid] = {
                "id": nid,
                "entityId": tconst,
                "name": label,
                "value": f"IMDb: {tconst}" + (f"\nYear: {year}" if year else ""),
                "category": 0,
                "symbolSize": 78 if primary else 58,
                "color": "#ff4757" if primary else "#ffa502",
            }


    def put_person(nconst: str, name: str, role_hint: str = "", highlight: bool = False):
        nid = f"person:{nconst}"
        if nid not in nodes:
            nodes[nid] = {
                "id": nid,
                "entityId": nconst,
                "name": name,
                "value": f"IMDb: {nconst}" + (f"\nRole: {role_hint}" if role_hint else ""),
                "category": 1,
                "symbolSize": 66 if highlight else 44,
                "color": "#00d2ff" if highlight else "#1e90ff",
            }
        elif role_hint and role_hint not in nodes[nid]["value"]:
            nodes[nid]["value"] += f", {role_hint}"


    def put_work(work_id: str, title: str, author: str = "", kind: str = "novel"):
        nid = f"work:{work_id}"
        if nid not in nodes:
            nodes[nid] = {
                "id": nid,
                "entityId": work_id,
                "name": f"📖 {title}",
                "value": f"Work ID: {work_id}\nKind: {kind}\nAuthor: {author or 'Anonymous'}",
                "category": 2,
                "symbolSize": 68,
                "color": "#2ed573",
            }


    def put_link(source: str, target: str, role_label: str, is_work_edge: bool = False):
        pair_key = f"{source}->{target}"
        if pair_key not in links:
            links[pair_key] = {
                "source": source,
                "target": target,
                "roles": [role_label] if role_label else [],
                "isWorkEdge": is_work_edge,
            }
        elif role_label and role_label not in links[pair_key]["roles"]:
            links[pair_key]["roles"].append(role_label)


    if qid == "q1":
        for r in rows:
            put_movie(r["movie_id"], r["movie_title"], r.get("year"), primary=True)
            put_person(r["person_id"], r["person_name"], r["role"])
            put_link(f"person:{r['person_id']}", f"movie:{r['movie_id']}", r["role"])

    elif qid == "q2":
        for r in rows:
            put_movie(r["first_movie_id"], r["first_movie"], primary=True)
            put_movie(r["second_movie_id"], r["second_movie"], primary=True)
            r1 = ", ".join(r["first_movie_roles"])
            r2 = ", ".join(r["second_movie_roles"])
            put_person(r["person_id"], r["person_name"], f"M1: {r1} | M2: {r2}")
            put_link(f"person:{r['person_id']}", f"movie:{r['first_movie_id']}", r1)
            put_link(f"person:{r['person_id']}", f"movie:{r['second_movie_id']}", r2)

    elif qid == "q3":
        for r in rows:
            put_person(r["actor_id"], r["actor_name"], "actor", highlight=True)
            put_movie(r["movie_id"], r["movie_title"], r.get("year"), primary=False)
            put_person(r["director_id"], r["director_name"], "director")
            put_link(f"person:{r['actor_id']}", f"movie:{r['movie_id']}", "actor")
            put_link(f"person:{r['director_id']}", f"movie:{r['movie_id']}", "director")

    elif qid in ("q4", "q4_corpus"):
        is_single_focus = qid == "q4"
        for r in rows:
            put_person(r["director_id"], r["director_name"], "director", highlight=is_single_focus)
            put_movie(r["movie_id"], r["movie_title"], r.get("year"), primary=is_single_focus)
            put_work(r["work_id"], r["work_title"], r.get("author", ""), r.get("work_kind", "novel"))
            put_link(f"person:{r['director_id']}", f"movie:{r['movie_id']}", "director")
            rel_type = r.get("relation_type") or "adaptation_of"
            put_link(f"movie:{r['movie_id']}", f"work:{r['work_id']}", f"BASED_ON ({rel_type})", is_work_edge=True)

    elif qid in ("q5", "q5_corpus"):
        for r in rows:
            put_work(r["work_id"], r["work_title"], r.get("author", ""), r.get("work_kind", "novel"))
            put_movie(r["first_movie_id"], r["first_movie"], primary=True)
            put_movie(r["second_movie_id"], r["second_movie"], primary=True)
            t1 = r.get("first_relation_type") or "adaptation_of"
            t2 = r.get("second_relation_type") or "adaptation_of"
            put_link(f"movie:{r['first_movie_id']}", f"work:{r['work_id']}", f"BASED_ON ({t1})", is_work_edge=True)
            put_link(f"movie:{r['second_movie_id']}", f"work:{r['work_id']}", f"BASED_ON ({t2})", is_work_edge=True)
            for p in r.get("first_movie_staff", []):
                put_person(p["person_id"], p["name"], p["role"])
                put_link(f"person:{p['person_id']}", f"movie:{r['first_movie_id']}", p["role"])
            for p in r.get("second_movie_staff", []):
                put_person(p["person_id"], p["name"], p["role"])
                put_link(f"person:{p['person_id']}", f"movie:{r['second_movie_id']}", p["role"])


    if not nodes and fallback_context:
        m = fallback_context.get("movie")
        if m:
            put_movie(m["tconst"], m["title"], m.get("year"), primary=True)
            for d in fallback_context.get("directors", []):
                put_person(d["nconst"], d["name"], "director", highlight=True)
                put_link(f"person:{d['nconst']}", f"movie:{m['tconst']}", "director")
            for w in fallback_context.get("works", []):
                put_work(w["work_id"], w["title"], w.get("author", ""), w.get("kind", "novel"))
                put_link(
                    f"movie:{m['tconst']}",
                    f"work:{w['work_id']}",
                    f"BASED_ON ({w.get('relation_type', 'adaptation_of')})",
                    is_work_edge=True,
                )

    formatted_links = [
        {
            "source": item["source"],
            "target": item["target"],
            "label": ", ".join(item["roles"]),
            "isWorkEdge": item["isWorkEdge"],
        }
        for item in links.values()
    ]
    return {"nodes": list(nodes.values()), "links": formatted_links}


def export_question_bundle(
    database: str,
    corpus: bool,
    answers: dict[str, dict],
    source_tag: str = "live_neo4j_api",
) -> str:
    """Write UTF-8 CSV and JSON results to a new UTC-stamped directory."""
    started = datetime.now(timezone.utc)
    out = ROOT / "outputs/live_questions" / started.strftime("%Y%m%dT%H%M%S%fZ")
    out.mkdir(parents=True, exist_ok=False)
    for qid, answer in answers.items():
        with (out / f"{qid}_results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=answer["columns"])
            writer.writeheader()
            for row in answer["rows"]:
                writer.writerow(
                    {
                        k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                        for k, v in row.items()
                    }
                )
    report = {
        "source": source_tag,
        "database": database,
        "run_at_utc": started.isoformat(),
        "corpus_size": 50 if corpus else None,
        "questions": {
            qid: {k: v for k, v in ans.items() if k not in ("cypher", "subgraph")}
            for qid, ans in answers.items()
        },
    }
    (out / "question_results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return str(out.relative_to(ROOT)).replace("\\", "/")


class MovieGraph:
    """Execute fixed and film-specific graph queries and explore entity neighborhoods."""

    def __init__(self, uri: str, user: str, password: str, database: str = "neo4j"):
        if not password:
            raise RuntimeError(
                "NEO4J_PASSWORD is not set. Configure it in environment variables or a local .env file."
            )
        self.database = database

        self.driver = GraphDatabase.driver(
            uri, auth=(user, password), telemetry_disabled=True, connection_timeout=5
        )

    def close(self):
        """Close the Neo4j driver and release its connections."""
        if self.driver:
            self.driver.close()

    def test_connection(self):
        """Check connectivity and report the number of Movie nodes."""
        query = "MATCH (m:Movie) RETURN count(m) AS movie_count"
        with self.driver.session(database=self.database) as session:
            record = session.run(query).single()
            if record:
                print(f"Connected to Neo4j ({self.database}): {record['movie_count']} Movie nodes.")


    def run_automated_questions(self, question_ids: list[str], export: bool = False) -> dict:
        """Execute the fixed Cypher files in read transactions and build evidence subgraphs."""
        needs_corpus = any(qid in CORPUS_QUESTIONS for qid in question_ids)
        params = {"movie_ids": load_corpus_movie_ids()} if needs_corpus else {}
        specs = []
        for qid in question_ids:
            filename, title = ALL_QUESTIONS[qid]
            cypher = (ROOT / "queries" / filename).read_text(encoding="utf-8-sig")
            specs.append((qid, filename, title, cypher, params if qid in CORPUS_QUESTIONS else {}))

        def _collect(tx):
            results = {}
            for qid, filename, title, cypher, qparams in specs:
                cursor = tx.run(cypher, **qparams)
                columns = list(cursor.keys())
                rows = cursor.data()
                results[qid] = {
                    "question_id": qid,
                    "title": title,
                    "query_file": f"queries/{filename}",
                    "cypher": cypher.strip(),
                    "columns": columns,
                    "row_count": len(rows),
                    "status": "ok" if rows else "no_results",
                    "rows": rows,
                    "subgraph": build_question_subgraph(qid, rows),
                }
            return results

        with self.driver.session(database=self.database) as session:
            answers = session.execute_read(_collect)

        export_dir = export_question_bundle(self.database, needs_corpus, answers) if export else None
        return {
            "mode": "benchmark",
            "database": self.database,
            "executed_at_utc": datetime.now(timezone.utc).isoformat(),
            "export_dir": export_dir,
            "questions": answers,
        }


    def solve_questions_for_movie(
        self,
        movie_id: str,
        companion_id: str | None = None,
        actor_id: str | None = None,
        export: bool = False,
    ) -> dict | None:
        """Resolve the selected film's context and run parameterized Q1–Q5."""


        def _solve(tx):

            m_rec = tx.run(
                "MATCH (m:Movie {tconst: $id}) RETURN m.tconst AS tconst, m.title AS title, m.year AS year, m.genres AS genres",
                id=movie_id,
            ).single()
            if not m_rec:
                return None
            movie = dict(m_rec)


            directors = [
                dict(r)
                for r in tx.run(
                    """
                    MATCH (p:Person)-[:PARTICIPATED_IN {role: 'director'}]->(:Movie {tconst: $id})
                    RETURN DISTINCT p.nconst AS nconst, p.name AS name
                    ORDER BY p.nconst
                    """,
                    id=movie_id,
                )
            ]
            actors = [
                dict(r)
                for r in tx.run(
                    """
                    MATCH (p:Person)-[r:PARTICIPATED_IN]->(:Movie {tconst: $id})
                    WHERE r.role IN ['actor', 'actress']
                    RETURN DISTINCT p.nconst AS nconst, p.name AS name
                    ORDER BY p.nconst
                    """,
                    id=movie_id,
                )
            ]
            works = [
                dict(r)
                for r in tx.run(
                    """
                    MATCH (:Movie {tconst: $id})-[b:BASED_ON]->(w:Work)
                    WHERE b.status = 'accepted'
                    RETURN DISTINCT w.work_id AS work_id, w.title AS title, w.author AS author,
                           w.kind AS kind, coalesce(b.relation_type, 'adaptation_of') AS relation_type
                    ORDER BY w.work_id
                    """,
                    id=movie_id,
                )
            ]

            companions = [
                dict(r)
                for r in tx.run(
                    """
                    MATCH (m1:Movie {tconst: $id})<-[:PARTICIPATED_IN]-(p:Person)-[:PARTICIPATED_IN]->(m2:Movie)
                    WHERE m2.tconst <> $id
                    OPTIONAL MATCH (m1)-[b1:BASED_ON {status: 'accepted'}]->(w:Work)<-[b2:BASED_ON {status: 'accepted'}]-(m2)
                    WITH m2, count(DISTINCT p) AS shared_people, count(DISTINCT w) AS shared_works
                    ORDER BY shared_works DESC, shared_people DESC, coalesce(m2.year, 0) DESC, m2.tconst ASC
                    LIMIT 8
                    RETURN m2.tconst AS tconst, m2.title AS title, m2.year AS year,
                           shared_people, (shared_works > 0) AS shares_literary_work
                    """,
                    id=movie_id,
                )
            ]


            chosen_companion = None
            if companion_id:
                c_rec = tx.run(
                    "MATCH (m:Movie {tconst: $cid}) RETURN m.tconst AS tconst, m.title AS title, m.year AS year",
                    cid=companion_id,
                ).single()
                if c_rec:
                    chosen_companion = dict(c_rec)
            if not chosen_companion and companions:
                chosen_companion = companions[0]

            chosen_actor = None
            if actor_id:
                chosen_actor = next((a for a in actors if a["nconst"] == actor_id), None)
                if not chosen_actor:
                    a_rec = tx.run(
                        "MATCH (p:Person {nconst: $aid}) RETURN p.nconst AS nconst, p.name AS name",
                        aid=actor_id,
                    ).single()
                    if a_rec:
                        chosen_actor = dict(a_rec)
            if not chosen_actor and actors:
                chosen_actor = actors[0]

            fallback_ctx = {"movie": movie, "directors": directors, "works": works}
            answers: dict[str, dict] = {}


            c1 = tx.run(DYNAMIC_CYPHER_TEMPLATES["q1"], movie_id=movie_id)
            cols1, rows1 = list(c1.keys()), c1.data()
            answers["q1"] = {
                "question_id": "q1",
                "title": f"Actors, directors and writers of {movie['title']}",
                "title_zh": f"Actors, directors and writers of {movie['title']}",
                "query_file": f"dynamic:q1(movie_id='{movie_id}')",
                "cypher": DYNAMIC_CYPHER_TEMPLATES["q1"].replace("$movie_id", f"'{movie_id}'"),
                "columns": cols1,
                "row_count": len(rows1),
                "status": "ok" if rows1 else "no_results",
                "rows": rows1,
                "subgraph": build_question_subgraph("q1", rows1, fallback_ctx),
            }


            if chosen_companion:
                cid = chosen_companion["tconst"]
                c2 = tx.run(DYNAMIC_CYPHER_TEMPLATES["q2"], movie_id=movie_id, companion_id=cid)
                cols2, rows2 = list(c2.keys()), c2.data()
                cypher2 = (
                    DYNAMIC_CYPHER_TEMPLATES["q2"]
                    .replace("$movie_id", f"'{movie_id}'")
                    .replace("$companion_id", f"'{cid}'")
                )
                title2_en = f"Shared cast & crew: {movie['title']} × {chosen_companion['title']}"
                title2_zh = title2_en
            else:
                cols2 = [
                    "person_id",
                    "person_name",
                    "first_movie_id",
                    "first_movie",
                    "first_movie_roles",
                    "second_movie_id",
                    "second_movie",
                    "second_movie_roles",
                ]
                rows2 = []
                cypher2 = DYNAMIC_CYPHER_TEMPLATES["q2"].replace("$movie_id", f"'{movie_id}'")
                title2_en = f"Shared cast & crew with {movie['title']} (no companion film found)"
                title2_zh = title2_en
            answers["q2"] = {
                "question_id": "q2",
                "title": title2_en,
                "title_zh": title2_zh,
                "query_file": f"dynamic:q2(movie_id='{movie_id}')",
                "cypher": cypher2,
                "columns": cols2,
                "row_count": len(rows2),
                "status": "ok" if rows2 else "no_results",
                "rows": rows2,
                "subgraph": build_question_subgraph("q2", rows2, fallback_ctx),
            }


            if chosen_actor:
                aid = chosen_actor["nconst"]
                aname = chosen_actor["name"]
                m_year = movie.get("year") or 0
                use_recent = 2020 <= int(m_year) <= 2025
                tpl_key = "q3_recent" if use_recent else "q3_all"
                c3 = tx.run(DYNAMIC_CYPHER_TEMPLATES[tpl_key], actor_id=aid)
                cols3, rows3 = list(c3.keys()), c3.data()
                if use_recent and not rows3:
                    tpl_key = "q3_all"
                    c3 = tx.run(DYNAMIC_CYPHER_TEMPLATES[tpl_key], actor_id=aid)
                    cols3, rows3 = list(c3.keys()), c3.data()
                scope_en = "2020–2025" if tpl_key == "q3_recent" else "all years"
                scope_zh = scope_en
                cypher3 = DYNAMIC_CYPHER_TEMPLATES[tpl_key].replace("$actor_id", f"'{aid}'")
                title3_en = f"{aname}: collaborating directors and shared films ({scope_en})"
                title3_zh = title3_en
            else:
                cols3 = ["actor_id", "actor_name", "director_id", "director_name", "movie_id", "movie_title", "year"]
                rows3 = []
                cypher3 = DYNAMIC_CYPHER_TEMPLATES["q3_all"]
                title3_en = f"Actor–director collaborations for {movie['title']} (no principal actors recorded)"
                title3_zh = title3_en
            answers["q3"] = {
                "question_id": "q3",
                "title": title3_en,
                "title_zh": title3_zh,
                "query_file": f"dynamic:q3(actor_id='{chosen_actor['nconst'] if chosen_actor else ''}')",
                "cypher": cypher3,
                "columns": cols3,
                "row_count": len(rows3),
                "status": "ok" if rows3 else "no_results",
                "rows": rows3,
                "subgraph": build_question_subgraph("q3", rows3, fallback_ctx),
            }


            c4 = tx.run(DYNAMIC_CYPHER_TEMPLATES["q4"], movie_id=movie_id)
            cols4, rows4 = list(c4.keys()), c4.data()
            dir_names = ", ".join(d["name"] for d in directors) or "Unknown Director"
            answers["q4"] = {
                "question_id": "q4",
                "title": f"{dir_names}: accepted literary adaptations in graph",
                "title_zh": f"{dir_names}: accepted literary adaptations in graph",
                "query_file": f"dynamic:q4(movie_id='{movie_id}')",
                "cypher": DYNAMIC_CYPHER_TEMPLATES["q4"].replace("$movie_id", f"'{movie_id}'"),
                "columns": cols4,
                "row_count": len(rows4),
                "status": "ok" if rows4 else "no_results",
                "rows": rows4,
                "subgraph": build_question_subgraph("q4", rows4, fallback_ctx),
            }


            c5 = tx.run(DYNAMIC_CYPHER_TEMPLATES["q5"], movie_id=movie_id)
            cols5, rows5 = list(c5.keys()), c5.data()
            work_names = ", ".join(w["title"] for w in works)
            title5_en = (
                f"Other films sharing literary work '{work_names}' with {movie['title']}"
                if work_names
                else f"Shared literary work adaptations for {movie['title']} (no accepted Work linked)"
            )
            title5_zh = title5_en
            answers["q5"] = {
                "question_id": "q5",
                "title": title5_en,
                "title_zh": title5_zh,
                "query_file": f"dynamic:q5(movie_id='{movie_id}')",
                "cypher": DYNAMIC_CYPHER_TEMPLATES["q5"].replace("$movie_id", f"'{movie_id}'"),
                "columns": cols5,
                "row_count": len(rows5),
                "status": "ok" if rows5 else "no_results",
                "rows": rows5,
                "subgraph": build_question_subgraph("q5", rows5, fallback_ctx),
            }

            return {
                "movie": movie,
                "directors": directors,
                "actors": actors,
                "works": works,
                "companions": companions,
                "selected_companion": chosen_companion,
                "selected_actor": chosen_actor,
                "questions": answers,
            }

        with self.driver.session(database=self.database) as session:
            solved = session.execute_read(_solve)
        if solved is None:
            return None

        export_dir = (
            export_question_bundle(
                self.database,
                False,
                solved["questions"],
                source_tag=f"dynamic_movie:{movie_id}",
            )
            if export
            else None
        )
        return {
            "mode": "dynamic_movie",
            "database": self.database,
            "executed_at_utc": datetime.now(timezone.utc).isoformat(),
            "export_dir": export_dir,
            **solved,
        }


    def get_movies_by_person(self, person_key: str):
        """Return up to 20 film credits for an IMDb person ID or name."""
        query = """
        MATCH (p:Person)-[r:PARTICIPATED_IN]->(m:Movie)
        WHERE p.nconst = $person_key OR p.name = $person_key
        WITH m, collect(DISTINCT r.role) AS roles
        RETURN m.tconst AS tconst,
               m.title AS title,
               m.year AS year,
               m.genres AS genres,
               roles,
               roles[0] AS role
        ORDER BY coalesce(m.year, 0) DESC, m.tconst ASC
        LIMIT 20
        """
        with self.driver.session(database=self.database) as session:
            return [dict(record) for record in session.run(query, person_key=person_key)]

    def get_movies_by_work(self, work_id: str):
        """Return films with an accepted adaptation edge to the selected work."""
        query = """
        MATCH (m:Movie)-[b:BASED_ON]->(w:Work {work_id: $work_id})
        WHERE b.status = 'accepted'
        RETURN m.tconst AS tconst,
               m.title AS title,
               m.year AS year,
               m.genres AS genres,
               coalesce(b.relation_type, 'adaptation_of') AS relation_type
        ORDER BY coalesce(m.year, 0) ASC, m.tconst ASC
        """
        with self.driver.session(database=self.database) as session:
            return [dict(record) for record in session.run(query, work_id=work_id)]

    def search_movies_fuzzy(self, keyword: str):
        """Find title matches and return the principal credits and linked works."""
        query = """
        MATCH (m:Movie)
        WHERE m.title IS NOT NULL AND toLower(m.title) CONTAINS toLower($keyword)
        WITH m,
             CASE
               WHEN toLower(m.title) = toLower($keyword) THEN 0
               WHEN toLower(m.title) STARTS WITH toLower($keyword) THEN 1
               ELSE 2
             END AS match_rank
        ORDER BY match_rank ASC, coalesce(m.year, 0) DESC, m.tconst ASC
        LIMIT 12
        OPTIONAL MATCH (p:Person)-[r:PARTICIPATED_IN]->(m)
        WITH m, collect(DISTINCT CASE WHEN p IS NOT NULL THEN {
            nconst: p.nconst, name: p.name, role: r.role
        } END) AS raw_cast
        OPTIONAL MATCH (m)-[b:BASED_ON]->(w:Work)
        WHERE b.status = 'accepted'
        RETURN m.tconst AS tconst,
               m.title AS title,
               m.year AS year,
               m.genres AS genres,
               [x IN raw_cast WHERE x IS NOT NULL] AS cast_and_crew,
               collect(DISTINCT CASE WHEN w IS NOT NULL THEN {
                   work_id: w.work_id,
                   title: w.title,
                   author: w.author,
                   kind: w.kind,
                   relation_type: coalesce(b.relation_type, 'adaptation_of')
               } END) AS raw_works
        """
        with self.driver.session(database=self.database) as session:
            movies = []
            for record in session.run(query, keyword=keyword):
                item = dict(record)
                item["works"] = [w for w in item.pop("raw_works") if w is not None]
                movies.append(item)
            return movies


if __name__ == "__main__":
    uri, user, pwd, db = resolve_neo4j_settings()
    kg_app = MovieGraph(uri, user, pwd, db)
    try:
        kg_app.test_connection()
    finally:
        kg_app.close()
