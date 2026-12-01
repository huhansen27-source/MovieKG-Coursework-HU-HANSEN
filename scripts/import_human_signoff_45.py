"""Import the signed development evidence allowed by the existing novel-only schema."""
import argparse
import csv
import hashlib
import io
import json
import os
from collections import Counter
from datetime import datetime, timezone

from neo4j import GraphDatabase
from graph_io import ROOT
from ingest_development_review import read, load, write, lines, digest
from apply_development_review import merge
from integrate_expansion50 import credentials, snapshot
from import_text_facts import counts
from local_graph_network import install
from prepare_evaluation import OUT as EVAL, check_frozen

BASE = ROOT/'outputs/task2/expansion50'
OUT = BASE/'human_signoff_45'
ARCHIVE = ROOT/'data/annotations/expansion50/library_reads/human_signoff_45_read.json'
SIGNOFF_ID = 'libfile_e81cf2676d5881919af69aa147524199'


def csv_content(file):
    assert not file['has_more']
    content = '\n'.join(file['content'])
    marker, rows = content.split('>\n',1)
    assert marker.startswith('<PARSED TEXT FOR SHEET:')
    return list(csv.DictReader(io.StringIO(rows)))


def verify_frozen():
    check_frozen()
    lock = load(EVAL/'dataset_lock.json')
    predictions = load(EVAL/'predictions_lock.json')
    assert digest(ROOT/lock['evaluation_file'])==lock['evaluation_sha256']
    assert digest(EVAL/'freeze.json')==predictions['freeze_sha256']
    assert digest(EVAL/'dataset_lock.json')==predictions['dataset_lock_sha256']
    for method in predictions['methods']:
        for name, sha in method['artifact_hashes'].items():
            assert digest(ROOT/method['run_directory']/name)==sha


def norm(text):
    return ' '.join(text.casefold().split())


