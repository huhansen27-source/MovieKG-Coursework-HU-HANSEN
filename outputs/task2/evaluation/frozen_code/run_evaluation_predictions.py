"""Freeze untouched held-out predictions for both methods before human correction."""
import hashlib,json,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
from graph_io import ROOT
from prepare_evaluation import OUT,check_frozen,read,sha,dump
from evaluation_metrics import adapt_predictions
from validate_text_extraction_run import validate

def main():
    freeze=check_frozen()
    lock=json.loads((OUT/'dataset_lock.json').read_text(encoding='utf-8'))
    documents=ROOT/lock['evaluation_file']
    assert sha(documents)==lock['evaluation_sha256']
    if (OUT/'predictions_lock.json').exists():
        raise SystemExit('Evaluation predictions already frozen. Score the stored outputs; do not overwrite or tune.')
    output=OUT/'predictions'
    if (output/'latest_run.json').exists():raise ValueError('Existing prediction run needs explicit provenance review.')
    command=[sys.executable,str(ROOT/'scripts/run_text_extraction.py'),'--documents',str(documents),
        '--registry',str(OUT/'frozen_work_registry.jsonl'),'--output-dir',str(output),'--offline']
    subprocess.run(command,check=True)
    latest=json.loads((output/'latest_run.json').read_text(encoding='utf-8'))
    docs=read(documents)
    methods=[];validation=[]
    for method in latest['results']:
        run_dir=output/'runs'/method['run_id']
        validation.append(validate(run_dir))
        evidence=read(run_dir/'evidence.jsonl')
        adapted=[adapt_predictions(d,[r for r in evidence if r['document_id']==d['document_id']]) for d in docs]
        path=run_dir/'entity_relation_predictions.jsonl'
        path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in adapted),encoding='utf-8')
        # Freeze every actual extraction and matching artifact, including empty files.
        artifacts={p.name:sha(p) for p in run_dir.iterdir() if p.is_file()}
        methods.append(dict(variant=method['variant'],run_id=method['run_id'],
            run_directory=run_dir.relative_to(ROOT).as_posix(),prediction_path=path.relative_to(ROOT).as_posix(),
            artifact_hashes=artifacts,raw_candidates=method['raw_candidates'],
            accepted=method['accepted'],rejected=method['rejected'],unresolved_candidates=method['unresolved'],
            entity_mentions=sum(len(p['entities']) for p in adapted),
            textual_relations=sum(len(p['relations']) for p in adapted),
            unresolved_entity_mentions=sum(e.get('canonical_id') is None for p in adapted for e in p['entities'])))
    document=dict(frozen_at_utc=datetime.now(timezone.utc).isoformat(),freeze_sha256=sha(OUT/'freeze.json'),
        dataset_lock_sha256=sha(OUT/'dataset_lock.json'),evaluation_sha256=sha(documents),
        status='raw_and_adapted_predictions_frozen_before_human_correction',methods=methods)
    dump(OUT/'predictions_lock.json',document)
    dump(output/'run_validation.json',dict(batch_id=latest['batch_id'],runs=validation,passed=True))
    print('EVALUATION_PREDICTIONS_FROZEN; human gold not read.',flush=True)
    for method in methods:
        print(method['variant'],'entities',method['entity_mentions'],'text relations',method['textual_relations'],
            'unresolved entities',method['unresolved_entity_mentions'],flush=True)
if __name__=='__main__':main()

