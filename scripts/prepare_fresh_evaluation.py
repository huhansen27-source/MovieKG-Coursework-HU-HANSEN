"""Freeze the new ten-film evaluation, then collect and package it without predictions."""
import argparse
import csv
import hashlib
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import unquote, urlencode

from graph_io import ROOT
from ingest_development_review import digest, load, lines, read, write
from import_human_signoff_45 import verify_frozen
from collect_expanded_corpus import fetch, paragraphs, select
from text_extraction import validate_document
from build_annotation_page import main as build_annotation

BASE = ROOT/'outputs/task2/expansion50'
OUT = BASE/'fresh_evaluation_10'
PAGES = {
    'tt10655524':'It_Ends_with_Us_(film)', 'tt13186604':'Uglies_(film)',
    'tt9466114':'The_Idea_of_You_(film)', 'tt26736843':'The_Watchers_(film)',
    'tt10245072':"Salem's_Lot_(2024_film)", 'tt12810074':'Nightbitch_(film)',
    'tt29439114':'The_Room_Next_Door', 'tt20194882':'Lonely_Planet_(film)',
    'tt31434639':'Warfare_(film)', 'tt7737800':'Woman_of_the_Hour',
}
CODE = ['prepare_fresh_evaluation.py','run_fresh_evaluation.py','fresh_evaluation_adapters.py',
        'context_extraction_v2.py','text_extraction.py','evaluation_metrics.py','collect_expanded_corpus.py',
        'run_ollama_development.py','prepare_llm_development.py','screen_ollama_development.py',
        'ingest_development_review.py','import_human_signoff_45.py','prepare_evaluation.py',
        'build_annotation_page.py','graph_io.py']


def stamp():
    return datetime.now(timezone.utc).isoformat()


def freeze():
    verify_frozen()
    assert not (OUT/'freeze.json').exists() and not (OUT/'captures').exists()
    OUT.mkdir(parents=True,exist_ok=True)
    with (ROOT/'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    held = [r for r in rows if r['split']=='evaluation' and r['origin']=='human_confirmed_new_candidate']
    assert len(held)==10 and {r['movie_id'] for r in held}==set(PAGES)
    choices = [dict(movie_id=r['movie_id'],movie_title=r['title'],movie_year=int(r['year']),
                    wikipedia_page=PAGES[r['movie_id']]) for r in held]
    current = load(BASE/'context_development_v2/latest_run.json')
    ctx = ROOT/current['run_directory']
    model_run = load(BASE/'llm_development/ollama_runs/20261107T071156610620Z/run.json')
    assert len(model_run['results'])==30
    model = dict(name=model_run['model'],digest=model_run['model_metadata']['digest'],
                 ollama_version=model_run['ollama_version'],decoding=model_run['decoding'],
                 provider='local_ollama',server_profile='loopback; flash attention; Q8 KV cache; single parallel request')
    write(OUT/'protocol.json',dict(
        version='fresh-exact-spans-v1',development_films=30,fresh_evaluation_films=10,fresh_documents=30,
        historical_evaluation_excluded=True,choices=choices,model=model,
        methods=['baseline','improved','context','qwen','qwen_rule_screened'],
        selection='For each pinned article, first eligible lead, plot and production paragraphs. Use the unchanged structural selector fallback when sections are absent. No selection by adaptation cues.',
        entity_score='Exact typed spans: document, Movie or novel Work, inclusive start and exclusive end in Unicode code points.',
        text_relation_score='Exact textual Movie-to-novel Work endpoint spans and BASED_ON direction.',
        grounded_relation_score='Text relation plus correct canonical movie and Work IDs; reference pairs with unresolved IDs are counted separately.',
        identity_policy='Fixed development registries only. Novel identities not in the registry can stay unresolved; no gold-to-prediction linking or evaluation-derived registry additions.',
        qwen_policy='Retain original server response and per-record verbatim grounding. Qwen scores supported novel relations with valid endpoints; screened Qwen additionally requires same-passage contextual rule agreement.',
        failure_policy='Invalid spans are excluded individually and counted. Any failed request/document envelope blocks complete aggregate scoring until the same frozen request is rerun.',
        reference_policy='Blind human review. All documents require sign-off, including explicit negative confirmation. Do not expose any predictions in the annotation packet.',
        training_and_tuning='No new evaluation text, prediction or label may be used to revise these methods. Further changes require a distinct benchmark.',
        sampling_limits='Purposive sample, one publisher, not representative of all movies. Earlier evaluated films are a separate historical comparison.'))
    pinned = {'baseline_registry.jsonl': ROOT/'outputs/task2/evaluation/frozen_work_registry.jsonl',
              'context_registry.jsonl': ctx/'input_work_registry.jsonl',
              'non_novel_types.json': ctx/'input_non_novel_types.json',
              'annotation_guidelines.md': ROOT/'docs/evaluation_annotation_guidelines.md'}
    for name,source in pinned.items():
        shutil.copyfile(source,OUT/name)
    for name in CODE:
        dest=OUT/'frozen_code'/name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT/'scripts'/name,dest)
    record=dict(frozen_at_utc=stamp(),fresh_evaluation_prose_accessed_before_freeze=False,
                code_hashes={n:digest(OUT/'frozen_code'/n) for n in CODE},
                file_hashes={n:digest(OUT/n) for n in ['protocol.json',*pinned]},
                movie_snapshot_sha256=digest(ROOT/'outputs/task1/movies_nodes.csv'),
                development_sha256=digest(ROOT/'data/raw/expansion50/development/documents_complete.jsonl'))
    write(OUT/'freeze.json',record)
    print('FROZEN: fresh ten-film roster, code, registries, Qwen configuration and scoring.',flush=True)


