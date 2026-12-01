"""Curate development-only work identities; no evaluation documents are read."""
import json
from pathlib import Path
from graph_io import ROOT

ADDITIONS=[
('tt9214832','Emma','Jane Austen','Emma_(novel)','work:jane-austen:emma'),
('tt2235695','Rebecca','Daphne du Maurier','Rebecca_(novel)','work:daphne-du-maurier:rebecca'),
('tt6878306','News of the World','Paulette Jiles','News_of_the_World_(novel)','work:paulette-jiles:news-of-the-world'),
('tt9288822','The Wonder','Emma Donoghue','The_Wonder_(Donoghue_novel)','work:emma-donoghue:the-wonder'),
('tt9411972','Where the Crawdads Sing','Delia Owens','Where_the_Crawdads_Sing','work:delia-owens:where-the-crawdads-sing'),
('tt7405458','A Man Called Ove','Fredrik Backman','A_Man_Called_Ove_(novel)','work:fredrik-backman:a-man-called-ove'),
('tt1016150','All Quiet on the Western Front','Erich Maria Remarque','All_Quiet_on_the_Western_Front','work:erich-maria-remarque:all-quiet-on-the-western-front'),
('tt15679400','The Cabin at the End of the World','Paul G. Tremblay','The_Cabin_at_the_End_of_the_World','work:paul-g-tremblay:the-cabin-at-the-end-of-the-world')]
def load(path):return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x]
def main():
    out=ROOT/'data/processed/work_registry_development_v2.jsonl'
    if out.exists():raise SystemExit('Preserve the existing development registry; do not overwrite.')
    docs=load(ROOT/'data/raw/expanded/development.jsonl')
    byid={d['movie_id']:d for d in docs}
    works=load(ROOT/'data/processed/work_registry.jsonl')
    for movie,title,author,page,identity in ADDITIONS:
        doc=byid[movie];url='https://en.wikipedia.org/wiki/'+page
        assert author in doc['text'] and 'novel' in doc['text'].lower()
        assert any(x['target_url']==url for x in doc['body_links'])
        works.append(dict(work_id=identity,title=title,author=author,kind='novel',aliases=[],
            source_identifiers=[dict(url=url,scope='work',title_qualifier=title,author_qualifier=author,kind_qualifier='novel')],
            supporting_document_ids=[doc['document_id']],
            curation='Assistant-curated from development source paragraphs only; no evaluation texts or labels used.',
            identity_policy='Persistent local literary-work ID, backed by source URL, title, author and novel type; not a film-to-work lookup.'))
    out.write_text(''.join(json.dumps(w,ensure_ascii=False)+'\n' for w in works),encoding='utf-8')
    original=load(ROOT/'data/raw/documents.jsonl')
    combined=original+docs
    assert len({x['movie_id'] for x in combined})==15
    (ROOT/'data/raw/expanded/development_all.jsonl').write_text(''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in combined),encoding='utf-8')
    print('DEVELOPMENT',len(combined),'documents, 15 films;',len(works),'registered novels.')
if __name__=='__main__':main()

