import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from prepare_llm_development import validate_response


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.request={'user_payload':{'movie_id':'tt0000001','documents':[{'document_id':'doc1','text':'Film is based on Book.'}]}}
        self.response={'movie_id':'tt0000001','documents':[{'document_id':'doc1','entities':[], 'relations':[{
            'relation_type':'BASED_ON','status':'uncertain','subject_movie_id':'tt0000001','work_title':'Book','work_author':None,
            'work_kind':'unknown','qualifier':'based_on','evidence':{'start':0,'end':22,'text':'Film is based on Book.'},'identity_context':[]}]}]}

    def test_exact_spans_and_uncertain_entity_information_retained(self):
        self.assertTrue(validate_response(self.response,self.request)['structure_and_exact_spans_valid'])

    def test_fabricated_quote_rejected(self):
        self.response['documents'][0]['relations'][0]['evidence']['text']='This was never in the document.'
        with self.assertRaises(AssertionError): validate_response(self.response,self.request)

    def test_omitted_document_rejected(self):
        self.response['documents']=[]
        with self.assertRaises(AssertionError): validate_response(self.response,self.request)

    def test_unprovided_context_document_rejected(self):
        self.response['documents'][0]['relations'][0]['identity_context']=[dict(document_id='unknown',start=0,end=1,text='x')]
        with self.assertRaises(AssertionError): validate_response(self.response,self.request)

    def test_invented_movie_id_rejected(self):
        self.response['documents'][0]['relations'][0]['subject_movie_id']='tt9999999'
        with self.assertRaises(AssertionError): validate_response(self.response,self.request)

    def test_offset_tampering_rejected(self):
        self.response['documents'][0]['relations'][0]['evidence']['end']=21
        with self.assertRaises(AssertionError): validate_response(self.response,self.request)


if __name__=='__main__': unittest.main()
