import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import context_extraction_v2 as method


def document(text,revision='11'):
    sha=hashlib.sha256(text.encode()).hexdigest()
    return dict(document_id='doc:sha256:'+sha,text=text,text_sha256=sha,movie_id='tt0000001',
                movie_title='Example',movie_year=2021,split='development',source_url='https://example.test/article',
                source_revision_url='https://example.test/article?oldid='+revision,
                source_passages=[dict(local_start=0,local_end=len(text),section='Lead')],body_links=[])


def work(title='Book',author='Alice Writer',year=2010):
    return dict(work_id='work:'+title,title=title,author=author,publication_year=year,kind='novel',aliases=[],source_identifiers=[])


def run(doc,registry,extra=None,excluded=None):
    docs=[doc]+(extra or [])
    movies={'tt0000001':[dict(tconst='tt0000001',title='Example',year=2021)]}
    return [method.resolve(c,doc,registry,movies,docs,'synthetic-test',excluded) for c in method.extract(doc)]


class ContextRulesTests(unittest.TestCase):
    def test_parentheses_and_initials_do_not_truncate_sentence(self):
        d=document("Example (also called X.) is a 2021 film based on H. G. Wells's 1897 novel Book.")
        r=run(d,[work(author='H. G. Wells',year=1897)])[0]
        self.assertEqual(r['passage_text'],d['text'])
        self.assertEqual(r['status'],'accepted')

    def test_based_upon_detected(self):
        self.assertEqual(run(document('Example is a 2021 film based upon the novel Book by Alice Writer.'),[work()])[0]['status'],'accepted')

    def test_negated_claim_rejected(self):
        r=run(document('Example is not based on the novel Book by Alice Writer.'),[work()])[0]
        self.assertEqual(r['decision_reason'],'negated_adaptation')

    def test_remake_chain_with_itself_is_not_transitive(self):
        r=run(document('Example is a remake of an older film, which itself is based on the novel Book by Alice Writer.'),[work()])[0]
        self.assertEqual(r['decision_reason'],'indirect_remake_chain_only')

    def test_early_project_not_mapped_from_article_metadata(self):
        r=run(document('Development on an adaptation of the novel Book by Alice Writer was announced in 2006.'),[work()])[0]
        self.assertNotEqual(r['status'],'accepted')

    def test_author_year_collision_stays_unresolved(self):
        r=run(document('Example is based on the 2010 novel by Alice Writer.'),[work('First'),work('Second')])[0]
        self.assertEqual(r['decision_reason'],'ambiguous_work_identity')

    def test_the_book_refers_to_explicit_prior_novel(self):
        rows=run(document('Example is based on the 2010 novel of the same name by Alice Writer. It is an adaptation of the book.'),[work('Example')])
        self.assertEqual([r['status'] for r in rows],['accepted','accepted'])
        self.assertEqual(rows[1]['matching_route'],'explicit_prior_novel_anaphor')

    def test_unrelated_subject_not_assigned_to_article_film(self):
        r=run(document('Another film is based on the novel Book by Alice Writer.'),[work()])[0]
        self.assertNotEqual(r['status'],'accepted')

    def test_title_prefix_does_not_identify_different_movie(self):
        r=run(document('Example Two is based on the novel Book by Alice Writer.'),[work()])[0]
        self.assertEqual(r['decision_reason'],'explicit_subject_conflicts_with_article_movie')

    def test_first_book_bridge_requires_matching_article_revision(self):
        current=document('Example is a 2021 film that adapts the first novel in a series by Alice Writer.')
        context=document('The film adapts the first book, Book, by Alice Writer.')
        self.assertEqual(run(current,[work()],extra=[context])[0]['status'],'accepted')
        context['source_revision_url']='https://example.test/article?oldid=12'
        self.assertNotEqual(run(current,[work()],extra=[context])[0]['status'],'accepted')

    def test_known_nonfiction_out_of_scope(self):
        r=run(document('Example is based on the book History by Alice Writer.'),[],excluded=[dict(title='History',author='Alice Writer',kind='nonfiction')])[0]
        self.assertEqual(r['decision_reason'],'curated_non_novel_work')

    def test_separate_source_fragments_not_joined_into_sentence(self):
        d=document('Example is based on\nBook by Alice Writer.')
        boundary=d['text'].index('\n')
        d['source_passages']=[dict(local_start=0,local_end=boundary,section='Lead'),dict(local_start=boundary+1,local_end=len(d['text']),section='Lead')]
        r=run(d,[work()])[0]
        self.assertEqual(r['work_mention'],'')
        self.assertNotEqual(r['status'],'accepted')

    def test_movie_year_mismatch_not_accepted(self):
        d=document('Example is a 2020 film based on the novel Book by Alice Writer.')
        self.assertNotEqual(run(d,[work()])[0]['status'],'accepted')


if __name__=='__main__':
    unittest.main()
