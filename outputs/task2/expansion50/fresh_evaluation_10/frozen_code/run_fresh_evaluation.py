"""Archive frozen methods' predictions and score only approved blind reference labels."""
import argparse
import csv
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

import context_extraction_v2 as contextual
import text_extraction as rules
from evaluation_metrics import adapt_predictions, score, validate_gold
from fresh_evaluation_adapters import context_predictions, qwen_predictions
from graph_io import ROOT
from ingest_development_review import digest, lines, load, read, write
from prepare_fresh_evaluation import OUT, stamp, verify
from prepare_llm_development import SYSTEM, PROMPT_VERSION
from run_ollama_development import ground, local_api, make_payload
from screen_ollama_development import screen


def dataset():
    protocol=verify()
    lock=load(OUT/'dataset_lock.json')
    assert digest(OUT/'freeze.json')==lock['freeze_sha256']
    assert digest(OUT/'documents.jsonl')==lock['documents_sha256']
    assert digest(OUT/'annotation/evaluation_annotation_packet.json')==lock['annotation_packet_sha256']
    docs=read(OUT/'documents.jsonl')
    assert len(docs)==30 and len({d['movie_id'] for d in docs})==10
    return protocol,docs


def make_rules(docs, out, registry):
    movies=defaultdict(list)
    wanted={d['movie_id'] for d in docs}
    with (ROOT/'outputs/task1/movies_nodes.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['tconst'] in wanted:
                r['year']=int(float(r['year']))
                movies[r['tconst']].append(r)
    assert set(movies)==wanted and all(len(m)==1 for m in movies.values())
    old=rules.validate_registry(read(OUT/'baseline_registry.jsonl'))
    excluded=load(OUT/'non_novel_types.json')
    evidence={}
    for method in ('baseline','improved','context'):
        extract=(contextual.extract if method=='context' else lambda d:rules.extract_candidates(d,method))
        raw, resolved, adapted=[],[],[]
        for d in docs:
            candidates=extract(d)
            raw.extend(candidates)
            if method=='context':
                rows=[contextual.resolve(c,d,registry,movies,docs,'fresh-context',excluded) for c in candidates]
                adapted.append(context_predictions(d,rows))
            else:
                rows=[rules.resolve_candidate(c,d,old,movies,'fresh-'+method) for c in candidates]
                for r in rows:
                    rules.validate_evidence(r,d)
                adapted.append(adapt_predictions(d,rows))
            resolved.extend(rows)
        folder=out/method
        lines(folder/'raw_candidates.jsonl',raw)
        lines(folder/'evidence.jsonl',resolved)
        lines(folder/'entity_relation_predictions.jsonl',adapted)
        evidence[method]=resolved
        print(method,len(raw),'candidates',flush=True)
    return evidence['context']


def request_for(group):
    payload=dict(movie_id=group[0]['movie_id'],movie_title=group[0]['movie_title'],movie_year=group[0]['movie_year'],
                 documents=[{k:d[k] for k in ('document_id','text','content_scope','source_revision_url')} for d in group])
    rid=hashlib.sha256(json.dumps([PROMPT_VERSION,payload],ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return dict(request_id='llm-fresh-request:sha256:'+rid,prompt_version=PROMPT_VERSION,system_prompt=SYSTEM,user_payload=payload)


def make_qwen(docs, out, registry, context, model):
    assert json.loads(local_api('/api/version'))['version']==model['ollama_version']
    tags=json.loads(local_api('/api/tags'))['models']
    assert any(m['name']==model['name'] and m['digest']==model['digest'] for m in tags), 'Frozen local model is unavailable.'
    groups=defaultdict(list)
    for d in docs:
        groups[d['movie_id']].append(d)
    index=defaultdict(list)
    for r in context:
        index[r['document_id']].append(r)
    predictions={'qwen':[],'qwen_rule_screened':[]}
    for mid,group in groups.items():
        request=request_for(group)
        payload,aliases=make_payload(request)
        expected={k:v for k,v in model['decoding'].items() if k not in ('think','structured_output')}
        assert payload['model']==model['name'] and payload['options']==expected and payload['think']==model['decoding']['think']
        folder=out/'qwen'/mid
        folder.mkdir(parents=True,exist_ok=True)
        meta=dict(request=request,payload=payload,aliases=aliases,model=model)
        req=folder/'request.json'
        if req.exists():
            assert load(req)==meta
        else:
            write(req,meta)
        raw=folder/'raw_response.json'
        if not raw.exists():
            raw.write_bytes(local_api('/api/chat',payload))
        reply=load(raw)
        if not reply.get('done') or reply.get('done_reason')=='length':
            raise ValueError('Incomplete response for '+mid+'; retain original and retry only the frozen request.')
        grounded, fixes, checks=screen(json.loads(reply['message']['content']),aliases,request,index,ground)
        write(folder/'grounded_response.json',grounded)
        write(folder/'offset_reanchoring.json',fixes)
        write(folder/'record_screening.json',checks)
        doc_outputs={d['document_id']:d for d in grounded['documents']}
        for d in group:
            for name in predictions:
                predictions[name].append(qwen_predictions(d,doc_outputs[d['document_id']],registry,checks['records'],
                                                          hybrid=name=='qwen_rule_screened'))
        print('QWEN',mid,'documents',len(group),'invalid relation records',checks['invalid_relations'],flush=True)
    for name,rows in predictions.items():
        lines(out/name/'entity_relation_predictions.jsonl',rows)


def predict():
    protocol,docs=dataset()
    assert not (OUT/'predictions_lock.json').exists(), 'Predictions already locked.'
    out=OUT/'predictions'
    registry=read(OUT/'context_registry.jsonl')
    context=make_rules(docs,out,registry)
    make_qwen(docs,out,registry,context,protocol['model'])
    paths={}
    for name in protocol['methods']:
        p=out/name/'entity_relation_predictions.jsonl'
        assert {d['document_id'] for d in read(p)}=={d['document_id'] for d in docs}
        paths[name]=p.relative_to(OUT).as_posix()
    files={p.relative_to(OUT).as_posix():digest(p) for p in out.rglob('*') if p.is_file()}
    write(OUT/'predictions_lock.json',dict(frozen_at_utc=stamp(),dataset_lock_sha256=digest(OUT/'dataset_lock.json'),
          files=files,prediction_paths=paths,reference_labels_read=False))
    print('PREDICTIONS LOCKED: 5 methods, same 30 passages; no reference labels read.',flush=True)


def evaluate(gold_path):
    protocol,docs=dataset()
    lock=load(OUT/'predictions_lock.json')
    assert digest(OUT/'dataset_lock.json')==lock['dataset_lock_sha256']
    for path,sha in lock['files'].items():
        assert digest(OUT/path)==sha
    gold=read(gold_path)
    by_id={g['document_id']:g for g in gold}
    assert len(by_id)==len(gold)==30 and set(by_id)=={d['document_id'] for d in docs}
    for d in docs:
        validate_gold(by_id[d['document_id']],d)
    out=OUT/'scoring'/digest(gold_path)
    out.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(gold_path,out/'reference_gold.jsonl')
    results={}
    for name in protocol['methods']:
        result,details=score(read(OUT/lock['prediction_paths'][name]),gold)
        results[name]=result
        lines(out/(name+'_matching.jsonl'),details)
    write(out/'metrics.json',dict(scored_at_utc=stamp(),prediction_lock_sha256=digest(OUT/'predictions_lock.json'),
                                  human_reference_sha256=digest(gold_path),results=results))
    print('SCORED',out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--predict',action='store_true')
    group.add_argument('--gold',type=Path)
    a=p.parse_args()
    predict() if a.predict else evaluate(a.gold)
