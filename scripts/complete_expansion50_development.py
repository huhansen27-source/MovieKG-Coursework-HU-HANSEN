"""Collect missing development paragraphs from original pinned revisions; never access evaluation articles."""
import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from graph_io import ROOT
from collect_expanded_corpus import paragraphs, select
from text_extraction import validate_document
from prepare_evaluation import check_frozen

BASE = ROOT / 'data/raw/expansion50/development'


def read(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def complete(d):
    return 'complete' in d['content_scope'] and 'paragraph' in d['content_scope'] and 'short' not in d['content_scope']


def main():
    check_frozen()
    with (ROOT / 'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig', newline='') as file:
        manifest = list(csv.DictReader(file))
    development = {m['movie_id']: m for m in manifest if m['split'] == 'development'}
    evaluation = {m['movie_id'] for m in manifest if m['split'] == 'evaluation'}
    original = read(BASE / 'documents_available.jsonl')
    docs = list(original)
    seen = {d['document_id'] for d in docs}
    cache = BASE / 'source_cache'
    cache.mkdir(parents=True, exist_ok=True)
    receipts, errors = [], []
    for mid, m in development.items():
        existing = [d for d in docs if d['movie_id'] == mid]
        needed = max(0, 3 - sum(complete(d) for d in existing))
        if not needed:
            continue
        assert mid not in evaluation and existing
        original_doc = existing[0]
        revision_url = original_doc['source_revision_url']
        revision = re.search(r'[?&]oldid=(\d+)', revision_url).group(1)
        saved = cache / (mid + '_' + revision + '.json')
        try:
            if saved.exists():
                response = json.loads(saved.read_text(encoding='utf-8'))
                fetched_at = (cache / (mid + '_' + revision + '_receipt.json'))
                stamp = json.loads(fetched_at.read_text(encoding='utf-8'))['retrieved_at_utc']
            else:
                endpoint = 'https://en.wikipedia.org/w/api.php?' + urlencode(dict(action='parse', oldid=revision, prop='text|revid', format='json'))
                with urlopen(Request(endpoint, headers={'User-Agent': 'MovieKG-Coursework/1.0 (educational development corpus)'}), timeout=25) as stream:
                    response = json.load(stream)
                assert response['parse']['revid'] == int(revision)
                stamp = datetime.now(timezone.utc).isoformat()
                write(saved, response)
                write(cache / (mid + '_' + revision + '_receipt.json'), dict(retrieved_at_utc=stamp, api_url=endpoint, source_revision_url=revision_url))
            assert response['parse']['revid'] == int(revision)
            items = paragraphs(response['parse']['text']['*'], 'https://en.wikipedia.org')
            selected = select(items, 'evaluation')  # Structural selector only; document split remains development.
            # For an existing full lead, prefer the missing Plot/Production contexts.
            if any(complete(d) for d in existing):
                selected = [p for p in selected if p['section'] != 'Lead'] + [p for p in selected if p['section'] == 'Lead']
            pool = selected + [p for p in items if p not in selected and not any(x in p['section'].casefold() for x in ['reference', 'external link', 'cast'])]
            added = []
            for p in pool:
                if len(added) == needed:
                    break
                text = p['text']
                sha = hashlib.sha256(text.encode()).hexdigest()
                did = 'doc:sha256:' + sha
                if did in seen:
                    continue
                path = BASE / 'texts' / (sha + '.txt')
                path.write_bytes(text.encode('utf-8'))
                doc = dict(document_id=did, movie_id=mid, movie_title=m['title'], movie_year=int(m['year']),
                           source_url=original_doc['source_url'], source_revision_url=revision_url,
                           source_revision_id=revision, title=response['parse']['title'], publisher='Wikipedia',
                           attribution='Wikipedia contributors', retrieved_at=stamp[:10], retrieved_at_utc=stamp,
                           local_text_path=path.relative_to(ROOT).as_posix(), text_sha256=sha, text=text,
                           split='development', language='en', content_scope='one_complete_rendered_body_paragraph',
                           source_passages=[dict(section=p['section'], source_locator='eligible paragraph index ' + str(p['eligible_paragraph_index']), local_start=0, local_end=len(text))],
                           body_links=p['body_links'], source_revision_scope='publisher_revision_url',
                           license='CC-BY-SA-4.0', license_url='https://creativecommons.org/licenses/by-sa/4.0/',
                           attribution_notice='Wikipedia contributors, ' + response['parse']['title'] + '; ' + revision_url + '; CC BY-SA 4.0.',
                           collection_policy='Development-only structural completion: first eligible Lead/Plot/Production contexts, then eligible non-cast/non-reference fallback; existing exact text hashes excluded. No extraction cues or predictions select paragraphs.',
                           annotation_status='not_human_annotated', transformation='Citation superscripts removed and whitespace collapsed by the existing structural collector; paragraph wording otherwise retained.')
                validate_document(doc)
                docs.append(doc)
                seen.add(did)
                added.append(did)
            assert len(added) == needed, 'Not enough distinct eligible paragraphs.'
            receipts.append(dict(movie_id=mid, source_revision_url=revision_url, added_document_ids=added, source_cache=saved.relative_to(ROOT).as_posix(), retrieved_at_utc=stamp))
            print('COLLECTED', mid, len(added), flush=True)
        except Exception as exc:
            errors.append(dict(movie_id=mid, error_type=type(exc).__name__, error=str(exc),
                               retry_after=exc.headers.get('Retry-After') if hasattr(exc, 'headers') else None))
            print('COLLECTION_ERROR', mid, type(exc).__name__, flush=True)
    assert not {d['movie_id'] for d in docs} & evaluation
    assert all(d['split'] == 'development' for d in docs)
    for d in docs:
        validate_document(d)
        assert (ROOT / d['local_text_path']).read_bytes() == d['text'].encode()
    (BASE / 'documents_complete.jsonl').write_text(''.join(json.dumps(d, ensure_ascii=False) + '\n' for d in docs), encoding='utf-8')
    inventory = [dict(movie_id=mid, title=m['title'], complete_paragraphs=sum(complete(d) for d in docs if d['movie_id'] == mid),
                      excerpt_documents=sum(not complete(d) for d in docs if d['movie_id'] == mid)) for mid, m in development.items()]
    status = dict(status='complete' if not errors and all(m['complete_paragraphs'] == 3 for m in inventory) else 'incomplete',
                  films=len(development), complete_paragraphs=sum(complete(d) for d in docs), excerpt_documents=sum(not complete(d) for d in docs),
                  total_documents=len(docs), newly_collected_documents=len(docs) - len(original), inventory=inventory,
                  collection_receipts=receipts, errors=errors, evaluation_texts_accessed=False, graph_writes=False,
                  caveat='The 15 newly added development films retain previously reviewed paragraph selections with no retained body links; the 15 original development films use structural completion with links. Cohort sampling and link availability differ; development counts are not independent accuracy estimates.')
    write(BASE / 'completion_report.json', status)
    if status['status'] != 'complete':
        raise RuntimeError('Development collection incomplete; see completion_report.json.')
    assert len(docs) == 96 and sum(complete(d) for d in docs) == 90
    print('COMPLETE: 30 development films, 90 full paragraphs plus 6 retained excerpt documents.', flush=True)


if __name__ == '__main__':
    main()
