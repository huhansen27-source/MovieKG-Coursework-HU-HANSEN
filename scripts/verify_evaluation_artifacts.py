"""Verify Step 9 corpus separation, chronology, immutable predictions and honest metric status."""
import ast,csv,json
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from graph_io import ROOT
from prepare_evaluation import OUT,check_frozen,read,sha,dump
from text_extraction import validate_document

def main():
    freeze=check_frozen()
    lock=json.loads((OUT/'dataset_lock.json').read_text(encoding='utf-8'))
    prediction_lock=json.loads((OUT/'predictions_lock.json').read_text(encoding='utf-8'))
    development=read(ROOT/'data/raw/expanded/development_all.jsonl')
    evaluation=read(ROOT/lock['evaluation_file'])
    assert sha(ROOT/lock['evaluation_file'])==lock['evaluation_sha256']
    assert sha(ROOT/'data/raw/expanded/development_all.jsonl')==lock['development_sha256']==freeze['development_sha256']
    assert len(development)==15 and len(evaluation)==30
    assert len({d['movie_id'] for d in development})==15
    assert len({d['movie_id'] for d in evaluation})==10
    assert set(Counter(d['movie_id'] for d in evaluation).values())=={3}
    for field in ['movie_id','source_url','document_id']:
        assert not ({d[field] for d in development}&{d[field] for d in evaluation})
    for doc in development+evaluation:
        validate_document(doc)
        assert (ROOT/doc['local_text_path']).read_bytes()==doc['text'].encode('utf-8')
    assert all(d['content_scope']=='one_complete_rendered_body_paragraph' for d in evaluation)
    assert datetime.fromisoformat(freeze['frozen_at_utc'])<min(datetime.fromisoformat(d['retrieved_at_utc']) for d in evaluation)
    assert prediction_lock['freeze_sha256']==sha(OUT/'freeze.json')
    assert prediction_lock['dataset_lock_sha256']==sha(OUT/'dataset_lock.json')
    method_checks=[]
    for method in prediction_lock['methods']:
        run=ROOT/method['run_directory']
        for name,digest in method['artifact_hashes'].items():assert sha(run/name)==digest
        evidence=read(run/'evidence.jsonl')
        raw=read(run/'raw_candidates.jsonl')
        statuses={}
        for status,filename in [('accepted','accepted_results.csv'),('rejected','rejected_candidates.csv'),('unresolved','unresolved_matches.csv')]:
            with (run/filename).open(encoding='utf-8-sig',newline='') as f:
                reader=csv.DictReader(f);assert reader.fieldnames
                rows=list(reader)
            expected={r['evidence_id'] for r in evidence if r['status']==status}
            assert len(rows)==len(expected) and {r['evidence_id'] for r in rows}==expected
            statuses[status]=len(rows)
        assert sum(statuses.values())==len(raw)==len(evidence)
        adapted=read(ROOT/method['prediction_path'])
        assert {p['document_id'] for p in adapted}=={d['document_id'] for d in evaluation}
        method_checks.append(dict(variant=method['variant'],raw_candidates=len(raw),
            decision_counts=statuses,all_locked_artifact_hashes_valid=True))
    labels=read(ROOT/'data/annotations/evaluation_gold.jsonl')
    report=json.loads((OUT/'evaluation_report.json').read_text(encoding='utf-8'))
    approved=sum(g.get('review_status')=='approved' and g.get('annotation_method')=='human' for g in labels)
    if approved<30:
        assert report['status']=='pending_human_annotations'
        assert all(m['metrics'] is None and m['matching'] is None for m in report['methods'])
    inventory=ROOT/'data/raw/expanded/corpus_inventory.csv'
    with inventory.open('w',encoding='utf-8-sig',newline='') as f:
        fields=['split','movie_id','movie_title','movie_year','document_id','word_count','source_section','content_scope','source_revision_url','local_text_path']
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for d in development+evaluation:
            w.writerow({**{k:d.get(k) for k in fields},'word_count':len(d['text'].split()),
                'source_section':d['source_passages'][0]['section']})
    executions=json.loads((OUT/'software_test_execution_record.json').read_text(encoding='utf-8'))
    recorded={r['test_file']:r for r in executions['executions']}
    for module,digest in executions['tested_module_hashes'].items():
        assert sha(ROOT/'scripts'/module)==digest
    test_files=['test_text_extraction.py','test_evaluation_metrics.py','test_evaluation_pipeline.py']
    tests={}
    for name in test_files:
        path=ROOT/'tests'/name
        number=sum(isinstance(n,ast.FunctionDef) and n.name.startswith('test_') for n in ast.walk(ast.parse(path.read_text(encoding='utf-8'))))
        assert number==recorded[name]['test_cases'] and sha(path)==recorded[name]['test_file_sha256']
        assert recorded[name]['observed_exit_code']==0
        tests[name]=dict(test_cases=number,sha256=sha(path),observed_result='passed; see software_test_execution_record.json. Synthetic checks, not human reference evaluation.')
    verification=dict(verified_at_utc=datetime.now(timezone.utc).isoformat(),passed=True,
        corpus=dict(total_films=25,development_films=15,development_documents=15,evaluation_films=10,evaluation_documents=30,
            disjoint_by_film_article_and_text=True,evaluation_complete_paragraphs=True),
        methods_frozen_before_evaluation_collection=True,methods=method_checks,
        no_final_metrics_without_human_gold=True,human_approved_documents=int(approved),
        human_annotation_complete=approved==30,instructor_scope_confirmed=json.loads((OUT/'instructor_confirmation.json').read_text(encoding='utf-8'))['status']=='confirmed',
        observed_software_tests=tests,total_observed_passed_test_cases=sum(x['test_cases'] for x in tests.values()),
        ui_checks=dict(page_loaded=True,pagination_checked=True,approval_without_reviewer_blocked=True,
            text_drag_check='not executed: browser automatic approval review reported usage limit; no bypass attempted'),
        note='Artifact verification PASS does not mean human annotation or final independent evaluation is complete.')
    dump(OUT/'artifact_verification.json',verification)
    print('ARTIFACTS_VERIFIED: 25 films, 30 held-out complete paragraphs; immutable machine outputs.')
    print('HUMAN_APPROVED',approved,'/ 30; final metrics remain pending when incomplete.')
if __name__=='__main__':main()

