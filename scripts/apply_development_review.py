"""Append validated human development evidence; never import Unresolved or Reject relations."""
import argparse
import json
import os
from datetime import datetime, timezone
from neo4j import GraphDatabase
from graph_io import ROOT
from ingest_development_review import OUT, read, load, digest, write, prepare
from integrate_expansion50 import credentials, snapshot, expansion_questions
from import_text_facts import assertion, counts
from local_graph_network import install
from run_graph_comparison import FILES, run_questions, verify_structured


def inputs():
    report = load(OUT / 'validation_report.json')
    for name, sha in report['hashes'].items():
        assert digest(OUT / name) == sha
    evidence = read(OUT / 'accepted_evidence.jsonl')
    excluded = read(OUT / 'excluded_and_unresolved.jsonl')
    assert len(evidence) == 24 and len(excluded) == 4
    assert all(e['decision']=='Accept' and e['relation_supported']=='yes' and e['split']=='development' for e in evidence)
    works = {}
    for e in evidence:
        w = e['work']
        if w['work_id'] not in works:
            works[w['work_id']] = {**w, 'publication_year':e['work_candidate']['year'] or w.get('publication_year'),
                                   'reviewed_title_aliases':[], 'reviewed_author_aliases':[]}
        target = works[w['work_id']]
        year = e['work_candidate']['year']
        assert not year or not target['publication_year'] or year == target['publication_year']
        for name, field, canonical in [('title','reviewed_title_aliases','title'),('author','reviewed_author_aliases','author')]:
            value = e['work_candidate'][name]
            if value != target[canonical] and value not in target[field]:
                target[field].append(value)
    return evidence, excluded, works


def preflight(tx, evidence, works):
    baseline = load(ROOT / 'outputs/task1/baseline_manifest.json')['counts']
    live = counts(tx)
    assert all(live[k]==v for k,v in baseline.items())
    for e in evidence:
        rows = tx.run('MATCH (m:Movie {tconst:$id}) RETURN m.title AS title,m.year AS year',id=e['movie_id']).data()
        assert len(rows)==1 and rows[0]['title']==e['movie_title'] and rows[0]['year']==e['movie_year']
        found = tx.run('MATCH (:Movie {tconst:$m})-[r:BASED_ON]->(:Work {work_id:$w}) RETURN properties(r) AS r',m=e['movie_id'],w=e['work']['work_id']).data()
        assert len(found)<=1
        if found:
            assert found[0]['r'].get('status')=='accepted' and found[0]['r'].get('assertion_id')==assertion(e['movie_id'],e['work']['work_id'])
    for w in works.values():
        found = tx.run('MATCH (w:Work) WHERE w.work_id=$id OR (toLower(w.title)=toLower($title) AND toLower(w.author)=toLower($author)) RETURN properties(w) AS w',id=w['work_id'],title=w['title'],author=w['author']).data()
        for row in found:
            other = row['w']
            assert other['work_id']==w['work_id']
            assert all(other.get(k)==w[k] for k in ['title','author','kind'])
            assert other.get('publication_year') is None or w['publication_year'] is None or other['publication_year']==w['publication_year']
    return live


def merge(tx, evidence, works, run_id):
    preflight(tx,evidence,works)
    result = dict(nodes_created=0,relationships_created=0,human_evidence_added=0)
    for w in works.values():
        c = tx.run('''MERGE (w:Work {work_id:$id})
ON CREATE SET w.title=$title,w.author=$author,w.kind='novel',w.aliases=$aliases,
w.author_aliases=$authors,w.publication_year=$year,w.identity_basis=$basis''',
                   id=w['work_id'],title=w['title'],author=w['author'],
                   aliases=list(dict.fromkeys(w.get('aliases',[])+w['reviewed_title_aliases'])),
                   authors=w['reviewed_author_aliases'],year=w['publication_year'],
                   basis='Existing curated stable Work identity plus source-validated human development audit.').consume().counters
        result['nodes_created'] += c.nodes_created
    for e in evidence:
        found = tx.run('MATCH (:Movie {tconst:$m})-[r:BASED_ON]->(:Work {work_id:$w}) RETURN properties(r) AS r',m=e['movie_id'],w=e['work']['work_id']).data()
        props = found[0]['r'] if found else {}
        reviewed = json.loads(props.get('human_review_evidence_json','[]'))
        ids = list(props.get('evidence_ids',[]))
        review_ids = list(props.get('human_review_ids',[]))
        if e['review_id'] in review_ids:
            assert any(r==e for r in reviewed), 'Previously stored human review differs.'
            assert e['review_id'] in ids
            continue
        reviewed.append(e)
        ids = list(dict.fromkeys(ids+[e['review_id']]))
        review_ids.append(e['review_id'])
        c = tx.run('''MATCH (m:Movie {tconst:$m}),(w:Work {work_id:$w})
MERGE (m)-[r:BASED_ON]->(w)
ON CREATE SET r.assertion_id=$assertion,r.status='accepted',r.schema_version='1.0.0',
r.evidence_id=$first,r.method='human_reviewed_development_curation',r.import_run_id=$run,
r.split='development',r.frozen_extractor_rerun=false
SET r.evidence_ids=$ids,r.human_review_ids=$review_ids,r.human_review_evidence_json=$reviews,
r.human_review_status='has_accepted_development_review',
r.reviewer=coalesce(r.reviewer,$reviewer),r.review_date=coalesce(r.review_date,$date)''',
                   m=e['movie_id'],w=e['work']['work_id'],assertion=assertion(e['movie_id'],e['work']['work_id']),
                   first=e['review_id'],run=run_id,ids=ids,review_ids=review_ids,
                   reviews=json.dumps(reviewed,ensure_ascii=False),reviewer=e['reviewer'],date=e['review_date']).consume().counters
        result['relationships_created'] += c.relationships_created
        result['human_evidence_added'] += 1
    return result


