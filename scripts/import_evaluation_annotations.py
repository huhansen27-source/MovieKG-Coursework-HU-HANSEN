"""Validate and version human annotation exports without changing predictions."""
import argparse,json,shutil
from datetime import datetime,timezone
from pathlib import Path
from graph_io import ROOT
from prepare_evaluation import OUT,check_frozen,read,sha
from evaluation_metrics import validate_gold

def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('--file',type=Path,required=True)
    args=p.parse_args();check_frozen()
    lock=json.loads((OUT/'dataset_lock.json').read_text(encoding='utf-8'))
    docs={d['document_id']:d for d in read(ROOT/lock['evaluation_file'])}
    labels=read(args.file)
    if len(labels)!=len(docs) or {g['document_id'] for g in labels}!=set(docs):
        raise ValueError('Import must preserve all 30 locked document IDs.')
    for g in labels:validate_gold(g,docs[g['document_id']],require_approved=g.get('review_status')=='approved')
    target=ROOT/'data/annotations/evaluation_gold.jsonl'
    if args.file.resolve()!=target.resolve():
        history=target.parent/'history';history.mkdir(exist_ok=True)
        if target.exists():
            backup=history/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'_'+sha(target)[:8]+'.jsonl')
            shutil.copyfile(target,backup)
        shutil.copyfile(args.file,target)
    approved=sum(g.get('review_status')=='approved' for g in labels)
    print('HUMAN_ANNOTATION_IMPORT_VALID',approved,'approved;',len(labels)-approved,'pending.')
    print('Next: python scripts/evaluate_extraction.py')
if __name__=='__main__':main()

