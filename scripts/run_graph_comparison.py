"""Run all five questions before and after evidence-backed enrichment of the original graph."""
import csv,hashlib,json
from pathlib import Path
from datetime import datetime,timezone
from neo4j import GraphDatabase
from graph_io import ROOT,parser,password
from import_text_facts import prepare,apply_bundle,check_export,counts,dump,DEFAULT_BUNDLE
from export_task1 import JOBS,sha256
from verify_task1_rebuild import update

FILES=[('Q1','q1_dune_cast_and_crew.cypher'),('Q2','q2_dune_shared_people.cypher'),
       ('Q3','q3_javier_bardem_directors.cypher'),('Q4','q4_villeneuve_literary_adaptations.cypher'),
       ('Q5','q5_dune_shared_novel.cypher')]
def run_questions(s,out):
    out.mkdir(parents=True,exist_ok=True);results={}
    for qid,name in FILES:
        cursor=s.run((ROOT/'queries'/name).read_text(encoding='utf-8-sig'))
        fields=cursor.keys();rows=cursor.data();results[qid]=rows
        with (out/(qid.lower()+'_results.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
            for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()})
        print(out.name,qid,len(rows),'rows',flush=True)
    dump(out/'question_results.json',dict(queried_at_utc=datetime.now(timezone.utc).isoformat(),database=s._config.database,counts=counts(s),results=results))
    return results
def verify_structured(s,out):
    manifest=json.loads((ROOT/'outputs/task1/baseline_manifest.json').read_text())
    entries={x['file']:x for x in manifest['files']};checks=[]
    for kind,name,fields,query in JOBS:
        path=ROOT/'outputs/task1'/name
        assert sha256(path)==entries[name]['sha256'],'Baseline export changed'
        source=hashlib.sha256();graph=hashlib.sha256();a=b=0
        with path.open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                update(source,[row[k] for k in fields],fields);a+=1
        for row in s.run(query):
            update(graph,[row[k] for k in fields],fields);b+=1
        assert a==b==manifest['counts'][kind] and source.digest()==graph.digest(),name+' baseline mismatch'
        checks.append(dict(file=name,rows=b,content_sha256=graph.hexdigest(),exact_baseline_match=True))
        print('Structured preservation',name,b,'rows PASS',flush=True)
    dump(out,dict(checked_at_utc=datetime.now(timezone.utc).isoformat(),passed=True,checks=checks))
    return checks
