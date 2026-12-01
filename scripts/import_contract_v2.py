"""Apply the 25 evidence-backed v2 assertions to the local development graph."""
import argparse
import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from neo4j import GraphDatabase

from import_human_signoff_45 import BASE, ROOT, digest, load, read, verify_frozen, write
from import_text_facts import assertion, counts
from integrate_expansion50 import credentials, snapshot
from local_graph_network import install

OUT = BASE / 'import_contract_v2'
SOURCE = ROOT / 'data/annotations/expansion50/library_reads/import_contract_v2_read.json'
SHA = '721ed3d740f3b03b7aca84da23af879000638e5586af2e270fcd43817dafe1bb'
TOTAL = 'MATCH ()-[r:BASED_ON]->() RETURN count(r) AS total_relations'
URI = 'bolt://127.0.0.1:7687'


def prepare():
    verify_frozen()
    entry = load(SOURCE)['structuredContent']['results'][0]
    assert not entry['has_more']
    raw = ('\ufeff' + '\r\n'.join('\n'.join(entry['content']).splitlines()) + '\r\n').encode()
    assert hashlib.sha256(raw).hexdigest() == SHA
    rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
    assert len(rows) == len({r['relation_id'] for r in rows}) == len({r['movie_id'] for r in rows}) == 25
    prior = BASE / 'human_signoff_45'
    signed = {e['signed_relation_id']: e for e in read(prior / 'validated_signed_evidence.jsonl')}
    poem, = read(prior / 'schema_exclusions.jsonl')
    context = load(BASE / 'context_development_v2/latest_run.json')
    docfile = ROOT / context['run_directory'] / 'input_documents.jsonl'
    assert digest(docfile) == context['hashes'][docfile.name]
    docs = {d['document_id']: d for d in read(docfile)}
    for row in rows:
        rid, movie_id, quote = (row[k] for k in ('relation_id', 'movie_id', 'evidence_quote'))
        assert re.fullmatch(r'tt\d+', movie_id)
        assert row['acceptance_status'] == 'Accepted' and row['evidence_hits'] == '1'
        old = poem if rid == 'rel_020' else signed[rid]['signed_row']
        for key in ('movie_id', 'movie_title', 'work_title', 'work_author', 'work_kind',
                    'document_id', 'source_revision_url', 'evidence_quote'):
            assert row[key] == old[key], (rid, key)
        assert row['relation_type'] == ('loose_adaptation_of' if rid == 'rel_032' else 'adaptation_of')
        assert row['work_author_status'] == ('anonymous' if rid == 'rel_020' else 'named')
        assert bool(row['work_author']) == (rid != 'rel_020')
        doc = docs[row['document_id'] if rid == 'rel_020' else signed[rid]['document_id']]
        assert doc['split'] == 'development' and doc['movie_id'] == movie_id
        assert doc['source_revision_url'] == row['source_revision_url'] and doc['text'].count(quote) == 1
        if rid == 'rel_020':
            work = dict(work_id='work:anonymous:sir-gawain-and-the-green-knight',
                        title=row['work_title'], author='', kind='poem')
            evidence_id = f'import-v2:{SHA}:{rid}'
        else:
            work = signed[rid]['work']
            evidence_id = signed[rid]['review_id']
        row.update(work=work, evidence_id=evidence_id, anchored_document_id=doc['document_id'],
                   quote_start=doc['text'].index(quote), movie_year=int(doc['movie_year']))
    return raw, rows


def preflight(tx, rows):
    results = []
    for row in rows:
        movie_id, work = row['movie_id'], row['work']
        movies = tx.run('MATCH (m:Movie {tconst:$id}) RETURN m.title AS title,m.year AS year',
                        id=movie_id).data()
        assert len(movies) == 1 and int(movies[0]['year']) == row['movie_year'], (movie_id, movies)
        works = tx.run('MATCH (w:Work {work_id:$id}) RETURN properties(w) AS work',
                       id=work['work_id']).data()
        if works:
            assert len(works) == 1 and all(works[0]['work'].get(k) == work[k] for k in ('title', 'author', 'kind'))
        pairs = tx.run('MATCH (:Movie {tconst:$m})-[r:BASED_ON]->(:Work {work_id:$w}) '
                       'RETURN properties(r) AS rel', m=movie_id, w=work['work_id']).data()
        assert len(pairs) <= 1, row['relation_id']
        if row['relation_id'] == 'rel_020':
            similar = tx.run('MATCH (w:Work) WHERE toLower(w.title)=toLower($title) '
                             'RETURN w.work_id AS id', title=work['title']).value()
            assert similar == ([work['work_id']] if works else [])
        else:
            assert len(pairs) == 1 and row['evidence_id'] in pairs[0]['rel']['evidence_ids']
        if pairs:
            assert pairs[0]['rel']['assertion_id'] == assertion(movie_id, work['work_id'])
            assert pairs[0]['rel'].get('status') == 'accepted'
            assert pairs[0]['rel'].get('import_v2_relation_id') in (None, row['relation_id'])
        collisions = tx.run('MATCH (m)-[r:BASED_ON {import_v2_relation_id:$id}]->(w) '
                            'RETURN m.tconst AS movie_id,w.work_id AS work_id', id=row['relation_id']).data()
        assert collisions in ([], [dict(movie_id=movie_id, work_id=work['work_id'])])
        results.append(dict(relation_id=row['relation_id'], movie_id=movie_id, work_id=work['work_id'],
                            graph_movie_title=movies[0]['title'], graph_movie_year=int(movies[0]['year']),
                            movie_nodes_matched=1, relation_already_exists=bool(pairs)))
    return results