def verify():
    verify_frozen()
    f=load(OUT/'freeze.json')
    for name,sha in f['code_hashes'].items():
        assert digest(ROOT/'scripts'/name)==digest(OUT/'frozen_code'/name)==sha, name
    for name,sha in f['file_hashes'].items():
        assert digest(OUT/name)==sha, name
    assert digest(ROOT/'outputs/task1/movies_nodes.csv')==f['movie_snapshot_sha256']
    assert digest(ROOT/'data/raw/expansion50/development/documents_complete.jsonl')==f['development_sha256']
    return load(OUT/'protocol.json')


def capture(choice):
    data, response_sha = fetch(choice['wikipedia_page'])
    html = data['text']
    mid, page, rev = choice['movie_id'],data['title'],str(data['revid'])
    ids=sorted(set(re.findall(r'imdb\.com/title/(tt\d+)',html)))
    if mid not in ids:
        raise ValueError('Expected film IMDb ID not in the chosen article: '+mid)
    url='https://en.wikipedia.org/wiki/'+page.replace(' ','_')
    pinned='https://en.wikipedia.org/w/index.php?'+urlencode(dict(title=page,oldid=rev))
    retrieved=stamp()
    docs=[]
    for i, part in enumerate(select(paragraphs(html,url),'evaluation'),1):
        text=part['text']+'\n'
        sha=hashlib.sha256(text.encode()).hexdigest()
        target=OUT/'texts'/f'{mid}_{i}.txt'
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            assert target.read_bytes()==text.encode()
        else:
            target.write_bytes(text.encode())
        docs.append(dict(document_id='doc:sha256:'+sha,movie_id=mid,movie_title=choice['movie_title'],
                         movie_year=choice['movie_year'],title=page,publisher='Wikipedia',
                         attribution='Wikipedia contributors',source_url=url,source_revision_url=pinned,
                         source_revision_id=rev,retrieved_at_utc=retrieved,retrieved_at=retrieved[:10],
                         text=text,text_sha256=sha,local_text_path=target.relative_to(ROOT).as_posix(),
                         split='evaluation',language='en',content_scope='one_complete_rendered_body_paragraph',
                         source_passages=[dict(section=part['section'],source_locator='eligible rendered paragraph '+str(part['eligible_paragraph_index']),
                                               local_start=0,local_end=len(part['text']))],
                         body_links=part['body_links'],observed_imdb_ids=ids,source_api_response_sha256=response_sha,
                         license='CC-BY-SA-4.0',license_url='https://creativecommons.org/licenses/by-sa/4.0/',
                         changes='Removed rendered citations/markup and normalized whitespace; complete paragraphs, no rewriting.'))
    return docs


def collect():
    protocol=verify()
    if (OUT/'dataset_lock.json').exists():
        raise SystemExit('Dataset already locked.')
    docs=[]
    for choice in protocol['choices']:
        dest=OUT/'captures'/(choice['movie_id']+'.json')
        group=load(dest) if dest.exists() else capture(choice)
        assert len(group)==3 and {d['movie_id'] for d in group}=={choice['movie_id']}
        if not dest.exists():
            write(dest,group)
        docs.extend(group)
        print('PINNED',choice['movie_id'],'revision',group[0]['source_revision_id'],'3 paragraphs',flush=True)
    dev=read(ROOT/'data/raw/expansion50/development/documents_complete.jsonl')
    old_lock=load(ROOT/'outputs/task2/evaluation/dataset_lock.json')
    old=read(ROOT/old_lock['evaluation_file'])
    article=lambda d:unquote(d['source_url']).replace('_',' ').casefold()
    assert len(docs)==len({d['document_id'] for d in docs})==30
    assert Counter(d['movie_id'] for d in docs)=={mid:3 for mid in PAGES}
    for key in (lambda d:d['movie_id'],lambda d:d['document_id'],article):
        assert not {key(d) for d in docs}&{key(d) for d in dev+old}
    for d in docs:
        validate_document(d)
        assert (ROOT/d['local_text_path']).read_bytes()==d['text'].encode()
        assert d['retrieved_at_utc']>=load(OUT/'freeze.json')['frozen_at_utc']
    path=OUT/'documents.jsonl'
    lines(path,docs)
    annotation_dir=OUT/'annotation'
    annotation_dir.mkdir(exist_ok=True)
    blank=[dict(document_id=d['document_id'],text_sha256=d['text_sha256'],review_status='pending',
                reviewer=None,reviewed_at_utc=None,annotation_method=None,entities=[],relations=[],
                no_entities_confirmed=False,no_positive_relations_confirmed=False,notes='') for d in docs]
    lines(annotation_dir/'gold_pending.jsonl',blank)
    write(annotation_dir/'evaluation_annotation_packet.json',[dict(**d,annotation=a) for d,a in zip(docs,blank)])
    build_annotation(annotation_dir,OUT/'context_registry.jsonl')
    write(OUT/'dataset_lock.json',dict(locked_at_utc=stamp(),freeze_sha256=digest(OUT/'freeze.json'),
        documents_sha256=digest(path),annotation_packet_sha256=digest(annotation_dir/'evaluation_annotation_packet.json'),
        films=10,documents=30,disjoint_from_development_and_old_evaluation=True))
    print('LOCKED: 10 fresh films, 30 passages; prediction-blind annotation ready.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('action',choices=['freeze','collect','check'])
    action=parser.parse_args().action
    {'freeze':freeze,'collect':collect,'check':verify}[action]()
