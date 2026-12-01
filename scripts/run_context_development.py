"""Run and exactly replay contextual development rules with pinned entity reference data."""
import csv
import importlib.util
import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from graph_io import ROOT
from ingest_development_review import read, load, write, lines, digest
from prepare_evaluation import check_frozen
import context_extraction_v2 as method

OUT = ROOT / 'outputs/task2/expansion50/context_development_v2'


def prepare_registry():
    registry = read(ROOT / 'data/processed/work_registry_expansion50_development_v1.jsonl')
    lookup = {w['work_id']:w for w in registry}
    exclusions = []
    for r in read(ROOT / 'outputs/task2/expansion50/human_review_28/human_review_overlay.jsonl'):
        entity = r['work_candidate']
        if r['decision']=='Reject' and entity['type'].startswith('\u975e\u865a\u6784'):
            exclusions.append(dict(title=entity['title'],author=entity['author'],kind='nonfiction',
                                   source='human-reviewed development entity type; not a movie/relation answer key'))
        if r['decision']!='Accept':
            continue
        w = lookup[r['work']['work_id']]
        for key,canonical in [('aliases','title'),('author_aliases','author')]:
            w.setdefault(key,[])
            if entity[canonical]!=w[canonical] and entity[canonical] not in w[key]:
                w[key].append(entity[canonical])
        if entity['year']:
            assert not w.get('publication_year') or w['publication_year']==entity['year']
            w['publication_year']=entity['year']
    return registry,exclusions


def main():
    check_frozen()
    docs = read(ROOT / 'data/raw/expansion50/development/documents_complete.jsonl')
    assert len(docs)==96 and all(d['split']=='development' for d in docs)
    registry, exclusions = prepare_registry()
    movies = {}
    wanted = {d['movie_id'] for d in docs}
    with (ROOT / 'outputs/task1/movies_nodes.csv').open(encoding='utf-8-sig',newline='') as file:
        for r in csv.DictReader(file):
            if r['tconst'] in wanted:
                r['year']=int(float(r['year']))
                movies.setdefault(r['tconst'],[]).append(r)
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid.uuid4().hex[:8]
    out = OUT / 'runs' / run_id
    out.mkdir(parents=True,exist_ok=False)
    lines(out / 'input_documents.jsonl',docs)
    lines(out / 'input_work_registry.jsonl',registry)
    write(out / 'input_non_novel_types.json',exclusions)
    write(out / 'movie_snapshot.json',movies)
    raw = [c for d in docs for c in method.extract(d)]
    lines(out / 'raw_candidates.jsonl',raw)
    docmap = {d['document_id']:d for d in docs}
    evidence = [method.resolve(c,docmap[c['document_id']],registry,movies,docs,run_id,exclusions) for c in raw]
    lines(out / 'evidence.jsonl',evidence)
    fields = ['document_id','movie_id','work_id','work_title','work_author','cue','work_mention','passage_text','status','decision_reason','matching_route','evidence_id','assertion_id']
    for status,name in [('accepted','accepted_results.csv'),('rejected','rejected_candidates.csv'),('unresolved','unresolved_matches.csv')]:
        with (out / name).open('w',encoding='utf-8-sig',newline='') as f:
            writer = csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader()
            writer.writerows(e for e in evidence if e['status']==status)
    for name in ['context_extraction_v2.py','text_extraction.py']:
        (out / name).write_bytes((ROOT / 'scripts' / name).read_bytes())
    spec = importlib.util.spec_from_file_location('replayed_context_method',out / 'context_extraction_v2.py')
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    assert [c for d in docs for c in module.extract(d)]==raw
    assert [module.resolve(c,docmap[c['document_id']],registry,movies,docs,run_id,exclusions) for c in raw]==evidence
    pairs = {(e['movie_id'],e['work_id']) for e in evidence if e['status']=='accepted'}
    review = read(ROOT / 'outputs/task2/expansion50/human_review_28/human_review_overlay.jsonl')
    seed = {(r['movie_id'],r['work']['work_id']) for r in review if r['decision']=='Accept'}
    protected = []
    for r in review:
        if r['decision']=='Unresolved':
            matching = [e for e in evidence if e['document_id']==r['document_id'] and e['cue_start']>=next(c['cue_start'] for c in raw if c['document_id']==r['document_id'])]
            # Record all candidates in that document; other direct claims could remain valid.
            protected.append(dict(review_item=r['review_item'],document_id=r['document_id'],decisions=[dict(cue=e['cue'],status=e['status'],reason=e['decision_reason']) for e in matching]))
    counts = dict(Counter(e['status'] for e in evidence))
    report = dict(status='development_run_complete',run_id=run_id,run_directory=out.relative_to(ROOT).as_posix(),
                  method_version=method.VERSION,documents=96,development_films=30,raw_candidates=len(raw),decisions=counts,
                  distinct_accepted_pairs=len(pairs),human_positive_seed_pair_overlap=len(pairs&seed),human_positive_seed_pairs=len(seed),
                  positive_overlap_is_not_recall=True,exact_replay_passed=True,
                  unresolved_reason_counts=dict(Counter(e['decision_reason'] for e in evidence if e['status']=='unresolved')),
                  protected_uncertain_examples=protected,graph_import_performed=False,llm_calls=0,evaluation_texts_accessed=False,
                  controlled_comparison=False,
                  changes='Sentence segmentation, cue vocabulary, contextual movie/work matching and development entity reference enrichment all changed. Do not attribute any gain to one isolated component.',
                  metrics=None,limitations='Development only. Seed positives are incomplete and are used for tuning. No independent precision/recall/F1 or superiority claim.',
                  hashes={name:digest(out/name) for name in ['input_documents.jsonl','input_work_registry.jsonl','input_non_novel_types.json','movie_snapshot.json','raw_candidates.jsonl','evidence.jsonl','context_extraction_v2.py','text_extraction.py']})
    write(out / 'run.json',report)
    write(OUT / 'latest_run.json',report)
    print(json.dumps(report,ensure_ascii=True,indent=2),flush=True)


if __name__=='__main__':
    main()
