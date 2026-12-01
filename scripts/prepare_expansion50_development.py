"""Adapt saved development texts to the unchanged extractor contract; no downloads or graph writes."""
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from graph_io import ROOT
from text_extraction import validate_document, validate_registry
from prepare_evaluation import check_frozen

OUT = ROOT / 'data/raw/expansion50/development'


def read(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8-sig').splitlines() if x.strip()]


def save(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')


def main():
    check_frozen()
    with (ROOT / 'data/processed/corpus_manifest_50.csv').open(encoding='utf-8-sig', newline='') as f:
        manifest = list(csv.DictReader(f))
    development = {m['movie_id']: m for m in manifest if m['split'] == 'development'}
    evaluation = {m['movie_id'] for m in manifest if m['split'] == 'evaluation'}
    assert len(development) == 30 and len(evaluation) == 20 and not set(development) & evaluation
    candidates = {m['candidate_id']: m for m in development.values() if m['candidate_id']}
    legacy = read(ROOT / 'data/raw/expanded/development_all.jsonl')
    assert len(legacy) == 15
    docs = list(legacy)
    for p in read(ROOT / 'data/raw/expansion50/reviewed_passages.jsonl'):
        m = candidates[p['Candidate']]
        text = p['Full retained text or labelled excerpt']
        sha = hashlib.sha256(text.encode()).hexdigest()
        assert sha == p['Passage SHA256']
        path = OUT / 'texts' / (sha + '.txt')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode('utf-8'))
        wiki = p['Source URL'].startswith('https://en.wikipedia.org/')
        pinned = p['Revision URL'] or p['Source URL']
        timestamp = datetime.fromisoformat(p['Retrieval UTC']).replace(tzinfo=timezone.utc).isoformat()
        docs.append(dict(document_id='doc:sha256:' + sha, movie_id=m['movie_id'], movie_title=m['title'],
                         movie_year=int(m['year']), source_url=p['Source URL'], source_revision_url=pinned,
                         source_revision_scope='publisher_revision_url' if p['Revision URL'] else 'unversioned_publisher_url; exact retained excerpt pinned only by local text hash',
                         publisher='Wikipedia' if wiki else 'Literary Hub', attribution=p['Attribution and licence'],
                         retrieved_at=timestamp[:10], retrieved_at_utc=timestamp,
                         local_text_path=path.relative_to(ROOT).as_posix(), text_sha256=sha, text=text,
                         split='development', language='en',
                         content_scope='one_complete_rendered_body_paragraph' if p['Passage kind'] == 'complete_article_paragraph' else 'short_verbatim_supplementary_body_excerpt',
                         source_passages=[dict(section=p['Section'], source_locator=p['Passage ID'], local_start=0, local_end=len(text))],
                         original_passage_id=p['Passage ID'], original_candidate_id=p['Candidate'],
                         body_links=[], body_link_status='Not retained in reviewed workbook; no HTML links reconstructed from annotation or model guesses.',
                         license='CC-BY-SA-4.0' if wiki else 'Publisher copyright; brief attributed excerpt',
                         license_url='https://creativecommons.org/licenses/by-sa/4.0/' if wiki else None,
                         annotation_status='not_exhaustively_human_annotated',
                         transformation='Exact saved passage wording and UTF-8 hash preserved; metadata adapted to the existing extraction contract.'))
    assert len(docs) == len({d['document_id'] for d in docs}) == 61
    assert {d['movie_id'] for d in docs} == set(development)
    assert not {d['movie_id'] for d in docs} & evaluation
    for d in docs:
        validate_document(d)
        assert (ROOT / d['local_text_path']).read_bytes() == d['text'].encode()

    registry = read(ROOT / 'data/processed/work_registry_development_v2.jsonl')
    reviewed = read(ROOT / 'data/processed/work_registry_expansion50_reviewed_v1.jsonl')
    by_passage = {d.get('original_passage_id'): d for d in docs if d.get('original_passage_id')}
    for w in reviewed:
        assert w['work_id'] not in {r['work_id'] for r in registry}, 'Reconcile reused identities explicitly.'
        support = [by_passage[pid] for pid in w['supporting_passage_ids']]
        sources = []
        for d in support:
            identifier = dict(url=d['source_revision_url'], scope='film_article_or_publisher_literary_identity_context',
                              passage_sha256=d['text_sha256'], title_qualifier=w['title'], author_qualifier=w['author'], kind_qualifier='novel')
            if identifier not in sources:
                sources.append(identifier)
        registry.append({**w, 'source_identifiers': sources,
                         'supporting_document_ids': [d['document_id'] for d in support],
                         'curation': 'Development gazetteer derived from human-confirmed literary identities; not independent gold or frozen old registry.',
                         'identity_policy': 'Stable reviewed Work ID with title, author, year and explicit saved source context; film article URLs do not identify a standalone novel page.'})
    validate_registry(registry)
    assert len(registry) == 24
    save(OUT / 'documents_available.jsonl', docs)
    save(ROOT / 'data/processed/work_registry_expansion50_development_v1.jsonl', registry)
    inventory = []
    for mid, m in development.items():
        selected = [d for d in docs if d['movie_id'] == mid]
        # Classify historical scope spellings without counting short excerpts as full paragraphs.
        full = sum('complete' in d['content_scope'] and 'paragraph' in d['content_scope'] and 'short' not in d['content_scope'] for d in selected)
        inventory.append(dict(movie_id=mid, movie_title=m['title'], movie_year=int(m['year']),
                              saved_documents=len(selected), complete_paragraphs=full,
                              short_excerpt_documents=len(selected) - full, planned_complete_paragraphs=3,
                              additional_complete_paragraphs_needed=max(0, 3 - full),
                              split='development', status='complete_for_three_paragraph_target' if full >= 3 else 'needs_collection'))
    with (OUT / 'collection_gaps.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(inventory[0]))
        writer.writeheader()
        writer.writerows(inventory)
    report = dict(development_films=30, evaluation_films_reserved=20, available_documents=len(docs),
                  complete_paragraphs=sum(r['complete_paragraphs'] for r in inventory),
                  excerpt_documents=sum(r['short_excerpt_documents'] for r in inventory),
                  planned_complete_paragraphs=90, additional_complete_paragraphs_needed=sum(r['additional_complete_paragraphs_needed'] for r in inventory),
                  registry_works=len(registry), body_links_preserved_for_legacy_only=True,
                  evaluation_texts_accessed=False, frozen_inputs_modified=False, graph_writes=False,
                  source_scope_counts=dict(Counter(d['content_scope'] for d in docs)),
                  interpretation='Availability checkpoint, not completed expanded corpus. Reviewed identities can aid development matching; candidate counts are not independent accuracy metrics.')
    (OUT / 'preparation_report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
