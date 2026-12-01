"""Apply the reviewed corpus corrections and verify both query exports before committing."""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from neo4j import GraphDatabase

from import_contract_v2 import OUT, ROOT, URI, counts, digest
from integrate_expansion50 import credentials, dump
from local_graph_network import install

SOURCE = ROOT / 'data/annotations/expansion50/corpus_reconciliation_20261109'
MOVIE = 'tt4593060'
WORK = 'work:reviewed:sha256:018f73f3f0fe2a56e2434a2b'
EVIDENCE = 'dev50_c001_lithub_e01'
REASON = 'rel_031: the saved quotation could not be located in the cited source during evidence review.'
MATCH = 'MATCH (:Movie {tconst:$movie})-[r:BASED_ON]->(:Work {work_id:$work})'
PARAMS = dict(movie=MOVIE, work=WORK)


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def canonical(row):
    normalized = {}
    for key, value in row.items():
        if key.endswith('_staff'):
            staff = json.loads(value) if isinstance(value, str) else value
            normalized[key] = sorted((p['person_id'], p['role'], p['name']) for p in staff)
        else:
            normalized[key] = '' if value is None else str(value)
    return json.dumps(normalized, sort_keys=True, ensure_ascii=False)


def validate_exports(tx, ids, reviewed):
    live = {}
    for q, filename in ((4, 'q4_corpus_literary_works.cypher'),
                        (5, 'q5_corpus_shared_literary_works.cypher')):
        cursor = tx.run((ROOT / 'queries' / filename).read_text(encoding='utf-8'), movie_ids=ids)
        live[q] = (list(cursor.keys()), cursor.data())
        assert sorted(map(canonical, live[q][1])) == sorted(map(canonical, reviewed[q])), f'Q{q} differs from reviewed CSV'
    return live


def apply(tx, ids, reviewed, manifest):
    before = counts(tx)
    assert before == dict(Movie=123293, Person=745175, PARTICIPATED_IN=1538570, Work=24, BASED_ON=26)
    target = tx.run(MATCH + ' RETURN properties(r) AS props', **PARAMS).single(strict=True)['props']
    assert target['evidence_id'] == EVIDENCE and target['status'] == 'accepted'
    assert target['split'] == 'development' and not target.get('import_v2_relation_id')
    provenance = json.loads(target['evidence_json'])
    review = json.loads(target['human_review_evidence_json'])
    assert len(provenance) == len(review) == 1 and provenance[0]['passage_id'] == EVIDENCE
    assert set(target['evidence_ids']) == {EVIDENCE, review[0]['review_id']}
    assert len(review[0]['supporting_quote_locations']) == 1
    assert review[0]['supporting_quote_locations'][0]['document_id'] == review[0]['document_id']
    assert review[0]['supporting_quote_locations'][0]['source_url'] == provenance[0]['source_url']

    authors = {}
    for row in reviewed[4]:
        work_id = row['work_id']
        identity = {k: row[k] for k in ('work_title', 'work_kind', 'author', 'author_status')}
        assert identity['author_status'] == ('named' if identity['author'] else 'anonymous')
        assert work_id not in authors or authors[work_id] == identity
        authors[work_id] = identity
    found = tx.run('MATCH (w:Work) RETURN w.work_id AS id,w.title AS work_title,w.kind AS work_kind,'
                   'w.author AS author,w.author_status AS author_status').data()
    assert len(found) == len(authors) == 24
    updates = []
    for row in found:
        identity = authors[row['id']]
        assert all(row[k] == identity[k] for k in ('work_title', 'work_kind', 'author'))
        assert row['author_status'] in (None, identity['author_status'])
        if row['author_status'] is None:
            updates.append(dict(id=row['id'], status=identity['author_status']))
    assert len(updates) == 23
    changed = tx.run('UNWIND $rows AS row MATCH (w:Work {work_id:row.id}) SET w.author_status=row.status',
                     rows=updates).consume().counters
    assert changed.properties_set == len(updates)
    tx.run(MATCH + ' SET r.status=$status, r.withdrawal_reason=$reason, '
           'r.withdrawn_evidence_id=$evidence, r.withdrawal_review=$review',
           **PARAMS, status='withdrawn', reason=REASON, evidence=EVIDENCE, review='corpus_change_log:C001,C028').consume()
    after = counts(tx)
    assert after == before
    statuses = {r['status']: r['total'] for r in tx.run(
        'MATCH ()-[r:BASED_ON]->() RETURN r.status AS status,count(r) AS total')}
    assert statuses == {'accepted': 25, 'withdrawn': 1}
    live = validate_exports(tx, ids, reviewed)
    report = dict(backup=manifest, before_counts=before, after_counts=after, based_on_by_status=statuses,
                  withdrawn=dict(movie_id=MOVIE, work_id=WORK, evidence_id=EVIDENCE, reason=REASON),
                  work_author_statuses_filled=len(updates), q4_rows=len(live[4][1]), q5_rows=len(live[5][1]),
                  all_export_rows_match_reviewed_csvs=True)
    return live, report


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('backup_manifest', type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.backup_manifest.read_text(encoding='utf-8-sig'))
    backup = args.backup_manifest.parent / manifest['artifact']
    assert manifest['database'] == 'neo4j' and backup.stat().st_size == manifest['bytes']
    assert digest(backup) == manifest['sha256']
    info, = (l for l in manifest['inspection'].splitlines() if '.backup |' in l)
    _, db, _, _, full, _, _, last_tx, _, recovered = map(str.strip, info.strip('|').split('|'))
    assert db == 'neo4j' and full == recovered == 'true'
    ids = [r['movie_id'] for r in read_csv(ROOT / 'data/processed/corpus_manifest_50.csv')]
    reviewed = {q: read_csv(SOURCE / f'corpus_q{q}_fixed.csv') for q in (4, 5)}
    assert len(ids) == len(set(ids)) == 50 and len(reviewed[4]) == 27 and len(reviewed[5]) == 1
    install(URI)
    with GraphDatabase.driver(URI, auth=credentials(), telemetry_disabled=True) as driver:
        with driver.session(database='neo4j') as session:
            current = session.run('SHOW DATABASE neo4j YIELD lastCommittedTxn RETURN lastCommittedTxn').single(strict=True)[0]
            assert current == int(last_tx)
            live, report = session.execute_write(apply, ids, reviewed, manifest)
            session.execute_read(validate_exports, ids, reviewed)
    out = OUT / 'reconciliation' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True, exist_ok=False)
    for q, (fields, rows) in live.items():
        with (out / f'corpus_q{q}.csv').open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                                 for k, v in row.items()})
    report.update(run_directory=out.relative_to(ROOT).as_posix(), backup_path=str(backup.resolve()),
                  reviewed_input_sha256={p.name: digest(p) for p in sorted(SOURCE.iterdir())})
    dump(out / 'verification.json', report)
    dump(OUT / 'reconciliation/latest.json', report)
    print(json.dumps({k: report[k] for k in ('run_directory', 'based_on_by_status', 'q4_rows', 'q5_rows')}))


if __name__ == '__main__':
    main()
