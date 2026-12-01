import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from fresh_evaluation_adapters import context_predictions, qwen_predictions, work_id


class FreshEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.doc=dict(document_id='d',text_sha256='test',movie_id='tt0000001',movie_title='Film',text='Film adapts the novel Book.')
        self.registry=[dict(work_id='work:1',title='Book',author='Author',kind='novel',aliases=[])]
        self.output=dict(entities=[
            dict(entity_type='Movie',canonical_title='Film',author=None,kind=None,start=0,end=4,text='Film'),
            dict(entity_type='Work',canonical_title='Book',author='Author',kind='novel',start=22,end=26,text='Book')],
            relations=[dict(status='supported',subject_movie_id='tt0000001',work_kind='novel',work_title='Book',
                            work_author='Author',evidence=dict(start=5,end=26))])
        self.checks=[dict(document_id='d',record_type='relations',span_status='valid',outcome='source_guarded')]

    def test_guarded_relation_is_kept_in_raw_model_method_only(self):
        raw=qwen_predictions(self.doc,self.output,self.registry,self.checks)
        hybrid=qwen_predictions(self.doc,self.output,self.registry,self.checks,hybrid=True)
        self.assertEqual(len(raw['relations']),1)
        self.assertEqual(hybrid['relations'],[])
        self.assertEqual(raw['entities'],hybrid['entities'])

    def test_no_registry_identity_stays_unresolved_in_text_prediction(self):
        p=qwen_predictions(self.doc,self.output,[],self.checks)
        self.assertEqual(len(p['relations']),1)
        self.assertIsNone(p['entities'][1]['canonical_id'])
        self.assertIsNone(work_id('Book','Different Author',self.registry))

    def test_missing_visible_film_endpoint_does_not_create_a_relation(self):
        self.output['entities'].pop(0)
        self.assertEqual(qwen_predictions(self.doc,self.output,self.registry,self.checks)['relations'],[])
        row=dict(passage_start=5,cue_start=5,movie_id='tt0000001',work_id='work:1',
                 work_mention='novel Book',work_mention_span=dict(start=16,end=26,text='novel Book'),
                 status='accepted',decision_reason='test',evidence_id='test')
        p=context_predictions(self.doc,[row])
        self.assertEqual([e['label'] for e in p['entities']],['Work'])
        self.assertEqual(p['relations'],[])


if __name__=='__main__':
    unittest.main()
