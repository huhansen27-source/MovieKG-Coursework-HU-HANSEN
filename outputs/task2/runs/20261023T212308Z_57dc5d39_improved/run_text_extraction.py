"""Run rule baseline/improvement, preserve raw outputs, and match identities.

No Neo4j writes. Default matching checks the current graph; --offline uses
the recorded Task 1 snapshot only and records this limitation explicitly.
"""
import csv
import hashlib
import json
from datetime import datetime,timezone
from pathlib import Path
import platform
import shutil
import uuid
from neo4j import GraphDatabase
from graph_io import ROOT,parser,password,statistics
from text_extraction import RULES,VERSION,extract_candidates,resolve_candidate,validate_document,validate_registry,validate_evidence

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]

def save_jsonl(path,rows):
    path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')

CSV_FIELDS=['movie_mention','work_mention','relation_type','document_id','passage_text','movie_id','work_id',
    'work_title','work_author','status','decision_reason','source_url','source_revision_url',
    'passage_start','passage_end','cue','movie_mention_origin','run_id','evidence_id','assertion_id']

def save_csv(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=CSV_FIELDS,extrasaction='ignore')
        w.writeheader();w.writerows(rows)

def main():
    p=parser(__doc__)
    p.add_argument('--documents',type=Path,default=ROOT/'data/raw/documents.jsonl')
    p.add_argument('--registry',type=Path,default=ROOT/'data/processed/work_registry.jsonl')
    p.add_argument('--movie-snapshot',type=Path,default=ROOT/'outputs/task1/movies_nodes.csv')
    p.add_argument('--output-dir',type=Path,default=ROOT/'outputs/task2')
    p.add_argument('--variant',choices=['baseline','improved','both'],default='both')
    p.add_argument('--offline',action='store_true')
    args=p.parse_args()
    docs=load_jsonl(args.documents)
    if len({d['document_id'] for d in docs})!=len(docs):
        raise ValueError('Duplicate document IDs; disambiguate input contexts before running.')
    for doc in docs:
        validate_document(doc)
        saved=ROOT/doc['local_text_path']
        if saved.read_bytes()!=doc['text'].encode('utf-8'):
            raise ValueError('Document record differs from saved text bytes.')
    registry=validate_registry(load_jsonl(args.registry))
    anchor_ids={d.get('movie_id') for d in docs}
    snapshot={}
    with args.movie_snapshot.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            if r['tconst'] in anchor_ids:
                r['year']=int(float(r['year'])) if r['year'] else None
                snapshot.setdefault(r['tconst'],[]).append(r)
    snapshot_hash=sha(args.movie_snapshot)
    expected=next(r['sha256'] for r in json.loads((ROOT/'outputs/task1/baseline_manifest.json').read_text())['files'] if r['file']=='movies_nodes.csv')
    if args.movie_snapshot.resolve()==(ROOT/'outputs/task1/movies_nodes.csv').resolve() and snapshot_hash!=expected:
        raise ValueError('Task 1 movie snapshot hash differs from baseline manifest.')
    movies=snapshot
    live_check={'performed':False,'basis':'Task 1 exported snapshot only'}
    if not args.offline:
        movies={}
        with GraphDatabase.driver(args.uri,auth=(args.user,password())) as driver:
            with driver.session(database=args.database) as s:
                before=statistics(s)
                result=s.run('MATCH (m:Movie) WHERE m.tconst IN $ids RETURN properties(m) AS movie',ids=sorted(x for x in anchor_ids if x))
                for record in result:
                    m=record['movie'];movies.setdefault(m['tconst'],[]).append(m)
                after=statistics(s)
        live_check=dict(performed=True,database=args.database,basis='Read-only live graph ID/title/year matching',
            counts_before=before,counts_after=after,counts_stable=before==after)
        if before!=after:raise ValueError('Concurrent graph count change; stop writers and rerun.')
    batch_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]
    variants=['baseline','improved'] if args.variant=='both' else [args.variant]
    args.output_dir.mkdir(parents=True,exist_ok=True)
    summaries=[]; all_unresolved=[]
    input_hashes={'documents':sha(args.documents),'registry':sha(args.registry),'movie_snapshot':snapshot_hash}
    code_files=[Path(__file__),Path(__file__).with_name('text_extraction.py')]
    code_hash=hashlib.sha256(b''.join(p.read_bytes() for p in code_files)).hexdigest()
    for variant in variants:
        run_id=batch_id+'_'+variant
        run_dir=args.output_dir/'runs'/run_id
        run_dir.mkdir(parents=True,exist_ok=False)
        started=datetime.now(timezone.utc).isoformat()
        rules_path=run_dir/'rules.json'
        save_json(rules_path,dict(variant=variant,cues=RULES[variant],shared_guards=RULES['shared_guards']))
        # Pin all inputs needed to repeat extraction/matching, including the
        # actually observed anchor movie properties from this read-only run.
        shutil.copyfile(args.documents,run_dir/'input_documents.jsonl')
        shutil.copyfile(args.registry,run_dir/'input_work_registry.jsonl')
        save_json(run_dir/'movie_identity_snapshot.json',movies)
        for code in code_files:shutil.copyfile(code,run_dir/code.name)
        raw=[]
        for doc in docs:raw.extend(extract_candidates(doc,variant))
        raw_path=run_dir/'raw_candidates.jsonl'
        save_jsonl(raw_path,raw)  # Save untouched detector output before matching.
        docmap={d['document_id']:d for d in docs}
        evidence=[]
        for item in raw:
            doc=docmap[item['document_id']]
            record=resolve_candidate(item,doc,registry,movies,run_id)
            validate_evidence(record,doc)
            evidence.append(record)
        save_jsonl(run_dir/'evidence.jsonl',evidence)
        save_csv(run_dir/'extraction_results.csv',evidence)
        accepted=[r for r in evidence if r['status']=='accepted']
        save_csv(run_dir/'accepted_results.csv',accepted)
        unresolved=[r for r in evidence if r['status']=='unresolved']
        rejected=[r for r in evidence if r['status']=='rejected']
        save_csv(run_dir/'unresolved_matches.csv',unresolved)
        save_csv(run_dir/'rejected_candidates.csv',rejected)
        all_unresolved.extend(unresolved)
        summary=dict(variant=variant,run_id=run_id,documents=len(docs),raw_candidates=len(raw),
            accepted=sum(r['status']=='accepted' for r in evidence),rejected=len(rejected),unresolved=len(unresolved),
            distinct_works=len({r['work_id'] for r in evidence if r['status']=='accepted'}),
            evidence_path=(run_dir/'evidence.jsonl').relative_to(ROOT).as_posix() if run_dir.is_relative_to(ROOT) else str(run_dir/'evidence.jsonl'))
        metadata=dict(run_id=run_id,batch_id=batch_id,schema_version='1.0.0',started_at_utc=started,
            completed_at_utc=datetime.now(timezone.utc).isoformat(),method='rule',method_version=VERSION,
            code_version='sha256:'+code_hash,code_files={x.name:sha(x) for x in code_files},
            python_version=platform.python_version(),settings=dict(variant=variant,matching='conservative registry with title/year movie guard',
                sentence_boundary='punctuation within each saved source passage; never stitch separate excerpts'),
            prompt_or_rule_path='rules.json',prompt_or_rule_sha256=sha(rules_path),
            input_document_ids=[d['document_id'] for d in docs],input_hashes=input_hashes,
            input_paths=dict(documents=str(args.documents.resolve()),registry=str(args.registry.resolve()),movie_snapshot=str(args.movie_snapshot.resolve())),
            raw_output_path='raw_candidates.jsonl',raw_output_sha256=sha(raw_path),
            evidence_sha256=sha(run_dir/'evidence.jsonl'),model_name=None,model_version=None,
            document_splits={d['document_id']:d['split'] for d in docs},live_movie_check=live_check,
            graph_import_performed=False,
            review_policy='accepted means automatic evidence/identity guards passed, not human approval; no graph import performed.',
            summary=summary)
        save_json(run_dir/'run.json',metadata)
        summaries.append(summary)
        if variant=='improved' or len(variants)==1:
            for name in ['raw_candidates.jsonl','accepted_results.csv','rejected_candidates.csv']:
                shutil.copyfile(run_dir/name,args.output_dir/name)
            shutil.copyfile(run_dir/'evidence.jsonl',args.output_dir/'evidence.jsonl')
            shutil.copyfile(run_dir/'extraction_results.csv',args.output_dir/'extraction_results.csv')
    save_csv(args.output_dir/'unresolved_matches.csv',all_unresolved)
    comparison=dict(batch_id=batch_id,results=summaries,graph_import_performed=False,only_changed_component='Adaptation cue vocabulary; extraction object boundaries, guards, registry, movie matches and scoring policy are fixed.',
        limitations='Pilot development snippets only; candidate counts are not precision, recall or F1. No held-out human annotations or graph imports in this step.')
    comparisons=args.output_dir/'comparisons'
    comparisons.mkdir(exist_ok=True)
    save_json(comparisons/(batch_id+'.json'),comparison)
    save_json(args.output_dir/'latest_run.json',comparison)
    lines=['# Rule Extraction Development Comparison','',comparison['only_changed_component'],'',
        '| Variant | Documents | Raw candidates | Accepted automatically | Rejected | Unresolved | Distinct works |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for x in summaries:
        lines.append(f"| {x['variant']} | {x['documents']} | {x['raw_candidates']} | {x['accepted']} | {x['rejected']} | {x['unresolved']} | {x['distinct_works']} |")
    lines+=['',comparison['limitations'],'','Run folders retain pinned inputs, exact observed movie properties, code, rules, untouched raw candidates, evidence offsets, source links, hashes and decisions. Top-level CSV/JSONL files are convenience copies; run folders are the authoritative archived outputs. A header-only unresolved_matches.csv means this run had no unresolved candidates, not that arbitrary documents always resolve.']
    (comparisons/(batch_id+'.md')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(comparison,indent=2))
if __name__=='__main__':main()

