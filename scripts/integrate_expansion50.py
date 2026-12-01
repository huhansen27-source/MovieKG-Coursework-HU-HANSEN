"""Import reviewed development facts and compare queries, without touching held-out data."""
import argparse
import ast
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from neo4j import GraphDatabase
from graph_io import ROOT
from import_text_facts import assertion, counts
from local_graph_network import install
from run_graph_comparison import FILES, run_questions, verify_structured


def read(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def credentials():
    if os.getenv('NEO4J_PASSWORD'):
        return os.getenv('NEO4J_USER', 'neo4j'), os.environ['NEO4J_PASSWORD']
    env_file = ROOT / '.env'
    if env_file.is_file():
        kv = {}
        for line in env_file.read_text(encoding='utf-8-sig').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                kv[k.strip()] = v.strip().strip('"').strip("'")
        if kv.get('NEO4J_PASSWORD'):
            return kv.get('NEO4J_USER', os.getenv('NEO4J_USER', 'neo4j')), kv['NEO4J_PASSWORD']
    # Read only literal constructor arguments; never execute or log backend code.
    tree = ast.parse((ROOT / 'backend/neo4j_conn.py').read_text(encoding='utf-8-sig'))
    literals = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    literals[target.id] = node.value.value
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'MovieGraph':
            if len(node.args) == 3:
                uri, user, secret = [literals[x.id] if isinstance(x, ast.Name) else ast.literal_eval(x) for x in node.args]
                return user, secret
    raise ValueError('Set NEO4J_PASSWORD; no literal local credentials found.')


def load_inputs():
    prep = ROOT / 'outputs/task2/expansion50/preparation'
    facts = read(prep / 'human_approved_facts.jsonl')
    works = read(ROOT / 'data/processed/work_registry_expansion50_reviewed_v1.jsonl')
    with (ROOT / 'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig', newline='') as f:
        manifest = list(csv.DictReader(f))
    assert len(manifest) == len({r['movie_id'] for r in manifest}) == 50
    assert len(facts) == 13 and len(works) == 12
    for fact in facts:
        assert fact['human_review']['status'] == 'Approved' and fact['split'] == 'development'
        assert fact['ready_for_live_preflight'] and fact['human_review']['reviewer']
        assert next(m for m in manifest if m['movie_id'] == fact['movie_id'])['split'] == 'development'
        for e in fact['evidence']:
            assert hashlib.sha256(e['text'].encode()).hexdigest() == e['passage_sha256']
    return facts, works, manifest


def preflight(tx, facts, works, manifest):
    expected = json.loads((ROOT / 'outputs/task1/baseline_manifest.json').read_text())['counts']
    live = counts(tx)
    assert all(live[k] == v for k, v in expected.items()), 'Structured counts differ from baseline.'
    for m in manifest:
        rows = tx.run('MATCH (m:Movie {tconst:$id}) RETURN m.title AS title,m.year AS year', id=m['movie_id']).data()
        assert len(rows) == 1 and rows[0]['title'] == m['title'] and rows[0]['year'] == int(m['year']), 'Movie identity differs: ' + m['movie_id']
    for w in works:
        found = tx.run('MATCH (w:Work) WHERE w.work_id=$id OR (toLower(w.title)=toLower($title) AND toLower(w.author)=toLower($author)) RETURN properties(w) AS w', id=w['work_id'], title=w['title'], author=w['author']).data()
        for row in found:
            other = row['w']
            assert other['work_id'] == w['work_id'], 'Existing work has a different identity; reconcile before import.'
            assert all(other.get(k) == w[k] for k in ['title', 'author', 'kind']), 'Conflicting work properties.'
    for f in facts:
        rows = tx.run('MATCH (:Movie {tconst:$m})-[r:BASED_ON]->(:Work {work_id:$w}) RETURN properties(r) AS r', m=f['movie_id'], w=f['work_id']).data()
        assert len(rows) <= 1, 'Duplicate relation pair.'
        if rows:
            assert rows[0]['r'].get('assertion_id') == assertion(f['movie_id'], f['work_id'])
            assert rows[0]['r'].get('status') == 'accepted'
    return live


def apply(tx, facts, works, manifest, run_id):
    preflight(tx, facts, works, manifest)
    created = dict(nodes_created=0, relationships_created=0)
    for w in works:
        c = tx.run('''MERGE (w:Work {work_id:$id})
ON CREATE SET w.title=$title,w.author=$author,w.kind=$kind,w.aliases=$aliases,
w.publication_year=$year,w.identity_basis=$basis,w.source_passage_ids=$passages''',
                   id=w['work_id'], title=w['title'], author=w['author'], kind=w['kind'], aliases=w['aliases'],
                   year=w['publication_year'], basis=w['identity_basis'], passages=w['supporting_passage_ids']).consume().counters
        created['nodes_created'] += c.nodes_created
    for f in facts:
        c = tx.run('''MATCH (m:Movie {tconst:$movie}),(w:Work {work_id:$work})
MERGE (m)-[r:BASED_ON]->(w)
ON CREATE SET r.assertion_id=$assertion,r.status='accepted',r.schema_version='1.0.0',
r.evidence_id=$first,r.evidence_ids=$ids,r.method=$method,r.qualifier=$qualifier,
r.review_status='Approved',r.reviewer=$reviewer,r.review_date=$date,
r.source_library_file_id=$source,r.evidence_json=$evidence,r.import_run_id=$run,
r.split='development',r.frozen_extractor_rerun=false''',
                   movie=f['movie_id'], work=f['work_id'], assertion=assertion(f['movie_id'], f['work_id']),
                   first=f['evidence_passage_ids'][0], ids=f['evidence_passage_ids'], method=f['method'], qualifier=f['qualifier'],
                   reviewer=f['human_review']['reviewer'], date=f['human_review']['date'], source=f['human_review']['source_library_file_id'],
                   evidence=json.dumps(f['evidence'], ensure_ascii=False), run=run_id).consume().counters
        created['relationships_created'] += c.relationships_created
    return created


def snapshot(s, path):
    dump(path, dict(counts=counts(s), works=s.run('MATCH (w:Work) RETURN properties(w) AS properties ORDER BY w.work_id').data(),
                    relations=s.run('MATCH (m:Movie)-[r:BASED_ON]->(w:Work) RETURN m.tconst AS movie_id,w.work_id AS work_id,properties(r) AS properties ORDER BY movie_id,work_id').data()))


def expansion_questions(s, path, ids):
    path.mkdir(parents=True, exist_ok=True)
    results = {}
    for qid, name in [('Q4_all_corpus_directors', 'q4_corpus_literary_adaptations.cypher'), ('Q5_all_corpus_shared_works', 'q5_corpus_shared_novels.cypher')]:
        cursor = s.run((ROOT / 'queries' / name).read_text(encoding='utf-8'), movie_ids=ids)
        fields, rows = list(cursor.keys()), cursor.data()
        results[qid] = rows
        with (path / (qid.lower() + '.csv')).open('w', encoding='utf-8-sig', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()})
    dump(path / 'results.json', results)
    return results


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--database', default='neo4j')
    args = p.parse_args()
    facts, works, manifest = load_inputs()
    install('bolt://127.0.0.1:7687')
    auth = credentials()
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = ROOT / 'outputs/task2/expansion50/execution' / run_id
    with GraphDatabase.driver('bolt://127.0.0.1:7687', auth=auth, telemetry_disabled=True, connection_timeout=10) as driver:
        driver.verify_connectivity()
        with driver.session(database=args.database, fetch_size=10000) as s:
            live = s.execute_read(preflight, facts, works, manifest)
            print('PREFLIGHT_PASS', json.dumps(live), flush=True)
            if not args.apply:
                return
            out.mkdir(parents=True, exist_ok=True)
            dump(out / 'status.json', dict(status='preflight_passed', database=args.database, run_id=run_id))
            verify_structured(s, out / 'structured_before.json')
            snapshot(s, out / 'before_graph.json')
            before = run_questions(s, out / 'before')
            ids = [m['movie_id'] for m in manifest]
            expanded_before = expansion_questions(s, out / 'before', ids)
            s.run('CREATE CONSTRAINT work_work_id IF NOT EXISTS FOR (w:Work) REQUIRE w.work_id IS UNIQUE').consume()
            created = s.execute_write(apply, facts, works, manifest, run_id)
            dump(out / 'import_receipt.json', dict(run_id=run_id, counters=created, counts=counts(s)))
            repeated = s.execute_write(apply, facts, works, manifest, run_id)
            assert repeated == dict(nodes_created=0, relationships_created=0)
            snapshot(s, out / 'after_graph.json')
            after = run_questions(s, out / 'after')
            expanded_after = expansion_questions(s, out / 'after', ids)
            assert all(before[q] == after[q] for q in ['Q1', 'Q2', 'Q3', 'Q4', 'Q5']), 'Original fixed-question answers changed unexpectedly.'
            verify_structured(s, out / 'structured_after.json')
            edges = s.run('MATCH (m:Movie)-[r:BASED_ON]->(w:Work) RETURN m.tconst AS m,w.work_id AS w,properties(r) AS r').data()
            assert len(edges) == len({(e['m'], e['w']) for e in edges}), 'Duplicate BASED_ON pair.'
            for f in facts:
                row = next(e for e in edges if (e['m'], e['w']) == (f['movie_id'], f['work_id']))
                assert row['r']['evidence_ids'] == f['evidence_passage_ids']
                assert json.loads(row['r']['evidence_json']) == f['evidence']
                assert row['r']['reviewer'] == f['human_review']['reviewer']
            # Query expectations independently derived from BASED_ON facts and original CSV credits.
            pairs = {(e['m'], e['w']) for e in edges}
            staff = {}
            directors = set()
            with (ROOT / 'movie_person_edges.csv').open(encoding='utf-8-sig', newline='') as file:
                for r in csv.DictReader(file):
                    if r['tconst'] in ids:
                        staff.setdefault(r['tconst'], set()).add((r['nconst'], r['category']))
                        if r['category'] == 'director':
                            directors.add((r['nconst'], r['tconst']))
            expected_q4 = {(d, m, w) for m, w in pairs if m in ids for d, movie in directors if movie == m}
            assert {(r['director_id'], r['movie_id'], r['work_id']) for r in expanded_after['Q4_all_corpus_directors']} == expected_q4
            expected_q5 = {(a, b, w) for a, w in pairs if a in ids for b, other in pairs if b in ids and w == other and a < b}
            assert {(r['first_movie_id'], r['second_movie_id'], r['work_id']) for r in expanded_after['Q5_all_corpus_shared_works']} == expected_q5
            for r in expanded_after['Q5_all_corpus_shared_works']:
                for side in ['first', 'second']:
                    assert {(p['person_id'], p['role']) for p in r[side + '_movie_staff']} == staff.get(r[side + '_movie_id'], set())
            report = dict(status='complete', run_id=run_id, database=args.database, before_counts=live, after_counts=counts(s),
                          created=created, repeated_created=repeated, approved_facts=13, distinct_reviewed_works=12,
                          fixed_questions=[dict(question=q, before_rows=len(before[q]), after_rows=len(after[q]), unchanged=before[q] == after[q]) for q, _ in FILES],
                          expanded_questions=[dict(question=q, before_rows=len(expanded_before[q]), after_rows=len(expanded_after[q])) for q in expanded_after],
                          independent_source_join_checks_passed=True, structured_full_content_preserved=True,
                          frozen_evaluation_unchanged=True, method='Human-confirmed development curation; not frozen extractor predictions.',
                          scope='Corpus-only Q4 lists all directors; original Denis Villeneuve Q4 and Dune-only Q5 remain unchanged. Missing edges are not negative real-world claims.')
            dump(out / 'comparison.json', report)
            dump(out / 'status.json', report)
            dump(ROOT / 'outputs/task2/expansion50/latest_execution.json', dict(run_directory=str(out.relative_to(ROOT)).replace('\\', '/'), **report))
            print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
