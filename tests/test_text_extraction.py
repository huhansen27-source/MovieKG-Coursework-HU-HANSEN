"""Synthetic regression cases for false assertions and uncertain identity.

These fabricated strings test software behavior only. They are NOT real sources,
pilot documents, human labels, or a held-out accuracy evaluation.
"""
import copy
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from text_extraction import extract_candidates,resolve_candidate,validate_evidence,validate_registry
from run_text_extraction import save_csv

REGISTRY=[dict(work_id='work:test:novel-a',title='Dune',author='Frank Herbert',kind='novel',
    source_identifiers=[dict(url='https://example.invalid/novel-a',scope='work')])]
MOVIES={'tt0000001':[dict(tconst='tt0000001',title='Test Film',year=2021)]}

def document(text,**kwargs):
    digest=hashlib.sha256(text.encode()).hexdigest()
    d=dict(document_id='doc:sha256:'+digest,text_sha256=digest,text=text,
        movie_id='tt0000001',movie_title='Test Film',movie_year=2021,
        source_url='https://example.invalid/synthetic-film',
        source_revision_url='https://example.invalid/synthetic-film?revision=test',
        source_passages=[dict(local_start=0,local_end=len(text))],body_links=[])
    d.update(kwargs)
    return d

def outcome(text,variant='improved',registry=None,movies=None,**kwargs):
    d=document(text,**kwargs)
    candidates=extract_candidates(d,variant)
    records=[resolve_candidate(c,d,REGISTRY if registry is None else registry,
        MOVIES if movies is None else movies,'synthetic-test-run') for c in candidates]
    for r in records:validate_evidence(r,d)
    return records

