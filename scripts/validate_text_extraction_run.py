"""Replay archived extraction and matching without Neo4j or model calls."""
import hashlib
import csv
import importlib.util
import json
from pathlib import Path
from graph_io import ROOT

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x]
def validate(run_dir):
    meta=json.loads((run_dir/'run.json').read_text(encoding='utf-8'))
    for name,digest in meta['code_files'].items():
        assert sha(run_dir/name)==digest, 'Archived code hash mismatch'
    assert sha(run_dir/'rules.json')==meta['prompt_or_rule_sha256']
    assert sha(run_dir/'input_documents.jsonl')==meta['input_hashes']['documents']
    assert sha(run_dir/'input_work_registry.jsonl')==meta['input_hashes']['registry']
    assert sha(run_dir/'raw_candidates.jsonl')==meta['raw_output_sha256']
    assert sha(run_dir/'evidence.jsonl')==meta['evidence_sha256']
    spec=importlib.util.spec_from_file_location('archived_text_extraction',run_dir/'text_extraction.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    variant=meta['settings']['variant']
    assert json.loads((run_dir/'rules.json').read_text(encoding='utf-8'))['cues']==module.RULES[variant]
    docs=rows(run_dir/'input_documents.jsonl')
    registry=module.validate_registry(rows(run_dir/'input_work_registry.jsonl'))
    movies=json.loads((run_dir/'movie_identity_snapshot.json').read_text(encoding='utf-8'))
    raw=[r for d in docs for r in module.extract_candidates(d,variant)]
    assert raw==rows(run_dir/'raw_candidates.jsonl'), 'Raw output replay differs'
    docmap={d['document_id']:d for d in docs}
    replay=[]
    for candidate in raw:
        doc=docmap[candidate['document_id']]
        r=module.resolve_candidate(candidate,doc,registry,movies,meta['run_id'])
        module.validate_evidence(r,doc);replay.append(r)
    assert replay==rows(run_dir/'evidence.jsonl'), 'Matching replay differs'
    decision_counts={}
    for status,filename in [('accepted','accepted_results.csv'),('rejected','rejected_candidates.csv'),('unresolved','unresolved_matches.csv')]:
        with (run_dir/filename).open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f)
            assert reader.fieldnames and 'decision_reason' in reader.fieldnames
            exported=list(reader)
        expected={r['evidence_id'] for r in replay if r['status']==status}
        assert len(exported)==len(expected)
        assert {r['evidence_id'] for r in exported}==expected
        assert all(r['status']==status and r['decision_reason'] for r in exported)
        decision_counts[status]=len(exported)
    assert sum(decision_counts.values())==len(raw), 'Candidates not partitioned completely'
    return dict(run_id=meta['run_id'],variant=variant,hashes_valid=True,exact_raw_replay=True,
        exact_evidence_replay=True,span_validation=True,decision_files_valid=True,decision_counts=decision_counts,candidates=len(raw),
        accepted=sum(r['status']=='accepted' for r in replay),
        graph_or_model_calls_during_replay=0)
def main():
    latest=json.loads((ROOT/'outputs/task2/latest_run.json').read_text(encoding='utf-8'))
    reports=[validate(ROOT/'outputs/task2/runs'/x['run_id']) for x in latest['results']]
    report=dict(batch_id=latest['batch_id'],runs=reports,passed=True)
    (ROOT/'outputs/task2/run_validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()

