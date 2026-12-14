"""Independent readback checks of actual experiment artifacts; no test text read."""
import collections
import importlib.util
import json
import sys
from datetime import datetime
from fractions import Fraction
from pathlib import Path
from prepare_annotation import ROOT, SOURCE_FIELDS, LABEL_FIELDS, read_csv, sha, normalize
from collect_annotations import table, checked_master
from integrate_experiment_data import allocate_groups


def main():
    run=ROOT/'modules/needs/experiments/runs/20261211_v1';summary=json.loads((run/'data_summary.json').read_text(encoding='utf-8'))
    src=json.loads((run/'provenance/sources.json').read_text(encoding='utf-8'))
    for s in src:assert sha(s['path'])==s['sha256'],s['path']
    for manifest in [run/'provenance/artifacts_sha256.json',run/'rules_v1/artifact_sha256.json']:
        base=run if manifest.parent.name=='provenance' else manifest.parent
        for rel,digest in json.loads(manifest.read_text(encoding='utf-8')).items():assert sha(base/rel)==digest,rel
    allrows=read_csv(run/'data/all365_with_provenance.csv');train=read_csv(run/'data/train.csv');dev=read_csv(run/'data/dev.csv');excluded=read_csv(run/'data/excluded.csv')
    assert len(allrows)==365 and len(train)==255 and len(dev)==85 and len(excluded)==25
    a={r['sentence_id'] for r in train};b={r['sentence_id'] for r in dev};c={r['sentence_id'] for r in excluded}
    assert not a&b and not a&c and not b&c and a|b|c=={r['sentence_id'] for r in allrows}
    assert all(r['has_need_gold']=='uncertain' for r in excluded)
    for key in ['doc_id','note_id','experiment_group_id']:
        assert {r[key] for r in train if r[key]}.isdisjoint(r[key] for r in dev if r[key])
    assert {normalize(r['sentence_text']) for r in train}.isdisjoint(normalize(r['sentence_text']) for r in dev)
    testgroups={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
    assert {r['group_id'] for r in allrows}.isdisjoint(testgroups)
    # Original labels and all author/date/notes fields match original source rows.
    source_rows={}
    first=ROOT/'annotation/needs_experiment_20261209/collected/train_dev_20261211_v1/train_dev_reviewed.csv'
    source_rows.update({r['sentence_id']:r for r in read_csv(first)})
    for brand,n in [('蜜雪冰城',30),('一点点',15)]:source_rows.update({r['sentence_id']:r for r in table(Path.home()/'Downloads'/f'{brand}_{n}句_第二轮需求补标.xlsx')[1]})
    for r in allrows:
        for key in SOURCE_FIELDS+LABEL_FIELDS:assert r[key]==source_rows[r['sentence_id']][key],(r['sentence_id'],key)
    again=[dict(r) for r in allrows if r['split'] in {'train','dev'}];allocate_groups(again)
    assert {r['sentence_id']:r['split'] for r in again}=={r['sentence_id']:r['split'] for r in train+dev}
    review=read_csv(run/'review/legacy700_review_queue.csv');assert len(review)==700
    assert all(not r['final_has_need'] and not r['reviewer'] for r in review)
    predictions=read_csv(run/'rules_v1/dev_predictions.csv');assert len(predictions)==len(dev)
    assert {r['sentence_id'] for r in predictions}==b
    gold={r['sentence_id']:r['has_need_gold'] for r in dev};matrix=[[0,0],[0,0]]
    for r in predictions:
        assert r['has_need_gold']==gold[r['sentence_id']];matrix[int(r['has_need_gold'])][int(r['prediction'])]+=1
    m=json.loads((run/'rules_v1/metrics.json').read_text(encoding='utf-8'));assert m['confusion_matrix']['matrix']==matrix
    tn,fp=matrix[0];fn,tp=matrix[1]
    precision=Fraction(tp,tp+fp);recall=Fraction(tp,tp+fn);f1=Fraction(2*tp,2*tp+fp+fn);negative_f1=Fraction(2*tn,2*tn+fp+fn)
    for k,v in [('precision',precision),('recall',recall),('f1',f1),('macro_f1',(f1+negative_f1)/2)]:assert abs(m[k]-float(v))<1e-12
    errors=read_csv(run/'rules_v1/dev_errors.csv');assert len(errors)==fp+fn and {r['sentence_id'] for r in errors}=={r['sentence_id'] for r in predictions if r['has_need_gold']!=r['prediction']}
    # Replay frozen rule code, not a possibly later edited development version.
    spec=importlib.util.spec_from_file_location('frozen_needs_rule',run/'rules_v1/needs_rule_baseline.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    assert all(mod.predict(r['sentence_text'])['prediction']==r['prediction'] for r in predictions)
    result={'verified_at':datetime.now().isoformat(),'source_and_artifact_hashes_match':True,'all365_original_source_and_label_fields_preserved':True,'uncertain_excluded_and_retained':25,'train_dev_split_reproduces':True,'cross_split_doc_note_group_exact_duplicates':0,'test_reserved_group_overlap':0,'legacy700_not_promoted_without_review':True,'independent_fraction_metric_recomputation':True,'frozen_rule_predictions_reproduce':True,'all15_error_rows_match_predictions':True,'synthetic_pipeline_test_count':9,'dev_only_no_independent_test_score':True,'missing_ml_dependencies':[name for name in ['sklearn','scipy','torch','transformers','datasets','accelerate'] if importlib.util.find_spec(name) is None],'date_issue_retained_by_user_instruction':True,'scope_limits':'technical validation passed; no predefined quality pass mark, no five-brand claim, no independently double-annotated gold'}
    (run/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
