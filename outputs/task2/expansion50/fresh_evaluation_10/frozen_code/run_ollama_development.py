"""Run the saved development requests against a local Ollama model; never write Neo4j."""
import argparse
import copy
import http.client
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from ingest_development_review import load, read, write, lines, digest
from prepare_evaluation import check_frozen
from prepare_llm_development import OUT, validate_response
from screen_ollama_development import rule_index, screen

MODEL = 'qwen3.5:9b'
OPTIONS = dict(temperature=0, seed=42, num_ctx=8192, num_predict=3600)


def local_api(path, payload=None):
    client = http.client.HTTPConnection('127.0.0.1', 11434, timeout=300)
    try:
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        client.request('GET' if body is None else 'POST', path, body,
                       {'Content-Type': 'application/json'})
        response = client.getresponse()
        raw = response.read()
        if response.status != 200:
            raise RuntimeError(f'Ollama HTTP {response.status}: {raw[:300]!r}')
        return raw
    finally:
        client.close()


def shape(properties):
    return dict(type='object', properties=properties, required=list(properties), additionalProperties=False)


def schema(movie_id, ids):
    nullable = dict(type=['string', 'null'])
    offset = dict(type=['integer', 'null'])
    span = dict(start=offset, end=offset, text=dict(type='string'))
    doc_id = dict(enum=ids)
    entity = shape(dict(entity_type=dict(enum=['Movie','Work']), **span,
                        canonical_title=nullable, author=nullable, kind=nullable))
    relation = shape(dict(relation_type=dict(enum=['BASED_ON']), status=dict(enum=['supported','uncertain','negated']),
                          subject_movie_id=dict(enum=[movie_id,None]), work_title=nullable, work_author=nullable,
                          work_kind=dict(enum=['novel','nonfiction','poem','short_story','play','series','other','unknown',None]),
                          qualifier=dict(enum=['based_on','loosely_based_on',None]), evidence=shape(span),
                          identity_context=dict(type='array', items=shape(dict(document_id=doc_id, **span)))))
    return shape(dict(movie_id=dict(enum=[movie_id]), documents=dict(type='array', minItems=len(ids), maxItems=len(ids),
                      items=shape(dict(document_id=doc_id, entities=dict(type='array',items=entity),
                                       relations=dict(type='array',items=relation))))))


def make_payload(request):
    payload = copy.deepcopy(request['user_payload'])
    aliases = {}
    for i, doc in enumerate(payload['documents'], 1):
        alias = f'd{i}'
        aliases[alias] = doc['document_id']
        doc['document_id'] = alias
    system = request['system_prompt'] + ('\nUse the short document IDs supplied here. '
             'Copy evidence and mention text exactly, including punctuation. If uncertain about numeric '
             'offsets, set both start and end to null; a local program can locate a unique exact quote. '
             'Do not omit a document. Include textually relevant mentions and avoid duplicate spans.')
    return dict(model=MODEL, stream=False, think=False, keep_alive='2m', options=OPTIONS,
                format=schema(payload['movie_id'], list(aliases)), messages=[dict(role='system',content=system),
                dict(role='user',content=json.dumps(payload,ensure_ascii=False,separators=(',',':')))]), aliases


def ground(response, aliases, request):
    """Re-anchor only unique verbatim spans. Never repair wording or infer a relation."""
    result = copy.deepcopy(response)
    docs = {d['document_id']: d for d in request['user_payload']['documents']}
    corrections = []

    def anchor(span, doc_id):
        source = docs[doc_id]['text']
        start, end, quote = span['start'], span['end'], span['text']
        if type(start) is int and type(end) is int and 0 <= start < end <= len(source) and source[start:end] == quote:
            return
        positions = [m.start() for m in re.finditer(r'(?='+re.escape(quote)+r')', source)] if quote else []
        if len(positions) != 1:
            raise ValueError('Quote does not match saved text.' if not positions else
                             'Quote occurs more than once and the supplied offset is invalid.')
        a = positions[0]
        corrections.append(dict(document_id=doc_id, original=[start,end], grounded=[a,a+len(quote)], text=quote))
        span['start'], span['end'] = a, a+len(quote)

    for item in result['documents']:
        doc_id = item['document_id'] = aliases[item['document_id']]
        for entity in item['entities']:
            anchor(entity,doc_id)
        for relation in item['relations']:
            anchor(relation['evidence'],doc_id)
            for context in relation['identity_context']:
                context['document_id'] = aliases[context['document_id']]
                anchor(context,context['document_id'])
    return result, corrections, validate_response(result,request)


