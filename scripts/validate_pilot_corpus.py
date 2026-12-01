"""Validate the frozen pilot corpus and resolve its movie IDs against a baseline database."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from neo4j import GraphDatabase
from graph_io import ROOT, parser, password


def main():
    args = parser(__doc__).parse_args()
    raw = ROOT / 'data' / 'raw'
    records = [json.loads(line) for line in (raw/'documents.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    contract = json.loads((ROOT/'docs/schema_contract.json').read_text(encoding='utf-8'))
    required = contract['provenance']['SourceDocument']['required']
    assert len(records) == 5, 'Expected five pilot documents'
    assert len({r['document_id'] for r in records}) == 5
    assert len({r['movie_id'] for r in records}) == 5
    checks = []
    for record in records:
        assert all(k in record for k in required)
        path = (ROOT/record['local_text_path']).resolve()
        assert path.is_relative_to(ROOT.resolve()), 'Text path escapes project'
        payload = path.read_bytes()
        text = payload.decode('utf-8')
        digest = hashlib.sha256(payload).hexdigest()
        sidecar = json.loads((raw/'texts'/(record['movie_id']+'.source.json')).read_text(encoding='utf-8'))
        assert sidecar == record, 'Sidecar and JSONL disagree'
        assert record['text'] == text
        assert record['text_sha256'] == digest
        assert record['document_id'] == 'doc:sha256:'+digest
        assert record['split'] == 'development'
        assert record['license'] == 'CC-BY-SA-4.0'
        assert record['license_url'] == 'https://creativecommons.org/licenses/by-sa/4.0/'
        assert record['source_url'].startswith('https://en.wikipedia.org/wiki/')
        assert record['source_revision_id'] in record['source_revision_url']
        assert record['retrieved_at'] == record['retrieved_at_utc'][:10]
        assert record['language'] == 'en' and record['content_scope'] == 'short_verbatim_body_excerpts_not_full_article'
        assert any(word in text.lower() for word in ['adaptation','adapts','adapted'])
        cursor = 0
        segments = []
        for span in record['source_passages']:
            start,end=span['local_start'],span['local_end']
            assert 0 <= start < end <= len(text)
            assert start == cursor
            assert span['section'] in ['Lead','Production']
            segments.append(text[start:end])
            cursor=end+2
        assert text == '\n\n'.join(segments)+'\n'
        checks.append({'movie_id':record['movie_id'],'document_id':record['document_id'],
                       'word_count':len(text.split()),'checksum_passed':True,
                       'span_boundaries_passed':True,'metadata_consistent':True,
                       'adaptation_wording_present':True,'split':'development'})
    with GraphDatabase.driver(args.uri,auth=(args.user,password())) as driver:
        with driver.session(database=args.database) as session:
            movies=session.run('MATCH (m:Movie) WHERE m.tconst IN $ids RETURN m.tconst AS movie_id,m.title AS title,m.year AS year',ids=[r['movie_id'] for r in records]).data()
            actual={m['movie_id']:m for m in movies}
            assert len(actual)==5, 'Some movie IDs do not resolve'
            for record in records:
                movie=actual[record['movie_id']]
                assert movie['title']==record['movie_title']
                assert movie['year']==record['movie_year']
            work_count=session.run('MATCH (n) WHERE n:Work RETURN count(n) AS n').single()['n']
            adaptation_count=session.run('MATCH ()-[r]->() WHERE type(r)=$kind RETURN count(r) AS n',kind='BASED_ON').single()['n']
    report={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'database':args.database,
            'document_count':len(records),'movie_identity_checks_passed':True,
            'checks':checks,'graph_state':{'Work':work_count,'BASED_ON':adaptation_count},
            'limitations':'Local integrity, adaptation-wording and graph-identity checks only. Source passages were inspected separately; this script does not refetch or prove web authenticity, grant a license, produce extraction results or create human gold labels.',
            'passed':True}
    (raw/'corpus_validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)


if __name__ == '__main__':
    main()