def apply(tx, rows, expected):
    current = preflight(tx, rows)
    assert current == expected
    before = counts(tx)
    created = dict(nodes_created=0, relationships_created=0, properties_set=0)
    for row in rows:
        w = row['work']
        c = tx.run('''MERGE (w:Work {work_id:$work_id})
ON CREATE SET w.title=$title,w.author=$author,w.kind=$kind,w.aliases=[],
              w.author_status=$author_status''',
                   work_id=w['work_id'], title=w['title'], author=w['author'], kind=w['kind'],
                   author_status=row['work_author_status']).consume().counters
        created['nodes_created'] += c.nodes_created
        created['properties_set'] += c.properties_set
        evidence = json.dumps({k: v for k, v in row.items() if k != 'work'}, ensure_ascii=False, sort_keys=True)
        c = tx.run('''MATCH (m:Movie {tconst:$movie}),(w:Work {work_id:$work})
MERGE (m)-[r:BASED_ON]->(w)
ON CREATE SET r.assertion_id=$assertion,r.status='accepted',r.schema_version='1.0.0',
              r.evidence_id=$evidence_id,r.evidence_ids=[$evidence_id]
WITH r WHERE r.import_v2_source_sha256 IS NULL OR r.import_v2_source_sha256 <> $sha
            OR r.import_v2_relation_id IS NULL OR r.import_v2_relation_id <> $id
            OR r.relation_type IS NULL OR r.relation_type <> $type
            OR r.import_v2_evidence_json IS NULL OR r.import_v2_evidence_json <> $evidence
SET r.import_v2_relation_id=$id,r.relation_type=$type,
    r.import_v2_source_sha256=$sha,r.import_v2_evidence_json=$evidence''',
                   movie=row['movie_id'], work=w['work_id'], assertion=assertion(row['movie_id'], w['work_id']),
                   id=row['relation_id'], type=row['relation_type'], sha=SHA, evidence=evidence,
                   evidence_id=row['evidence_id']).consume().counters
        created['relationships_created'] += c.relationships_created
        created['properties_set'] += c.properties_set
    result = tx.run('MATCH (m:Movie)-[r:BASED_ON {import_v2_source_sha256:$sha}]->(w:Work) '
                    'RETURN r.import_v2_relation_id AS id,m.tconst AS movie,w.work_id AS work,r.relation_type AS type',
                    sha=SHA).data()
    assert sorted((r['id'], r['movie'], r['work'], r['type']) for r in result) == sorted(
        (r['relation_id'], r['movie_id'], r['work']['work_id'], r['relation_type']) for r in rows)
    after = counts(tx)
    assert created['relationships_created'] == sum(not r['relation_already_exists'] for r in expected)
    assert after == {**before, 'Work': before['Work'] + created['nodes_created'],
                     'BASED_ON': before['BASED_ON'] + created['relationships_created']}
    return created


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--backup-manifest', type=Path)
    args = parser.parse_args()
    raw, rows = prepare()
    if args.backup_manifest is None:
        print('Validated 25 distinct movie IDs, exact source SHA-256, and all evidence anchors.')
        return
    manifest = json.loads(args.backup_manifest.read_text(encoding='utf-8-sig'))
    artifact = args.backup_manifest.parent / manifest['artifact']
    assert manifest['database'] == 'neo4j' and manifest['bytes'] == artifact.stat().st_size
    assert digest(artifact) == manifest['sha256']
    info, = [line for line in manifest['inspection'].splitlines() if '.backup |' in line]
    _, database, _, _, full, _, _, highest_tx, _, recovered = map(str.strip, info.strip('|').split('|'))
    assert database == 'neo4j' and full == recovered == 'true'
    out = OUT / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True, exist_ok=False)
    (out / 'neo4j_import_ready_v2.csv').write_bytes(raw)
    install(URI)
    with GraphDatabase.driver(URI, auth=credentials(), telemetry_disabled=True) as driver:
        with driver.session(database='neo4j') as s:
            live_tx = s.run("SHOW DATABASE neo4j YIELD lastCommittedTxn RETURN lastCommittedTxn").single(strict=True)[0]
            assert live_tx == int(highest_tx), (live_tx, highest_tx)
            before = counts(s)
            matches = s.execute_read(preflight, rows)
            write(out / 'movie_id_preflight.json', matches)
            snapshot(s, out / 'before_graph.json')
            print('Verified backup and matched all 25 movie IDs.', flush=True)
            applied = s.execute_write(apply, rows, matches)
            after = counts(s)
            final = s.run(TOTAL).single(strict=True).data()
            assert final['total_relations'] == after['BASED_ON']
            snapshot(s, out / 'after_graph.json')
            repeat = s.execute_write(apply, rows, s.execute_read(preflight, rows))
            assert not any(repeat.values())
    report = dict(backup=manifest, backup_path=str(artifact.resolve()), input_sha256=SHA,
                  movie_ids_matched=len(matches), existing_input_pairs=sum(r['relation_already_exists'] for r in matches),
                  before=before, after=after, applied=applied, repeat=repeat, final_query=TOTAL, result=final)
    write(out / 'verification.json', report)
    print(json.dumps(dict(directory=str(out), before=before, after=after, applied=applied, repeat=repeat, **final)))


if __name__ == '__main__':
    main()
