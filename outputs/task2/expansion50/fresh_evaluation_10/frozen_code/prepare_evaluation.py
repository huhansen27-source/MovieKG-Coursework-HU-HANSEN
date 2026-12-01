"""Freeze methods before held-out collection, then lock corpus and blank human packet."""
import argparse,csv,hashlib,json,shutil
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import unquote
from graph_io import ROOT
from text_extraction import validate_document
from evaluation_metrics import POLICY_VERSION

OUT=ROOT/'outputs/task2/evaluation'
FROZEN=['text_extraction.py','run_text_extraction.py','evaluation_metrics.py','evaluate_extraction.py',
    'run_evaluation_predictions.py','collect_expanded_corpus.py','prepare_evaluation.py',
    'validate_text_extraction_run.py','graph_io.py']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return [json.loads(x) for x in p.read_text(encoding='utf-8-sig').splitlines() if x]
def dump(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def check_frozen():
    freeze=json.loads((OUT/'freeze.json').read_text(encoding='utf-8'))
    for name,digest in freeze['code_hashes'].items():
        if sha(ROOT/'scripts'/name)!=digest:raise ValueError('Frozen code changed: '+name)
        if sha(OUT/'frozen_code'/name)!=digest:raise ValueError('Archived frozen code changed: '+name)
    assert sha(OUT/'frozen_work_registry.jsonl')==freeze['registry_sha256']
    assert sha(ROOT/'outputs/task1/movies_nodes.csv')==freeze['movie_snapshot_sha256']
    assert sha(OUT/'protocol.json')==freeze['protocol_sha256']
    assert sha(ROOT/'docs/evaluation_annotation_guidelines.md')==freeze['annotation_guidelines_sha256']
    assert sha(OUT/'annotation_guidelines_frozen.md')==freeze['annotation_guidelines_sha256']
    return freeze

def freeze():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'freeze.json').exists():raise SystemExit('Already frozen; do not overwrite.')
    if (ROOT/'data/raw/expanded/evaluation.jsonl').exists():
        raise ValueError('Held-out data already collected; this cannot be a pre-collection freeze.')
    plan=ROOT/'data/raw/expanded/collection_plan.json'
    development=ROOT/'data/raw/expanded/development_all.jsonl'
    registry=ROOT/'data/processed/work_registry_development_v2.jsonl'
    assert len({d['movie_id'] for d in read(development)})==15
    protocol=dict(version=POLICY_VERSION,instructor_confirmation='pending',total_films=25,
        development_films=15,evaluation_films=10,evaluation_passages=30,
        selection=json.loads(plan.read_text(encoding='utf-8'))['passage_selection'],
        comparison='Only adaptation-cue vocabulary changes. Guards, candidate spans, matching registry, movie snapshot and scoring policy are identical.',
        entity_task='Exact typed mention detection for Movie and literary-novel Work. Include named titles, clear descriptive noun phrases and clear Movie/Work coreference. Annotate all eligible mentions, not only detector outputs. Exclude people, fictional characters, poems, nonfiction, series as such and other non-novel objects.',
        spans='Python Unicode code points, start inclusive/end exclusive. Minimal full referential noun phrase including identifying title/year/author modifiers; exclude trailing casting/plot/screenplay clauses. Named titles include their actual displayed title text. Pronouns only when a film or novel referent is clear.',
        prediction_adapter='Cue endpoints are mention predictions; metadata-only names are excluded. Explicit novel signal or resolved novel identity is required for Work. Locally negated/hypothetical mentions may still be entities. Positive unlinked relations require accepted decisions or novel-supported work-identity ambiguity; ambiguous movie subjects/relative-film clauses do not assert relations.',
        entity_metrics='Micro precision/recall/F1 with exact document, type and mention offsets; also report Movie/Work separately.',
        relation_metrics='Primary relations metrics require BASED_ON direction, exact typed endpoint mentions and correct resolved canonical IDs. Unlinked endpoint-span text_relations metrics are an additional diagnostic. References with unresolved IDs are excluded only from grounded relation scoring, with exclusion counts reported.',
        matching_metrics='Correct, incorrect-resolved, unresolved-checked and all checked predicted mentions. A resolved prediction without a matching gold span is incorrect. Gold spans with uncertain identity are excluded from matching accuracy and counted. Also report total predicted unresolved mentions and reference identity coverage.',
        zero_denominator_policy='Precision/recall/F1 and matching accuracy use 0.0 for zero denominators in completed scoring only. Pending annotations produce null metrics, never synthetic zeros.',
        independence='Split by film and source article. No evaluation-text-driven tuning or registry additions. Human annotation is blinded to predictions; source and movie metadata remain available. A future method change requires new independent hold-out data.',
        review='Every document requires actual human reviewer, timestamp and approved annotation_method=human. Blank arrays are not reference labels until explicitly reviewed. Do not relabel machine output as human gold.',
        provenance='Archive untouched raw detector output, decisions, entity/relation predictions and checksums before human correction. Snapshot each completed human gold version on scoring.',
        sampling_limitations='Purposive 25-film coursework sample, one publisher, not representative of all movies. Existing five development documents remain short excerpts. Teacher confirmation of scale/sample/materials is pending.')
    dump(OUT/'protocol.json',protocol)
    archive=OUT/'frozen_code';archive.mkdir()
    hashes={}
    for name in FROZEN:
        path=ROOT/'scripts'/name
        hashes[name]=sha(path);shutil.copyfile(path,archive/name)
    shutil.copyfile(registry,OUT/'frozen_work_registry.jsonl')
    shutil.copyfile(ROOT/'docs/evaluation_annotation_guidelines.md',OUT/'annotation_guidelines_frozen.md')
    document=dict(frozen_at_utc=datetime.now(timezone.utc).isoformat(),status='frozen_before_heldout_collection',
        code_hashes=hashes,registry_path='outputs/task2/evaluation/frozen_work_registry.jsonl',
        registry_sha256=sha(registry),movie_snapshot_sha256=sha(ROOT/'outputs/task1/movies_nodes.csv'),
        development_sha256=sha(development),collection_plan_sha256=sha(plan),
        protocol_sha256=sha(OUT/'protocol.json'),
        annotation_guidelines_sha256=sha(ROOT/'docs/evaluation_annotation_guidelines.md'),
        heldout_text_seen_for_tuning=False)
    dump(OUT/'freeze.json',document)
    dump(OUT/'instructor_confirmation.json',dict(status='pending',confirmed_by=None,confirmed_at=None,
        proposed=dict(total_films=25,development_films=15,evaluation_films=10,evaluation_passages=30),
        notes='No instructor confirmation has been received; do not mark this scope approved.'))
    print('METHODS_FROZEN before evaluation collection',flush=True)