def prepare():
    verify_frozen()
    payload = load(ARCHIVE)['structuredContent']
    payload = payload.get('structuredContent',payload)
    files = {f['library_file_id']:f for f in payload['results']}
    audit = csv_content(files['libfile_ecfa6ea0ed448191b2f8cd241af5227f'])
    signed = csv_content(files[SIGNOFF_ID])
    assert len(audit)==45 and Counter(x['human_decision'] for x in audit)==dict(Accept=25,Merged=16,Hold=3,Reject=1)
    assert len(signed)==len({x['relation_id'] for x in signed})==25
    assert all(x['human_signoff_status']=='Signed off' and x['human_signoff_date']=='2026-11-07' for x in audit)
    assert all(x['graph_import_authorized']==('Yes' if x['human_decision']=='Accept' else 'No') for x in audit)
    by_id = {'rel_'+x['no'].zfill(3):x for x in audit}
    assert len(by_id)==45 and {x['relation_id'] for x in signed}=={k for k,x in by_id.items() if x['graph_import_authorized']=='Yes'}
    ctx = load(BASE/'context_development_v2/latest_run.json')
    run = ROOT/ctx['run_directory']
    for name in ['input_documents.jsonl','input_work_registry.jsonl']:
        assert digest(run/name)==ctx['hashes'][name]
    docs = {d['document_id']:d for d in read(run/'input_documents.jsonl')}
    registry = read(run/'input_work_registry.jsonl')
    evidence, blocked, reanchored, works = [], [], [], {}
    for x in signed:
        a = by_id[x['relation_id']]
        assert x['graph_import_authorized']=='Yes' and x['human_decision']=='Accept'
        assert x['acceptance_status']=='Accepted' and x['acceptance_reviewer']=='HU HANSEN'
        assert x['human_signoff_status']=='Signed off' and x['acceptance_date']==x['human_signoff_date']=='2026-11-07'
        for col in ['movie_id','document_id','source_revision_url','prior_human_decision','human_decision','human_signoff_status','acceptance_reviewer','acceptance_date','graph_import_authorized']:
            assert x[col]==a[col], x['relation_id']+':'+col
        for col, audit_col in [('work_title','work_title_norm'),('work_author','work_author_norm'),('work_kind','work_kind_norm'),('evidence_quote','anchor_quote')]:
            assert x[col]==a[audit_col], x['relation_id']+':'+col
        assert x['relation_type']=='adaptation_of' and x['evidence_hits']=='1'
        d = docs[x['document_id']]
        assert d['split']=='development' and d['movie_id']==x['movie_id'] and d['source_revision_url']==x['source_revision_url']
        if norm(x['work_kind']) not in ('novel', "children's novel"):
            blocked.append(dict(**x,exclusion_reason='signed_but_outside_existing_novel_only_schema'))
            continue
        matches = [w for w in registry
                   if norm(x['work_title']) in [norm(t) for t in [w['title']]+w.get('aliases',[])]
                   and norm(x['work_author']) in [norm(t) for t in [w['author']]+w.get('author_aliases',[])]
                   and w['kind']=='novel']
        assert len(matches)==1, 'Nonunique Work identity: '+x['relation_id']
        w = matches[0]
        quote = x['evidence_quote']
        assert quote
        if d['text'].count(quote)!=1:
            found = [k for k in docs.values() if k['movie_id']==d['movie_id'] and k['split']=='development'
                    and k['source_revision_url']==d['source_revision_url'] and k['text'].count(quote)==1]
            assert len(found)==1, 'No unique same-revision evidence document: '+x['relation_id']
            d = found[0]
            reanchored.append(dict(relation_id=x['relation_id'],signed_document_id=x['document_id'],anchored_document_id=d['document_id']))
        start = d['text'].index(quote)
        rid = 'human-signoff:sha256:'+hashlib.sha256(json.dumps([SIGNOFF_ID,x,d['document_id']],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
        evidence.append(dict(review_id=rid,signed_relation_id=x['relation_id'],signed_row=x,
                             source_library_file_id=SIGNOFF_ID,split='development',decision='Accept',
                             relation_supported='yes',reviewer=x['acceptance_reviewer'],review_date=x['acceptance_date'],
                             movie_id=d['movie_id'],movie_title=d['movie_title'],movie_year=d['movie_year'],work=w,
                             method='human_signed_development_review',document_id=d['document_id'],
                             signed_document_id=x['document_id'],source_revision_url=d['source_revision_url'],
                             exact_quote=quote,quote_start=start,quote_end=start+len(quote)))
        works[w['work_id']] = {**w,'publication_year':w.get('publication_year'),
                              'reviewed_title_aliases':[], 'reviewed_author_aliases':[]}
    assert len(evidence)==len({(e['movie_id'],e['work']['work_id']) for e in evidence})==24
    assert len(blocked)==1 and blocked[0]['relation_id']=='rel_020'
    assert len(reanchored)==5
    lines(OUT/'validated_signed_evidence.jsonl',evidence)
    lines(OUT/'schema_exclusions.jsonl',blocked)
    report = dict(status='ready_for_live_check',signed_rows=25,eligible_novel_pairs=24,scope_excluded=blocked,
                  merged_rows_not_independently_imported=16,held_rows=3,rejected_rows=1,reanchored=reanchored,
                  original_upload_preserved=True,source_archive_sha256=digest(ARCHIVE),frozen_verified=True,
                  graph_import_performed=False)
    write(OUT/'validation_report.json',report)
    print('PREPARED: 24 novel pairs, 1 poem excluded, 5 exact same-revision re-anchors.',flush=True)
    return evidence, works


def check_existing(tx,evidence):
    live = counts(tx)
    for row in evidence:
        n = tx.run('MATCH (:Movie {tconst:$m})-[r:BASED_ON]->(:Work {work_id:$w}) RETURN count(r) AS n',
                   m=row['movie_id'],w=row['work']['work_id']).single()['n']
        assert n==1, 'Expected one existing relationship: '+row['signed_relation_id']
    return live


def append_existing(tx,evidence,works,run_id):
    check_existing(tx,evidence)
    counters = merge(tx,evidence,works,run_id)
    assert counters['nodes_created']==counters['relationships_created']==0
    return counters


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--apply',action='store_true')
    args=p.parse_args()
    evidence,works=prepare()
    if not args.apply:
        return
    assert os.getenv('POWERSHELL_TELEMETRY_OPTOUT')=='1'
    install('bolt://127.0.0.1:7687')
    run_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out=OUT/'execution'/run_id
    out.mkdir(parents=True,exist_ok=False)
    with GraphDatabase.driver('bolt://127.0.0.1:7687',auth=credentials(),telemetry_disabled=True,connection_timeout=10) as driver:
        driver.verify_connectivity()
        with driver.session(database='neo4j') as s:
            before=s.execute_read(check_existing,evidence)
            snapshot(s,out/'before_graph.json')
            print('LIVE_VALIDATED',json.dumps(before),flush=True)
            applied=s.execute_write(append_existing,evidence,works,run_id)
            write(out/'import_receipt.json',dict(counters=applied))
            repeat=s.execute_write(append_existing,evidence,works,run_id)
            assert not any(repeat.values())
            after=counts(s)
            assert before==after
            snapshot(s,out/'after_graph.json')
            b,a=load(out/'before_graph.json'),load(out/'after_graph.json')
            assert b['works']==a['works']
            old={(e['movie_id'],e['work_id']):e['properties'] for e in b['relations']}
            new={(e['movie_id'],e['work_id']):e['properties'] for e in a['relations']}
            assert old.keys()==new.keys() and len(new)==after['BASED_ON']
            for pair, properties in old.items():
                for name,value in properties.items():
                    if name in ('evidence_ids','human_review_ids'):
                        assert set(value)<=set(new[pair][name])
                    elif name=='human_review_evidence_json':
                        assert all(r in json.loads(new[pair][name]) for r in json.loads(value))
                    else:
                        assert new[pair][name]==value
            for e in evidence:
                props=new[e['movie_id'],e['work']['work_id']]
                assert props['human_review_ids'].count(e['review_id'])==1
                assert props['evidence_ids'].count(e['review_id'])==1
                assert json.loads(props['human_review_evidence_json']).count(e)==1
    report=dict(status='complete',run_directory=out.relative_to(ROOT).as_posix(),before_counts=before,after_counts=after,
                imported=applied,repeat_import=repeat,eligible_signed_pairs=24,scope_excluded=1,
                reanchored_same_revision=5,prior_graph_content_preserved=True,original_upload_unchanged=True)
    write(out/'verification.json',report)
    write(OUT/'latest_execution.json',report)
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    main()
