"""Materialize five reviewed, licensed development excerpts without generating prose.

The strings below were transcribed from the cited article body text during source
inspection. They are short, exact excerpt selections, not full articles. Running
this script does not fetch current web pages or perform entity/relation extraction.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENSE_URL = 'https://creativecommons.org/licenses/by-sa/4.0/'
REUSE_GUIDE = 'https://en.wikipedia.org/wiki/Wikipedia:Reusing_Wikipedia_content'

SELECTIONS = [
    {
        'movie_id': 'tt1160419', 'movie_title': 'Dune: Part One', 'movie_year': 2021,
        'article_title': 'Dune (2021 film)', 'article_page': 'Dune_(2021_film)',
        'revision_id': '1380568702',
        'segments': [
            {'section': 'Lead', 'locator': 'opening paragraph, on-screen title', 'text': 'Dune: Part One'},
            {'section': 'Lead', 'locator': 'opening paragraph, adaptation clause',
             'text': 'It is the first of a two-part adaptation of the 1965 novel by Frank Herbert'},
        ],
        'body_links': [{'anchor_text': '1965 novel', 'target_url': 'https://en.wikipedia.org/wiki/Dune_(novel)', 'observed_target_title': 'Dune (novel)'}],
        'candidate_work_title': 'Dune', 'candidate_work_author': 'Frank Herbert',
        'selection_note': 'The adaptation clause has an anaphoric subject; resolve the movie using article title/year and the preceding on-screen title. The linked novel identifies the work.',
    },
    {
        'movie_id': 'tt15239678', 'movie_title': 'Dune: Part Two', 'movie_year': 2024,
        'article_title': 'Dune: Part Two', 'article_page': 'Dune:_Part_Two',
        'revision_id': '1380719911',
        'segments': [
            {'section': 'Lead', 'locator': 'opening paragraph, movie title', 'text': 'Dune: Part Two'},
            {'section': 'Lead', 'locator': 'opening paragraph, adaptation clause',
             'text': "is the second film in a two-part adaptation of Frank Herbert's 1965 science fiction novel Dune"},
        ],
        'body_links': [], 'candidate_work_title': 'Dune', 'candidate_work_author': 'Frank Herbert',
        'selection_note': 'The prose explicitly identifies a two-part literary adaptation, not merely a sequel relationship.',
    },
    {
        'movie_id': 'tt6571548', 'movie_title': 'The White Tiger', 'movie_year': 2021,
        'article_title': 'The White Tiger (2021 film)', 'article_page': 'The_White_Tiger_(2021_film)',
        'revision_id': '1379136852',
        'segments': [
            {'section': 'Lead', 'locator': 'opening paragraph, movie title', 'text': 'The White Tiger'},
            {'section': 'Lead', 'locator': 'second paragraph, adaptation clause',
             'text': "An adaptation of Aravind Adiga's 2008 novel"},
        ],
        'body_links': [{'anchor_text': '2008 novel', 'target_url': 'https://en.wikipedia.org/wiki/The_White_Tiger_(Adiga_novel)', 'observed_target_title': 'The White Tiger (Adiga novel)'}],
        'candidate_work_title': 'The White Tiger', 'candidate_work_author': 'Aravind Adiga',
        'selection_note': 'The work title is resolved through the body hyperlink, not supplied as missing prose. Preserve the link context for later matching.',
    },
    {
        'movie_id': 'tt7846844', 'movie_title': 'Enola Holmes', 'movie_year': 2020,
        'article_title': 'Enola Holmes (film)', 'article_page': 'Enola_Holmes_(film)',
        'revision_id': '1381147107',
        'segments': [
            {'section': 'Lead', 'locator': 'opening paragraph, novel-series and author clause',
             'text': 'the first novel in The Enola Holmes Mysteries series by Nancy Springer.'},
            {'section': 'Production', 'locator': 'first development paragraph, specific book clause',
             'text': 'The film adapts the first book, The Case of the Missing Marquess'},
        ],
        'body_links': [{'anchor_text': 'The Case of the Missing Marquess', 'target_url': 'https://en.wikipedia.org/wiki/The_Enola_Holmes_Mysteries', 'observed_target_title': 'The Enola Holmes Mysteries', 'note': 'The specific-book link redirects to the series article; do not treat the series itself as the target novel.'}],
        'candidate_work_title': 'The Case of the Missing Marquess', 'candidate_work_author': 'Nancy Springer',
        'selection_note': 'Two distinct source spans identify the author/type and specific first book. The original novel is not titled Enola Holmes; the series is not the Work target.',
    },
    {
        'movie_id': 'tt14138650', 'movie_title': 'The Pale Blue Eye', 'movie_year': 2022,
        'article_title': 'The Pale Blue Eye', 'article_page': 'The_Pale_Blue_Eye',
        'revision_id': '1381311390',
        'segments': [
            {'section': 'Lead', 'locator': 'opening paragraph, title/year clause',
             'text': 'The Pale Blue Eye is a 2022 American'},
            {'section': 'Lead', 'locator': 'opening paragraph, director and adaptation clause',
             'text': 'written and directed by Scott Cooper, adapted from the 2006 novel by Louis Bayard.'},
        ],
        'body_links': [{'anchor_text': '2006 novel', 'target_url': 'https://en.wikipedia.org/wiki/The_Pale_Blue_Eye_(novel)', 'observed_target_title': 'The Pale Blue Eye (novel)', 'note': 'Novel page separately inspected during collection; title, author and type confirmed.'}],
        'candidate_work_title': 'The Pale Blue Eye', 'candidate_work_author': 'Louis Bayard',
        'selection_note': 'Use the IMDb/theatrical year 2022; Netflix streaming began in 2023. The novel title is resolved from the source body link and same-title context.',
    },
]


def main():
    raw = ROOT / 'data' / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    texts = raw / 'texts'
    texts.mkdir(exist_ok=True)
    if (raw / 'documents.jsonl').exists():
        raise SystemExit('Corpus already exists. Preserve this version rather than overwriting its retrieval metadata.')
    collected = '2026-10-23T20:39:01.099135+00:00'  # Preserve the original source-inspection timestamp on offline rebuild.
    records, manifest = [], []
    for choice in SELECTIONS:
        parts = [segment['text'] for segment in choice['segments']]
        text = '\n\n'.join(parts) + '\n'
        assert len(text.split()) <= 25
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
        movie_id = choice['movie_id']
        source_url = 'https://en.wikipedia.org/wiki/' + choice['article_page']
        revision_url = 'https://en.wikipedia.org/w/index.php?title=' + choice['article_page'] + '&oldid=' + choice['revision_id']
        local_path = f'data/raw/texts/{movie_id}.txt'
        (ROOT / local_path).write_bytes(text.encode('utf-8'))
        offset = 0
        spans = []
        for segment in choice['segments']:
            spans.append({'section': segment['section'], 'source_locator': segment['locator'],
                          'local_start': offset, 'local_end': offset + len(segment['text'])})
            offset += len(segment['text']) + 2
        record = {
            'document_id': 'doc:sha256:' + digest, 'movie_id': movie_id,
            'movie_title': choice['movie_title'], 'movie_year': choice['movie_year'],
            'source_url': source_url, 'source_revision_url': revision_url,
            'source_revision_id': choice['revision_id'], 'title': choice['article_title'],
            'publisher': 'Wikipedia', 'attribution': 'Wikipedia contributors',
            'retrieved_at': collected[:10], 'retrieved_at_utc': collected,
            'retrieval_timestamp_scope': 'Collection-session completion; not an HTTP modification timestamp.',
            'local_text_path': local_path, 'text_sha256': digest, 'text': text,
            'split': 'development', 'language': 'en',
            'content_scope': 'short_verbatim_body_excerpts_not_full_article',
            'source_passages': spans, 'body_links': choice['body_links'],
            'access_notes': 'Public article body accessed without sign-in or bypass. Original prose only; no images, infobox data or third-party quotation blocks copied.',
            'license': 'CC-BY-SA-4.0', 'license_url': LICENSE_URL,
            'license_guidance_url': REUSE_GUIDE,
            'attribution_notice': f'Excerpted from the Wikipedia article "{choice["article_title"]}" by Wikipedia contributors, available under CC BY-SA 4.0. Source: {revision_url}',
            'changes': 'Selected exact prose substrings; removed rendered hyperlink markup; joined separate source spans with a blank line and added one final LF. No sentence rewriting or generated factual text.',
        }
        (texts / f'{movie_id}.source.json').write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        records.append(record)
        manifest.append({
            'movie_id': movie_id, 'movie_title': choice['movie_title'], 'movie_year': choice['movie_year'],
            'document_id': record['document_id'], 'source_url': source_url,
            'candidate_work_title': choice['candidate_work_title'],
            'candidate_work_author': choice['candidate_work_author'], 'candidate_work_kind': 'novel',
            'adaptation_check': 'Explicit adaptation wording observed in article prose; source context retained.',
            'check_method': 'Assistant source inspection; not human gold annotation or automated extraction output.',
            'selection_note': choice['selection_note'], 'saved_word_count': len(text.split()),
        })
    (raw / 'documents.jsonl').write_text(''.join(json.dumps(record,ensure_ascii=False)+'\n' for record in records),encoding='utf-8')
    (raw / 'pilot_selection.json').write_text(json.dumps({'schema_version':'1.0.0','collected_at_utc':collected,'split':'development','count':len(records),'limitations':'Short positive development snippets, not full articles, representative corpus, extraction results or held-out evaluation annotations.','films':manifest},indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print('SAVED',len(records),'development documents')
    for item in manifest:
        print(item['movie_id'],item['movie_title'],item['movie_year'],item['saved_word_count'],'words')


if __name__ == '__main__':
    main()
