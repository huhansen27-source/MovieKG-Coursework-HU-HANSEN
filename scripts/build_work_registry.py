"""Create the initial curated novel identity registry from saved pilot provenance.

No movie-to-work assertions are used by the extractor. This registry is
development preparation, not reference annotations or automatic extraction.
"""
import json
from pathlib import Path
from graph_io import ROOT

def main():
    path=ROOT/'data/processed/work_registry.jsonl'
    if path.exists():
        raise SystemExit('Registry exists; preserve IDs and review edits explicitly.')
    docs=[json.loads(x) for x in (ROOT/'data/raw/documents.jsonl').read_text(encoding='utf-8').splitlines() if x]
    choices=json.loads((ROOT/'data/raw/pilot_selection.json').read_text(encoding='utf-8'))['films']
    by_id={d['document_id']:d for d in docs}
    identities={
        ('Dune','Frank Herbert'):'work:frank-herbert:dune',
        ('The White Tiger','Aravind Adiga'):'work:aravind-adiga:the-white-tiger',
        ('The Case of the Missing Marquess','Nancy Springer'):'work:nancy-springer:the-case-of-the-missing-marquess',
        ('The Pale Blue Eye','Louis Bayard'):'work:louis-bayard:the-pale-blue-eye'}
    works={}
    for choice in choices:
        title,author=choice['candidate_work_title'],choice['candidate_work_author']
        work_id=identities[(title,author)]
        doc=by_id[choice['document_id']]
        work=works.setdefault(work_id,dict(work_id=work_id,title=title,author=author,kind='novel',
            aliases=[],source_identifiers=[],supporting_document_ids=[],
            identity_policy='Persistent local ID for the literary work, not title-only identity; source identifier plus author, type and specific-book context.',
            curation='Assistant-curated development gazetteer from previously inspected saved source metadata; not human gold labels.'))
        work['supporting_document_ids'].append(doc['document_id'])
        for link in doc['body_links']:
            entry=dict(url=link['target_url'],
                scope='series_page_specific_book' if author=='Nancy Springer' else 'work',
                title_qualifier=title,author_qualifier=author,kind_qualifier='novel')
            if entry not in work['source_identifiers']:work['source_identifiers'].append(entry)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(''.join(json.dumps(w,ensure_ascii=False)+'\n' for w in works.values()),encoding='utf-8')
    print('SAVED',len(works),'persistent work identities; no graph changes.')

if __name__=='__main__':main()

