"""Record the development method checkpoint without claiming independent accuracy."""
from datetime import datetime, timezone
from graph_io import ROOT
from ingest_development_review import load, read, write, digest
from prepare_evaluation import check_frozen, OUT as EVALUATION


def main():
    check_frozen()
    out=ROOT/'outputs/task2/expansion50/context_development_v2'
    current=load(out/'latest_run.json')
    run=ROOT/current['run_directory']
    for name,sha in current['hashes'].items():
        assert digest(run/name)==sha
    assert current['exact_replay_passed'] and not current['graph_import_performed']
    lock=load(EVALUATION/'dataset_lock.json')
    predictions=load(EVALUATION/'predictions_lock.json')
    assert digest(ROOT/lock['evaluation_file'])==lock['evaluation_sha256']
    assert digest(ROOT/'data/raw/expanded/development_all.jsonl')==lock['development_sha256']
    assert digest(EVALUATION/'freeze.json')==predictions['freeze_sha256']
    assert digest(EVALUATION/'dataset_lock.json')==predictions['dataset_lock_sha256']
    n=0
    for method in predictions['methods']:
        for name,sha in method['artifact_hashes'].items():
            assert digest(ROOT/method['run_directory']/name)==sha
            n+=1
    for example in current['protected_uncertain_examples']:
        assert example['decisions'] and all(x['status']!='accepted' for x in example['decisions'])
    previous=load(ROOT/'outputs/task2/expansion50/automatic_development_complete/verified_comparison.json')
    llm=load(ROOT/'outputs/task2/expansion50/llm_development/preparation_report.json')
    tests=[dict(file='tests/test_context_extraction_v2.py',test_cases=13,observed_exit_code=0),
           dict(file='tests/test_llm_development_contract.py',test_cases=6,observed_exit_code=0)]
    for t in tests:
        t['sha256']=digest(ROOT/t['file'])
    verification=dict(verified_at_utc=datetime.now(timezone.utc).isoformat(),passed=True,
                      frozen_prediction_artifacts_verified=n,uncertain_regressions_protected=True,
                      run_hashes_valid=True,exact_replay_recorded=True,
                      observed_unittest_runs=tests,total_observed_tests_passed=19,
                      test_evidence='Observed unittest executions in this session; synthetic tests, not human reference labels.',
                      llm_requests_prepared=llm['requests'],llm_api_calls=0,
                      final_method_freeze_complete=False,new_evaluation_prose_accessed=False)
    write(out/'verification.json',verification)
    rows=[dict(method=r['variant']+' v1.0.2',raw=r['raw_candidates'],accepted=r['accepted'],rejected=r['rejected'],unresolved=r['unresolved'],pairs=r['distinct_accepted_pairs']) for r in previous['results']]
    rows.append(dict(method='context '+current['method_version'],raw=current['raw_candidates'],accepted=current['decisions'].get('accepted',0),rejected=current['decisions'].get('rejected',0),unresolved=current['decisions'].get('unresolved',0),pairs=current['distinct_accepted_pairs']))
    write(out/'development_comparison.json',dict(rows=rows,controlled_ablation=False,independent_metrics=None,
          changed_components=current['changes'],human_seed_overlap_is_not_recall=True))
    lines=['# Contextual development method and LLM preparation', '',
           'HU HANSEN | 7 November 2026. Development checkpoint; final methods are not frozen.', '',
           '## Method changes', '',
           'The new module is separate from the original frozen v1.0.2 code. It preserves parenthetical titles and initials during sentence splitting; detects based upon; matches explicit same-name novels, author/year references and source-scoped links; resolves prior book references and explicitly named first novels; and preserves exact context offsets.', '',
           'Entity reference data were enriched only from development review: explicit title/author aliases, publication years and a known nonfiction type. This is a gazetteer of work identities, not a hardcoded movie-to-work answer table. No review item IDs or accepted movie/work mappings occur in the extraction algorithm.', '',
           'Remake chains are not treated as transitive. Early development-project identity stays unresolved without explicit attribution. Unknown and ambiguous identities stay unresolved. The approved graph is unchanged by this experiment.', '',
           '## Development diagnostics', '',
           'All methods below use the same 96 saved documents (90 complete paragraphs plus 6 excerpts) from 30 development films. The contextual method also changes reference data and multiple processing components, so this is not a controlled one-component ablation.', '',
           '| Method | Candidates | Accepted automatically | Rejected | Unresolved | Distinct accepted pairs |',
           '| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in rows:
        lines.append(f"| {r['method']} | {r['raw']} | {r['accepted']} | {r['rejected']} | {r['unresolved']} | {r['pairs']} |")
    lines+=['', 'The contextual method overlaps all 17 positive development pairs from the recent human audit. Those positives were used during development and are not exhaustive gold. This is not recall, precision, F1 or independent evidence of superiority. Automatically accepted rows are not newly human-approved source spans.', '',
            'The three protected audit examples remain unresolved: A Man Called Otto remake chain, Pinocchio 2022 Wikipedia remake chain, and The Amateur 2006 project. Existing direct evidence for some of these film/work pairs remains independently valid.', '',
            'Both raw outputs and intermediate development versions are preserved. The latest run is `'+current['run_directory']+'`. Its input documents, registry, type references, movie snapshot, code, raw candidates, exact context evidence and three decision files are pinned. Exact replay and input/output hashes passed. Thirteen contextual-rule tests and six LLM contract tests passed. Original frozen data and '+str(n)+' locked prediction artifacts passed checks.', '',
            '## LLM experiment preparation', '',
            'Thirty provider-neutral requests are prepared, one per development movie, covering all 96 documents. They contain source texts and movie metadata, without human decisions or accepted relation pairs. The prompt requires exact character-offset evidence, separate work identity and relationship certainty, negative/loose qualifiers, and explicit treatment of remake chains and project ambiguity.', '',
            'The response validator checks document coverage, movie-ID scope, JSON fields and exact source/context spans. Raw responses are preserved before validation. Passing these checks does not prove semantic correctness or authorize graph import. Six synthetic contract tests exercise invented quotes, wrong offsets, omitted documents, foreign context and invented IDs; they are not model outputs.', '',
            'No configured API credential names, Ollama executable or active Ollama/LM Studio default endpoints were detected. No model was called or downloaded. Provider, endpoint/model identifier and locally supplied authentication (where needed) must be chosen before actual execution. Do not place API keys in source code, reports or chat.', '',
            'Prepared requests: `outputs/task2/expansion50/llm_development/requests.jsonl`. Preparation metadata explicitly records model=null and zero API calls. This workflow currently prepares requests and validates locally retained responses; a provider execution adapter will be implemented after the backend is selected.', '',
            '## Next experimental steps', '',
            'Run an actual configured LLM pilot on development text, compare its unedited output against the same review policy, and document its model/settings/latency/cost. Complete necessary development review and controlled comparisons before deciding on the final method.', '',
            'Freeze code, prompt, registry, settings, corpus-selection and scoring policy before fetching the 10 newly reserved evaluation films. The original 10 evaluation films have already been seen and cannot establish independence for this newly tuned method; report them separately from the fresh evaluation group. No new evaluation prose has been collected in this step. Independent metrics and a clean rebuild of the expanded graph remain outstanding.']
    (ROOT/'docs/context_development_and_llm_plan.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('CONTEXT_CHECKPOINT_VERIFIED: 19 synthetic tests; original frozen artifacts unchanged; zero LLM calls.')


if __name__=='__main__':
    main()
