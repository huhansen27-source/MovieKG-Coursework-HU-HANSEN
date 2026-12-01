import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from run_ollama_development import ground
from screen_ollama_development import screen


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.request = {'user_payload': {'movie_id': 'tt0000001', 'documents': [
            {'document_id': 'original', 'text': 'Film adapts Book.'}]}}
        self.aliases = {'d1': 'original'}
        self.response = {'movie_id': 'tt0000001', 'documents': [{'document_id': 'd1',
            'entities': [dict(entity_type='Work', start=None, end=None, text='Book',
                              canonical_title='Book', author=None, kind='unknown')], 'relations': []}]}

    def test_unique_exact_quote_is_reanchored_without_modifying_raw_response(self):
        raw = copy.deepcopy(self.response)
        result, changes, checks = ground(self.response, self.aliases, self.request)
        self.assertEqual(self.response, raw)
        self.assertEqual(result['documents'][0]['entities'][0]['start'], 12)
        self.assertEqual(len(changes), 1)
        self.assertTrue(checks['structure_and_exact_spans_valid'])

    def test_ambiguous_unlocated_quote_is_not_guessed(self):
        self.request['user_payload']['documents'][0]['text'] = 'Book, then Book.'
        with self.assertRaises(ValueError):
            ground(self.response, self.aliases, self.request)

    def test_paraphrased_quote_is_not_rewritten(self):
        self.response['documents'][0]['entities'][0]['text'] = 'The Book'
        with self.assertRaises(ValueError):
            ground(self.response, self.aliases, self.request)

    def test_invalid_entity_does_not_discard_valid_relation_and_remake_guard(self):
        text = 'Film remakes an earlier film, which was based on Book.'
        self.request['user_payload']['documents'][0]['text'] = text
        document = self.response['documents'][0]
        document['entities'][0]['text'] = 'A made up mention'
        document['relations'] = [dict(relation_type='BASED_ON',status='supported',
                                      subject_movie_id='tt0000001',work_title='Book',
                                      work_author=None,work_kind='novel',qualifier='based_on',
                                      evidence=dict(start=None,end=None,text='based on Book'),
                                      identity_context=[])]
        rules = {'original':[dict(passage_start=0,passage_end=len(text),status='unresolved',
                                  decision_reason='indirect_remake_chain_only')]}
        raw = copy.deepcopy(self.response)
        grounded, _, checks = screen(self.response,self.aliases,self.request,rules,ground)
        self.assertEqual(self.response,raw)
        self.assertEqual(checks['invalid_entities'],1)
        self.assertEqual(checks['invalid_relations'],0)
        self.assertEqual(checks['relation_outcomes'],{'source_guarded':1})
        self.assertEqual(len(grounded['documents'][0]['relations']),1)

    def test_missing_document_does_not_become_a_negative(self):
        self.response['documents'] = []
        with self.assertRaises(AssertionError):
            screen(self.response,self.aliases,self.request,{},ground)


if __name__ == '__main__':
    unittest.main()
