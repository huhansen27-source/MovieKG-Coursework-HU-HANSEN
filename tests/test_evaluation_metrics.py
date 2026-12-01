"""Synthetic metric and human-approval gate tests; never real evaluation labels."""
import copy,hashlib,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from evaluation_metrics import prf,score,validate_gold

TEXT='Film from Novel.'
DIGEST=hashlib.sha256(TEXT.encode()).hexdigest()
DOC=dict(document_id='doc:sha256:'+DIGEST,text_sha256=DIGEST,text=TEXT)
ENTITIES=[
 dict(entity_id='m',label='Movie',start=0,end=4,text='Film',canonical_id='tt0000001'),
 dict(entity_id='w',label='Work',start=10,end=15,text='Novel',canonical_id='work:synthetic:novel',
      identity_source_url='https://example.invalid/novel',identity_context='Synthetic novel by Test Author; software fixture only.')]
RELATION=dict(type='BASED_ON',head='m',tail='w',support_start=0,support_end=len(TEXT),evidence_text=TEXT)
def annotated():
    return dict(document_id=DOC['document_id'],text_sha256=DIGEST,review_status='approved',
        reviewer='Synthetic test fixture, not a real annotator',reviewed_at_utc='2026-10-24T00:00:00Z',
        annotation_method='human',entities=copy.deepcopy(ENTITIES),relations=[copy.deepcopy(RELATION)])
def prediction():
    return dict(document_id=DOC['document_id'],entities=copy.deepcopy(ENTITIES),relations=[copy.deepcopy(RELATION)])

class EvaluationTests(unittest.TestCase):
    def test_known_precision_recall(self):
        value=prf(2,1,3)
        self.assertAlmostEqual(value['precision'],2/3)
        self.assertAlmostEqual(value['recall'],2/5)
        self.assertEqual(value['f1'],0.5)
    def test_zero_denominators_explicit(self):
        self.assertEqual(prf(0,0,0)['f1'],0.0)
    def test_perfect_fixture(self):
        result,details=score([prediction()],[annotated()])
        self.assertEqual(result['metrics']['entities']['f1'],1)
        self.assertEqual(result['metrics']['relations']['f1'],1)
        self.assertEqual(result['matching']['correct'],2)
    def test_span_error_is_fp_and_fn(self):
        p=prediction();p['entities'][0]['start']=1
        result,_=score([p],[annotated()])
        self.assertEqual(result['metrics']['entities']['tp'],1)
        self.assertEqual(result['metrics']['entities']['fp'],1)
        self.assertEqual(result['metrics']['entities']['fn'],1)
        self.assertEqual(result['metrics']['relations']['f1'],0)
    def test_wrong_direction(self):
        p=prediction();p['relations'][0].update(head='w',tail='m')
        result,_=score([p],[annotated()])
        self.assertEqual(result['metrics']['relations']['tp'],0)
        self.assertEqual(result['metrics']['relations']['fp'],1)
        self.assertEqual(result['metrics']['relations']['fn'],1)
    def test_unresolved_link_not_claimed_grounded(self):
        p=prediction();p['entities'][1]['canonical_id']=None
        result,_=score([p],[annotated()])
        self.assertEqual(result['metrics']['text_relations']['f1'],1)
        self.assertEqual(result['metrics']['relations']['tp'],0)
        self.assertEqual(result['metrics']['relations']['fn'],1)
        self.assertEqual(result['matching']['correct'],1)
        self.assertEqual(result['matching']['unresolved_total'],1)
        self.assertEqual(result['matching']['accuracy_all_checked'],0.5)
    def test_wrong_id_is_not_correct_relation(self):
        p=prediction();p['entities'][1]['canonical_id']='work:synthetic:other'
        result,_=score([p],[annotated()])
        self.assertEqual(result['metrics']['entities']['f1'],1)
        self.assertEqual(result['metrics']['relations']['f1'],0)
        self.assertEqual(result['matching']['incorrect_resolved'],1)
    def test_uncertain_gold_ids_have_explicit_exclusions(self):
        g=annotated();g['entities'][1]['canonical_id']=None
        result,_=score([prediction()],[g])
        self.assertEqual(result['matching']['excluded_reference_identity_uncertain'],1)
        self.assertEqual(result['reference_relations_without_resolved_ids'],1)
    def test_duplicate_documents_rejected(self):
        with self.assertRaises(ValueError):score([prediction(),prediction()],[annotated()])
    def test_pending_human_review_rejected(self):
        g=annotated();g['review_status']='pending'
        with self.assertRaises(ValueError):validate_gold(g,DOC)
    def test_automatic_labels_not_human_gold(self):
        g=annotated();g['annotation_method']='assistant'
        with self.assertRaises(ValueError):validate_gold(g,DOC)
    def test_approved_blank_needs_explicit_confirmations(self):
        g=annotated();g.update(entities=[],relations=[])
        with self.assertRaises(ValueError):validate_gold(g,DOC)
        g.update(no_entities_confirmed=True,no_positive_relations_confirmed=True)
        validate_gold(g,DOC)
    def test_bad_offsets_rejected(self):
        g=annotated();g['entities'][0]['text']='Different'
        with self.assertRaises(ValueError):validate_gold(g,DOC)
    def test_reference_work_needs_provenance(self):
        g=annotated();g['entities'][1]['identity_source_url']=''
        with self.assertRaises(ValueError):validate_gold(g,DOC)
    def test_human_fixture_schema_valid(self):
        validate_gold(annotated(),DOC)
if __name__=='__main__':unittest.main(verbosity=2)