def main():
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--apply',action='store_true')
    a = p.parse_args()
    prepare()
    evidence,excluded,works = inputs()
    if not a.apply:
        print('VALIDATED_ONLY_NO_GRAPH_WRITES')
        return
    assert os.getenv('POWERSHELL_TELEMETRY_OPTOUT')=='1', 'Verify the documented shell telemetry opt-out before graph execution.'
    install('bolt://127.0.0.1:7687')
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out = OUT / 'execution' / run_id
    with GraphDatabase.driver('bolt://127.0.0.1:7687',auth=credentials(),telemetry_disabled=True,connection_timeout=10) as driver:
        driver.verify_connectivity()
        with driver.session(database='neo4j',fetch_size=10000) as s:
            before_counts = s.execute_read(preflight,evidence,works)
            print('LIVE_PREFLIGHT',json.dumps(before_counts),flush=True)
            out.mkdir(parents=True,exist_ok=True)
            write(out / 'status.json',dict(status='preflight_passed',run_id=run_id))
            for name in ['human_review_overlay.jsonl','accepted_evidence.jsonl','excluded_and_unresolved.jsonl','validation_report.json']:
                (out / name).write_bytes((OUT / name).read_bytes())
            verify_structured(s,out / 'structured_before.json')
            snapshot(s,out / 'before_graph.json')
            fixed_before = run_questions(s,out / 'before')
            import csv
            with (ROOT / 'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig',newline='') as f:
                movie_ids = [r['movie_id'] for r in csv.DictReader(f)]
            queries_before = expansion_questions(s,out / 'before',movie_ids)
            s.run('CREATE CONSTRAINT work_work_id IF NOT EXISTS FOR (w:Work) REQUIRE w.work_id IS UNIQUE').consume()
            created = s.execute_write(merge,evidence,works,run_id)
            write(out / 'import_receipt.json',dict(created=created,counts=counts(s)))
            repeat = s.execute_write(merge,evidence,works,run_id)
            assert repeat==dict(nodes_created=0,relationships_created=0,human_evidence_added=0)
            snapshot(s,out / 'after_graph.json')
            fixed_after = run_questions(s,out / 'after')
            queries_after = expansion_questions(s,out / 'after',movie_ids)
            assert fixed_before==fixed_after
            verify_structured(s,out / 'structured_after.json')
            edges = s.run('MATCH (m:Movie)-[r:BASED_ON]->(w:Work) RETURN m.tconst AS movie_id,w.work_id AS work_id,properties(r) AS properties').data()
            assert len(edges)==len({(r['movie_id'],r['work_id']) for r in edges})
            stored = [r for edge in edges for r in json.loads(edge['properties'].get('human_review_evidence_json','[]'))]
            stored_ids = {e['review_id'] for e in stored}
            assert all(e in stored for e in evidence)
            assert not stored_ids & {e['review_id'] for e in excluded}
            before_snapshot = load(out / 'before_graph.json')
            assert all(w in load(out / 'after_graph.json')['works'] for w in before_snapshot['works'])
            old_edges = {(r['movie_id'],r['work_id']):r['properties'] for r in before_snapshot['relations']}
            for edge in edges:
                for key,value in old_edges.get((edge['movie_id'],edge['work_id']),{}).items():
                    if key in ('evidence_ids','human_review_ids'):
                        assert set(value)<=set(edge['properties'][key])
                    elif key=='human_review_evidence_json':
                        assert all(r in json.loads(edge['properties'][key]) for r in json.loads(value))
                    else:
                        assert edge['properties'][key]==value, 'Pre-existing relation metadata changed.'
            after_counts = counts(s)
            report = dict(status='complete',run_id=run_id,run_directory=out.relative_to(ROOT).as_posix(),
                          database='neo4j',human_decisions=dict(Accept=24,Reject=1,Unresolved=3),
                          accepted_evidence=24,accepted_pairs=17,before_counts=before_counts,after_counts=after_counts,
                          created=created,repeated=repeat,original_structured_content_preserved=True,
                          previous_nodes_and_evidence_preserved=True,excluded_review_ids_not_in_graph=True,
                          unresolved_entities_retained_in_audit=True,
                          fixed_questions=[dict(question=q,before_rows=len(fixed_before[q]),after_rows=len(fixed_after[q])) for q,_ in FILES],
                          expanded_questions=[dict(question=q,before_rows=len(queries_before[q]),after_rows=len(queries_after[q])) for q in queries_after],
                          method='Human-reviewed development curation. Automatic predictions remain unchanged; this is not held-out evaluation.')
            write(out / 'comparison.json',report)
            write(out / 'status.json',report)
            write(OUT / 'latest_execution.json',report)
            print(json.dumps(report),flush=True)


if __name__ == '__main__':
    main()