def main():
    p = argparse.ArgumentParser(__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--movie-id', action='append')
    group.add_argument('--all',action='store_true')
    group.add_argument('--replay-run',type=Path,action='append')
    p.add_argument('--reuse-run',type=Path,action='append',default=[])
    args = p.parse_args()
    check_frozen()
    batch_path = OUT/'requests.jsonl'
    assert digest(batch_path)==load(OUT/'preparation_report.json')['requests_sha256']
    batch = read(batch_path)
    sources = {}
    for path in (args.replay_run or args.reuse_run):
        archived = load(path/'run.json')
        for r in archived['results']:
            folder = path/r['movie_id']
            if (folder/'raw_response.json').exists():
                sources[r['request_id']] = (folder,archived)
    chosen = [r for r in batch if args.all or r['user_payload']['movie_id'] in (args.movie_id or []) or
              (args.replay_run and r['request_id'] in sources)]
    if args.movie_id and {r['user_payload']['movie_id'] for r in chosen} != set(args.movie_id):
        p.error('Every requested movie must be in the development batch.')
    if not chosen:
        p.error('No saved responses to replay.')
    if args.replay_run:
        first = sources[chosen[0]['request_id']][1]
        version, model = first['ollama_version'], first['model_metadata']
    else:
        version = json.loads(local_api('/api/version'))['version']
        model = next((m for m in json.loads(local_api('/api/tags'))['models'] if m['name']==MODEL),None)
    if model is None:
        p.error('The exact local model tag must be installed before running; no pull is attempted.')
    rules, rule_archive = rule_index(chosen)
    out = OUT/'ollama_runs'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    manifest = dict(model=MODEL,model_metadata=model,ollama_version=version,provider='local_ollama',
                    decoding=dict(**OPTIONS,think=False,structured_output=True),scope='development_only',
                    requests_sha256=digest(batch_path),requests_planned=len(chosen),results=[],graph_import_performed=False,
                    screen_version='per-record-source-screen-v1',rule_archive=rule_archive,
                    replay_only=bool(args.replay_run))
    write(out/'run.json',manifest)
    print('LOCAL_MODEL',MODEL,'OLLAMA',version,'OUTPUT',out,flush=True)
    for request in chosen:
        mid = request['user_payload']['movie_id']
        target = out/mid
        target.mkdir()
        payload, aliases = make_payload(request)
        recorded_request = dict(request_id=request['request_id'],document_aliases=aliases,payload=payload)
        write(target/'request.json',recorded_request)
        start = time.monotonic()
        summary = dict(movie_id=mid,request_id=request['request_id'],status='started')
        try:
            old = sources.get(request['request_id'])
            if old and (old[1]['model_metadata']['digest'] != model['digest'] or
                        old[1]['ollama_version'] != version or load(old[0]/'request.json') != recorded_request):
                if args.replay_run:
                    raise ValueError('Archived request, runtime or model differs.')
                old = None
            if old:
                raw = (old[0]/'raw_response.json').read_bytes()
                summary['response_source'] = 'archived_raw'
                summary['reused_from'] = str(old[0])
            else:
                raw = local_api('/api/chat',payload)
                summary['response_source'] = 'new_inference'
            (target/'raw_response.json').write_bytes(raw)
            response = json.loads(raw)
            summary.update(elapsed_seconds=round(time.monotonic()-start,3), done_reason=response.get('done_reason'),
                           prompt_tokens=response.get('prompt_eval_count'),output_tokens=response.get('eval_count'))
            if response.get('done_reason')=='length' or not response.get('done'):
                raise ValueError('Incomplete model response.')
            grounded, corrections, checks = screen(json.loads(response['message']['content']),aliases,request,rules,ground)
            write(target/'grounded_response.json',grounded)
            write(target/'offset_reanchoring.json',corrections)
            write(target/'record_screening.json',checks)
            summary.update(status='screened_with_record_errors' if checks['invalid_entities'] or checks['invalid_relations']
                           else 'screened',reanchored_spans=len(corrections),
                           **{k:v for k,v in checks.items() if k!='records'})
            relations = [r for d in grounded['documents'] for r in d['relations']]
            summary['relation_status_counts'] = {k:sum(r['status']==k for r in relations) for k in ['supported','uncertain','negated']}
        except (ValueError,KeyError,AssertionError,TypeError,OSError,RuntimeError,http.client.HTTPException) as exc:
            summary.update(status='needs_review',error_type=type(exc).__name__,error=str(exc),elapsed_seconds=round(time.monotonic()-start,3))
        write(target/'validation.json',summary)
        manifest['results'].append(summary)
        write(out/'run.json',manifest)
        print(json.dumps(summary,ensure_ascii=True),flush=True)
    pointer = 'latest_ollama_screen_replay.json' if args.replay_run else 'latest_ollama_run.json'
    write(OUT/pointer,dict(run_directory=out.relative_to(OUT).as_posix(),**manifest))
    if any(r['status']=='needs_review' for r in manifest['results']):
        raise SystemExit(1)


if __name__=='__main__':
    main()