def dataset():
    freeze=check_frozen()
    development=read(ROOT/'data/raw/expanded/development_all.jsonl')
    target=ROOT/'data/raw/expanded/evaluation.jsonl';docs=read(target)
    expected={x['movie_id'] for x in json.loads((ROOT/'data/raw/expanded/collection_plan.json').read_text(encoding='utf-8'))['choices']['evaluation']}
    assert len(docs)==30 and set(Counter(d['movie_id'] for d in docs).values())=={3}
    assert {d['movie_id'] for d in docs}==expected
    assert not ({d['movie_id'] for d in docs}&{d['movie_id'] for d in development})
    normalize=lambda d:unquote(d['source_url']).replace('_',' ').casefold()
    assert not ({normalize(d) for d in docs}&{normalize(d) for d in development})
    assert not ({d['document_id'] for d in docs}&{d['document_id'] for d in development})
    assert len({d['document_id'] for d in docs})==30
    for d in development+docs:
        validate_document(d)
        assert (ROOT/d['local_text_path']).read_bytes()==d['text'].encode('utf-8')
    lock=dict(locked_at_utc=datetime.now(timezone.utc).isoformat(),freeze_sha256=sha(OUT/'freeze.json'),
        evaluation_file=target.relative_to(ROOT).as_posix(),evaluation_sha256=sha(target),
        development_sha256=sha(ROOT/'data/raw/expanded/development_all.jsonl'),
        total_films=25,development_films=15,evaluation_films=10,evaluation_passages=30,
        splits_disjoint_by_film_article_and_text=True,
        documents=[dict(document_id=d['document_id'],movie_id=d['movie_id'],text_sha256=d['text_sha256'],
            source_revision_url=d['source_revision_url'],local_text_path=d['local_text_path']) for d in docs])
    if (OUT/'dataset_lock.json').exists():raise SystemExit('Dataset lock exists; preserve it.')
    dump(OUT/'dataset_lock.json',lock)
    annotation_dir=ROOT/'data/annotations';annotation_dir.mkdir(exist_ok=True)
    gold=annotation_dir/'evaluation_gold.jsonl'
    if gold.exists():raise ValueError('Refusing to replace existing human annotations.')
    blank=[dict(document_id=d['document_id'],text_sha256=d['text_sha256'],review_status='pending',
        reviewer=None,reviewed_at_utc=None,annotation_method=None,entities=[],relations=[],
        no_entities_confirmed=False,no_positive_relations_confirmed=False,notes='') for d in docs]
    gold.write_text(''.join(json.dumps(x)+'\n' for x in blank),encoding='utf-8')
    packet=[dict(**d,annotation=label) for d,label in zip(docs,blank)]
    dump(annotation_dir/'evaluation_annotation_packet.json',packet)
    print('DATASET_LOCKED: 25 films; 15 development; 10 held-out; 30 pending-human passages.')
def main():
    p=argparse.ArgumentParser(__doc__);p.add_argument('action',choices=['freeze','dataset','check'])
    args=p.parse_args()
    if args.action=='freeze':freeze()
    elif args.action=='dataset':dataset()
    else:check_frozen();print('FROZEN_INPUTS_VALID')
if __name__=='__main__':main()

