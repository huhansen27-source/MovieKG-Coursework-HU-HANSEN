"""Score frozen baseline/improved predictions only against completed human gold.

Pending annotation produces null final metrics and exit status 2. This command
never regenerates or repairs predictions and never calls Neo4j or a model.
"""
import argparse,csv,json,shutil
from datetime import datetime,timezone
from pathlib import Path
from graph_io import ROOT
from prepare_evaluation import OUT,check_frozen,read,sha,dump
from evaluation_metrics import score,validate_gold

def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--gold',type=Path,default=ROOT/'data/annotations/evaluation_gold.jsonl')
    args=p.parse_args();check_frozen()
    dataset=json.loads((OUT/'dataset_lock.json').read_text(encoding='utf-8'))
    prediction_lock=json.loads((OUT/'predictions_lock.json').read_text(encoding='utf-8'))
    assert prediction_lock['dataset_lock_sha256']==sha(OUT/'dataset_lock.json')
    assert prediction_lock['freeze_sha256']==sha(OUT/'freeze.json')
    assert sha(ROOT/dataset['evaluation_file'])==dataset['evaluation_sha256']
    docs=read(ROOT/dataset['evaluation_file']);docmap={d['document_id']:d for d in docs}
    methods=[]
    for method in prediction_lock['methods']:
        run_dir=ROOT/method['run_directory']
        for name,digest in method['artifact_hashes'].items():
            if sha(run_dir/name)!=digest:raise ValueError('Uncorrected prediction artifact changed: '+name)
        methods.append((method,read(ROOT/method['prediction_path'])))
    gold=read(args.gold)
    if len(gold)!=len(docs) or {g['document_id'] for g in gold}!=set(docmap):
        raise ValueError('Human gold must cover the locked documents exactly once.')
    pending=[g['document_id'] for g in gold if not (g.get('review_status')=='approved'
        and g.get('annotation_method')=='human' and (g.get('reviewer') or '').strip() and g.get('reviewed_at_utc'))]
    report=dict(scored_at_utc=datetime.now(timezone.utc).isoformat(),
        status='pending_human_annotations' if pending else 'computed_pending_instructor_scope_confirmation',
        scope_confirmation=json.loads((OUT/'instructor_confirmation.json').read_text(encoding='utf-8'))['status'],
        evaluation_documents=len(docs),human_approved_documents=len(docs)-len(pending),
        pending_document_ids=pending,gold_file=str(args.gold.resolve()),gold_sha256=sha(args.gold),
        method_freeze_sha256=sha(OUT/'freeze.json'),predictions_lock_sha256=sha(OUT/'predictions_lock.json'),
        methods=[],graph_or_model_calls=0,
        note='Prediction counts are not accuracy. No final numerical metrics are emitted before all human documents are approved.')
    if report['scope_confirmation']=='confirmed' and not pending:report['status']='computed'
    if not pending:
        for g in gold:validate_gold(g,docmap[g['document_id']])
        directory=OUT/'scoring_runs'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'_'+sha(args.gold)[:8])
        directory.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(args.gold,directory/'human_gold.jsonl')
        coverage=dict(reference_mentions=sum(len(g['entities']) for g in gold),
            reference_mentions_with_resolved_ids=sum(bool(e.get('canonical_id')) for g in gold for e in g['entities']))
        report['reference_identity_coverage']=coverage
        for method,predictions in methods:
            result,details=score(predictions,gold)
            result.update(variant=method['variant'],run_id=method['run_id'])
            report['methods'].append(result)
            with (directory/(method['variant']+'_matching_details.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                fields=['document_id','label','start','end','mention','predicted_id','gold_id','result']
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(details)
        dump(directory/'evaluation_report.json',report)
    else:
        for method,predictions in methods:
            report['methods'].append(dict(variant=method['variant'],run_id=method['run_id'],
                metrics=None,matching=None,prediction_counts=dict(entity_mentions=method['entity_mentions'],
                    textual_relations=method['textual_relations'],raw_candidates=method['raw_candidates'],
                    unresolved_entity_mentions=method['unresolved_entity_mentions'])))
    dump(OUT/'evaluation_report.json',report)
    lines=['# Independent Evaluation Status','',
        'Status: '+report['status'],f"Human-approved passages: {report['human_approved_documents']} / {len(docs)}.",
        'Instructor confirmation: '+report['scope_confirmation']+'.','',
        'Both methods use the same locked evaluation texts, movie snapshot, development-only registry and fixed scoring policy. Raw machine outputs are frozen before human correction.','']
    if pending:
        lines+=['Final entity and grounded-relation Precision, Recall and F1: pending human annotation.',
            'Entity-matching correctness: pending human annotation. Unresolved prediction counts are retained in the prediction manifest; they are not accuracy measurements.',
            '', 'Complete data/annotations/evaluation_gold.jsonl using the blinded annotation packet, then rerun scripts/evaluate_extraction.py. Do not change frozen rules or predictions.']
    else:
        lines+=['| Method | Entity P | Entity R | Entity F1 | Grounded relation P | Grounded relation R | Grounded relation F1 | Text relation F1 | Correct matches | Unresolved predicted mentions |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for r in report['methods']:
            e=r['metrics']['entities'];rel=r['metrics']['relations'];text=r['metrics']['text_relations'];m=r['matching']
            lines.append(f"| {r['variant']} | {e['precision']:.4f} | {e['recall']:.4f} | {e['f1']:.4f} | {rel['precision']:.4f} | {rel['recall']:.4f} | {rel['f1']:.4f} | {text['f1']:.4f} | {m['correct']} | {m['unresolved_total']} |")
        lines+=['','See JSON for TP/FP/FN, per-type scores, matching denominators, excluded uncertain reference identities and relation identity-coverage limitations. Human gold and per-mention matching decisions are versioned under scoring_runs/.']
    lines+=['','This purposive 25-film sample and 30-passage held-out subset are proposed coursework sizes; scope approval must be recorded from actual instructor feedback. No claim of broad film-domain generalization is made.']
    (OUT/'evaluation_report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('EVALUATION_STATUS',report['status'],'human approved',report['human_approved_documents'],'of',len(docs),flush=True)
    if pending:raise SystemExit(2)
if __name__=='__main__':main()

