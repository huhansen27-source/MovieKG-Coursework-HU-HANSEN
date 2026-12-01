"""Synthetic end-to-end scoring smoke test, isolated from real held-out data."""
import contextlib,hashlib,io,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import evaluate_extraction as evaluator
from test_evaluation_metrics import DOC,annotated,prediction

def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj)+'\n',encoding='utf-8')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

class ScoringPipelineTests(unittest.TestCase):
    def test_completed_scoring_archives_gold_and_preserves_predictions(self):
        with tempfile.TemporaryDirectory(prefix='moviekg_synthetic_score_') as tmp:
            root=Path(tmp).resolve()
            self.assertTrue(root.is_relative_to(Path(tempfile.gettempdir()).resolve()))
            out=root/'outputs/task2/evaluation';out.mkdir(parents=True)
            text=root/'data/raw/synthetic.jsonl';write(text,DOC)
            gold=root/'data/annotations/synthetic_gold.jsonl';write(gold,annotated())
            write(out/'freeze.json',dict(synthetic=True))
            write(out/'dataset_lock.json',dict(evaluation_file=text.relative_to(root).as_posix(),evaluation_sha256=digest(text)))
            write(out/'instructor_confirmation.json',dict(status='pending'))
            methods=[]
            for name,pred in [('baseline',dict(document_id=DOC['document_id'],entities=[],relations=[])),('improved',prediction())]:
                run=out/'predictions'/name;path=run/'entity_relation_predictions.jsonl';write(path,pred)
                methods.append(dict(variant=name,run_id='synthetic_'+name,run_directory=run.relative_to(root).as_posix(),
                    prediction_path=path.relative_to(root).as_posix(),artifact_hashes={path.name:digest(path)}))
            write(out/'predictions_lock.json',dict(methods=methods,dataset_lock_sha256=digest(out/'dataset_lock.json'),
                freeze_sha256=digest(out/'freeze.json')))
            with patch.object(evaluator,'ROOT',root),patch.object(evaluator,'OUT',out),patch.object(evaluator,'check_frozen',lambda:None),patch.object(sys,'argv',['evaluate_extraction.py','--gold',str(gold)]),contextlib.redirect_stdout(io.StringIO()):
                evaluator.main()
            result=json.loads((out/'evaluation_report.json').read_text(encoding='utf-8'))
            self.assertEqual(result['status'],'computed_pending_instructor_scope_confirmation')
            self.assertEqual(result['methods'][0]['metrics']['entities']['f1'],0)
            self.assertEqual(result['methods'][1]['metrics']['entities']['f1'],1)
            self.assertEqual(result['methods'][1]['metrics']['relations']['f1'],1)
            self.assertEqual(result['methods'][1]['matching']['correct'],2)
            snapshots=list((out/'scoring_runs').glob('*/human_gold.jsonl'))
            self.assertEqual(len(snapshots),1)
            self.assertEqual(digest(snapshots[0]),digest(gold))
            for method in methods:
                for name,expected in method['artifact_hashes'].items():
                    self.assertEqual(digest(root/method['run_directory']/name),expected)
if __name__=='__main__':unittest.main(verbosity=2)