class MatchingTests(unittest.TestCase):
    def test_baseline_positive(self):
        self.assertEqual(outcome('Test Film is based on the novel Dune by Frank Herbert.','baseline')[0]['status'],'accepted')
    def test_only_cue_changes(self):
        text='Test Film is adapted from the novel Dune by Frank Herbert.'
        self.assertEqual(outcome(text,'baseline'),[])
        self.assertEqual(outcome(text,'improved')[0]['status'],'accepted')
    def test_negation_before_cue(self):
        r=outcome('Test Film is not based on the novel Dune by Frank Herbert.')[0]
        self.assertEqual((r['status'],r['decision_reason']),('rejected','negated_adaptation'))
    def test_negation_in_object(self):
        self.assertEqual(outcome('Test Film is based on no novel by Frank Herbert named Dune.')[0]['status'],'rejected')
    def test_hypothetical(self):
        self.assertEqual(outcome('Test Film might be based on the novel Dune by Frank Herbert.')[0]['status'],'rejected')
    def test_film_is_not_novel(self):
        self.assertEqual(outcome('Test Film is based on the film Dune by Frank Herbert.')[0]['status'],'rejected')
    def test_series_is_not_specific_book(self):
        self.assertEqual(outcome('Test Film is based on the series Dune by Frank Herbert.')[0]['status'],'rejected')
    def test_wrong_year(self):
        self.assertEqual(outcome('It is based on the novel Dune by Frank Herbert.',movie_year=2022)[0]['decision_reason'],'movie_year_conflicts_with_id')
    def test_text_year_conflicts_with_metadata(self):
        r=outcome('Test Film is a 2022 film based on the novel Dune by Frank Herbert.')[0]
        self.assertEqual(r['decision_reason'],'explicit_movie_year_conflicts_with_identity')
    def test_work_title_is_not_a_movie_text_mention(self):
        movies={'tt0000001':[dict(tconst='tt0000001',title='Dune',year=2021)]}
        r=outcome('An adaptation of the novel Dune by Frank Herbert.',movies=movies,movie_title='Dune')[0]
        self.assertEqual(r['movie_mention_origin'],'article_metadata_not_a_text_span')
    def test_wrong_movie_title(self):
        self.assertEqual(outcome('It is based on the novel Dune by Frank Herbert.',movie_title='Different Film')[0]['decision_reason'],'movie_title_conflicts_with_id')
    def test_duplicate_movie_ids(self):
        movies={'tt0000001':MOVIES['tt0000001']*2}
        self.assertEqual(outcome('It is based on the novel Dune by Frank Herbert.',movies=movies)[0]['status'],'unresolved')
    def test_title_alone_does_not_merge(self):
        self.assertEqual(outcome('It is based on the novel Dune.')[0]['status'],'unresolved')
    def test_same_title_different_author(self):
        self.assertEqual(outcome('It is based on the novel Dune by Another Author.')[0]['status'],'unresolved')
    def test_unknown_work(self):
        self.assertEqual(outcome('It is based on the novel Unknown Book by Unknown Author.')[0]['status'],'unresolved')
    def test_ambiguous_registry(self):
        other=copy.deepcopy(REGISTRY[0]);other['work_id']='work:test:novel-b'
        other['source_identifiers'][0]['url']='https://example.invalid/novel-b'
        r=outcome('It is based on the novel Dune by Frank Herbert.',registry=REGISTRY+[other])[0]
        self.assertEqual(r['decision_reason'],'multiple_supported_work_identities')
    def test_series_redirect_without_specific_title(self):
        registry=copy.deepcopy(REGISTRY);registry[0]['source_identifiers'][0]['scope']='series_page_specific_book'
        d=document("It is based on Frank Herbert's novel.",
            body_links=[dict(anchor_text='novel',target_url='https://example.invalid/novel-a')])
        r=resolve_candidate(extract_candidates(d,'baseline')[0],d,registry,MOVIES,'test')
        self.assertEqual(r['status'],'unresolved')
    def test_unrelated_link_does_not_resolve(self):
        d=document("It is based on Frank Herbert's novel.",
            body_links=[dict(anchor_text='something else',target_url='https://example.invalid/novel-a')])
        r=resolve_candidate(extract_candidates(d,'baseline')[0],d,REGISTRY,MOVIES,'test')
        self.assertEqual(r['status'],'unresolved')
    def test_anchored_link_can_identify_unnamed_novel(self):
        d=document("It is based on Frank Herbert's 1965 novel.",
            body_links=[dict(anchor_text='1965 novel',target_url='https://example.invalid/novel-a')])
        r=resolve_candidate(extract_candidates(d,'baseline')[0],d,REGISTRY,MOVIES,'test')
        self.assertEqual(r['status'],'accepted')
    def test_repeated_link_anchor_without_offsets_is_ambiguous(self):
        text="A novel is discussed. It is based on Frank Herbert's novel."
        d=document(text,body_links=[dict(anchor_text='novel',target_url='https://example.invalid/novel-a')])
        r=resolve_candidate(extract_candidates(d,'baseline')[0],d,REGISTRY,MOVIES,'test')
        self.assertEqual(r['status'],'unresolved')
    def test_relative_clause_describes_remade_film(self):
        r=outcome('It is a remake of the film Another Film, which was based on the novel Dune by Frank Herbert.')[0]
        self.assertEqual(r['status'],'unresolved')
        self.assertEqual(r['decision_reason'],'relative_clause_may_describe_other_film')
        self.assertIsNone(r['movie_id'])
    def test_different_explicit_subject(self):
        r=outcome('Another Film is based on the novel Dune by Frank Herbert.')[0]
        self.assertEqual(r['decision_reason'],'explicit_subject_does_not_match_article_movie')
    def test_different_subject_adaptation_noun(self):
        r=outcome('Another Film is an adaptation of the novel Dune by Frank Herbert.')[0]
        self.assertEqual(r['status'],'unresolved')
        self.assertIsNone(r['movie_id'])
    def test_different_subject_adapts(self):
        self.assertEqual(outcome('Another Film adapts the novel Dune by Frank Herbert.')[0]['status'],'unresolved')
    def test_sequel_work_not_original(self):
        self.assertEqual(outcome('It is based on the sequel to the novel Dune by Frank Herbert.')[0]['status'],'unresolved')
    def test_no_cross_fragment_cue(self):
        text='It is based\n\non the novel Dune by Frank Herbert.'
        d=document(text,source_passages=[dict(local_start=0,local_end=11),dict(local_start=13,local_end=len(text))])
        self.assertEqual(extract_candidates(d,'baseline'),[])
    def test_hash_tampering(self):
        d=document('It is based on the novel Dune by Frank Herbert.')
        d['text']+=' changed'
        with self.assertRaises(ValueError):extract_candidates(d,'baseline')
    def test_duplicate_registry_id(self):
        with self.assertRaises(ValueError):validate_registry(REGISTRY*2)
    def test_unresolved_csv_retains_reason(self):
        r=outcome('It is based on the novel Unknown Book by Unknown Author.')[0]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'unresolved_matches.csv';save_csv(path,[r])
            with path.open(encoding='utf-8-sig',newline='') as f:saved=list(csv.DictReader(f))
        self.assertEqual(saved[0]['status'],'unresolved')
        self.assertEqual(saved[0]['document_id'],r['document_id'])
        self.assertTrue(saved[0]['decision_reason'])
    def test_exact_offset_evidence(self):
        text="It is based on Frank Herbert's novel Dune."
        r=outcome(text)[0]
        self.assertEqual(text[r['passage_start']:r['passage_end']],r['passage_text'])
        self.assertEqual(text[r['work_mention_span']['start']:r['work_mention_span']['end']],r['work_mention'])
    def test_pilot_enola_resolves_book_not_series(self):
        root=Path(__file__).resolve().parents[1]
        docs=[json.loads(x) for x in (root/'data/raw/documents.jsonl').read_text().splitlines()]
        doc=next(d for d in docs if d['movie_id']=='tt7846844')
        registry=[json.loads(x) for x in (root/'data/processed/work_registry.jsonl').read_text().splitlines()]
        movies={doc['movie_id']:[dict(tconst=doc['movie_id'],title=doc['movie_title'],year=doc['movie_year'])]}
        r=resolve_candidate(extract_candidates(doc,'improved')[0],doc,registry,movies,'test')
        self.assertEqual(r['work_title'],'The Case of the Missing Marquess')
        self.assertEqual(r['status'],'accepted')
        validate_evidence(r,doc)

if __name__=='__main__':unittest.main(verbosity=2)