def validate_answers(before,after,b):
    assert all(before[q]==after[q] for q in ['Q1','Q2','Q3'])
    saved=json.loads((ROOT/'outputs/task1/questions/question_results.json').read_text(encoding='utf-8'))
    saved={x['question_id']:x['results'] for x in saved['questions']}
    assert all(before[q]==saved[q] for q in ['Q1','Q2','Q3'])
    assert not before['Q4'] and not before['Q5']
    movieids={e['movie_id'] for e in b['evidence']}
    with (ROOT/'movie_person_edges.csv').open(encoding='utf-8-sig',newline='') as f:
        source_directed={r['tconst'] for r in csv.DictReader(f) if r['nconst']=='nm0898288' and r['category']=='director'}
    expected={e['movie_id'] for e in b['evidence'] if e['movie_id'] in source_directed}
    assert {r['movie_id'] for r in after['Q4']}==expected
    dune=sorted(e['movie_id'] for e in b['evidence'] if e['work_id']=='work:frank-herbert:dune')
    expected_pairs={(a,c) for i,a in enumerate(dune) for c in dune[i+1:]}
    assert {(r['first_movie_id'],r['second_movie_id']) for r in after['Q5']}==expected_pairs
    staff={}
    with (ROOT/'movie_person_edges.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['tconst'] in dune:staff.setdefault(r['tconst'],set()).add((r['nconst'],r['category']))
    for row in after['Q5']:
        for movie_key,staff_key in [('first_movie_id','first_movie_staff'),('second_movie_id','second_movie_staff')]:
            assert {(p['person_id'],p['role']) for p in row[staff_key]}==staff[row[movie_key]]
    return dict(q1_q3_unchanged=True,q1_q3_match_saved_task1=True,q4_matches_independent_director_source_join=True,q5_matches_shared_work_evidence_and_source_staff=True)
def main():
    p=parser(__doc__);p.add_argument('--output-dir',type=Path,default=ROOT/'outputs/task2/enrichment/execution');a=p.parse_args()
    from local_graph_network import install
    install(a.uri)
    a.output_dir.mkdir(parents=True,exist_ok=True);b=prepare()
    status=a.output_dir/'execution_status.json'
    dump(status,dict(status='connecting',database=a.database,started_at_utc=datetime.now(timezone.utc).isoformat(),facts=b['manifest']['facts']))
    try:
        with GraphDatabase.driver(a.uri,auth=(a.user,password()),connection_timeout=10,telemetry_disabled=True) as driver:
            driver.verify_connectivity()
            with driver.session(database=a.database,fetch_size=10000) as s:
                baseline=json.loads((ROOT/'outputs/task1/baseline_manifest.json').read_text())['counts']
                live=counts(s);assert all(live[k]==v for k,v in baseline.items())
                verify_structured(s,a.output_dir/'structured_before_check.json')
                beforefile=a.output_dir/'before/question_results.json'
                if beforefile.exists():
                    old=json.loads(beforefile.read_text(encoding='utf-8'))
                    assert old['database']==a.database and old['counts']=={**baseline,'Work':0,'BASED_ON':0}
                    before=old['results']
                else:
                    assert live['Work']==0 and live['BASED_ON']==0,'No unexpanded before state: use a separate Task 1 baseline database.'
                    before=run_questions(s,a.output_dir/'before')
                imported=apply_bundle(s,b);dump(a.output_dir/'import_report.json',imported)
                checked=check_export(s,b,a.output_dir/'graph_export')
                repeated=apply_bundle(s,b);dump(a.output_dir/'repeat_import_report.json',repeated)
                assert repeated['counters']=={'nodes_created':0,'relationships_created':0}
                assert repeated['before']==repeated['after']
                after=run_questions(s,a.output_dir/'after')
                validation=validate_answers(before,after,b)
                verify_structured(s,a.output_dir/'structured_after_check.json')
                evidence={e['evidence_id']:e for e in b['evidence']};docmap={d['document_id']:d for d in b['documents']}
                traces=[]
                for row in after['Q4']:
                    e=evidence[row['evidence_id']];d=docmap[e['document_id']]
                    traces.append(dict(movie_id=row['movie_id'],work_id=row['work_id'],evidence_id=e['evidence_id'],source_revision_url=d['source_revision_url'],passage_text=e['passage_text'],context_spans=e['context_spans'],source_run_id=e['run_id']))
                dump(a.output_dir/'q4_evidence_trace.json',traces)
                report=dict(status='complete',completed_at_utc=datetime.now(timezone.utc).isoformat(),database=a.database,
                    before_counts={**baseline,'Work':0,'BASED_ON':0},after_counts=checked['counts'],validation=validation,
                    repeated_import_created_zero=True,questions=[dict(question=q,before_rows=len(before[q]),after_rows=len(after[q]),changed=before[q]!=after[q]) for q,_ in FILES],
                    scope='IMDb principal credits and selected development-text adaptations only; missing adaptation edges do not prove no adaptation exists.',
                    evaluation='Independent held-out metrics unchanged; no evaluation gold facts were imported.')
                dump(a.output_dir/'comparison.json',report);dump(status,report)
                lines=['# Five-Question Before/After Comparison','', '| Question | Before rows | After rows | Interpretation |','| --- | ---: | ---: | --- |']
                explanations={'Q1':'Principal credits unchanged.','Q2':'Shared personnel unchanged.','Q3':'Collaboration paths unchanged.','Q4':'New answers combine IMDb director credits with source-backed novel adaptations.','Q5':'Two films share one Dune Work identity; principal staff retained separately.'}
                for q,_ in FILES:lines.append(f'| {q} | {len(before[q])} | {len(after[q])} | {explanations[q]} |')
                lines+=['','Before Q4/Q5 have no supporting graph facts; zero rows are not negative claims about real adaptations.',
                    'The original structured subgraph matches every baseline record before and after. Reimport creates zero nodes and relationships.',
                    'Q4/Q5 were independently checked against the accepted evidence and original director/staff CSV joins.',
                    'Source-quality exceptions from Task 1 remain documented and unchanged.',
                    'See q4_evidence_trace.json, graph_export and before/after CSV and JSON files.',
                    'Held-out metrics and human gold were not changed or used to generate these graph facts.']
                (a.output_dir/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
                print('ENRICHMENT_AND_FIVE_QUESTION_COMPARISON_COMPLETE',flush=True)
    except Exception as e:
        dump(status,dict(status='incomplete',database=a.database,error_type=type(e).__name__,error=str(e),recorded_at_utc=datetime.now(timezone.utc).isoformat(),note='Consult before/import/export artifacts. No complete result is claimed; rerun after correcting the reported dependency.'))
        raise
if __name__=='__main__':main()

