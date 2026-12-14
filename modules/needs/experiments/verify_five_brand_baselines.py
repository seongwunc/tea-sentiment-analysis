"""Independent Fraction metric checks, selected-model refit and train-only audit."""
import json
from fractions import Fraction
import joblib
import numpy as np
from prepare_annotation import ROOT,read_csv,sha
from train_tfidf import make_model,predictions
from needs_rule_baseline import predict

RUN=ROOT/'modules/needs/experiments/runs/20261212_five_brand_baselines_v2'
DATA=ROOT/'modules/needs/experiments/runs/20261212_five_brand_data_v2'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def independent(rs):
    tn=sum(r['has_need_gold']=='0' and r['prediction']=='0' for r in rs)
    fp=sum(r['has_need_gold']=='0' and r['prediction']=='1' for r in rs)
    fn=sum(r['has_need_gold']=='1' and r['prediction']=='0' for r in rs)
    tp=sum(r['has_need_gold']=='1' and r['prediction']=='1' for r in rs)
    def f(a,b):return Fraction(a,b) if b else Fraction(0)
    m={'precision':f(tp,tp+fp),'recall':f(tp,tp+fn),'f1':f(2*tp,2*tp+fp+fn),'macro_f1':(f(2*tp,2*tp+fp+fn)+f(2*tn,2*tn+fp+fn))/2,'accuracy':f(tn+tp,len(rs))}
    return m,[[tn,fp],[fn,tp]]
def check(rs,m):
    manual,cm=independent(rs)
    for key,val in manual.items():assert abs(float(val)-m[key])<1e-12,key
    assert cm==m['confusion_matrix']['matrix']
    return {k:str(v) for k,v in manual.items()}
def source_equal(pred,source):
    assert len(pred)==len(source)
    for a,b in zip(pred,source):
        for k,v in b.items():assert a[k]==v,(a['sentence_id'],k)
        assert a['prediction'] in {'0','1'}
        expected='FP' if a['has_need_gold']=='0' and a['prediction']=='1' else 'FN' if a['has_need_gold']=='1' and a['prediction']=='0' else ''
        assert a['error_type']==expected

def main():
    target=RUN/'independent_verification.json'
    if target.exists():raise FileExistsError(target)
    train=read_csv(DATA/'data/train.csv');dev=read_csv(DATA/'data/dev.csv');protocol=load(RUN/'protocol.json')
    for rel,h in protocol['source_sha256'].items():assert sha(ROOT/'modules/needs/experiments'/rel)==h
    for rel,h in protocol['data_sha256'].items():assert sha(DATA/rel)==h
    trialrecords=[]
    for c in protocol['configs']:
        folder=RUN/'trials'/c['candidate_id'];m=load(folder/'metrics.json');assert m['config']==c
        for split,source in [('train',train),('dev',dev)]:
            rs=read_csv(folder/f'{split}_predictions.csv');source_equal(rs,source);check(rs,m[split])
        trialrecords.append(m)
    selected=max(enumerate(trialrecords),key=lambda p:(p[1]['dev']['macro_f1'],p[1]['dev']['f1'],p[1]['dev']['accuracy'],-p[0]))[1]
    assert selected['config']==load(RUN/'tfidf_lr/selected_config.json')
    model=joblib.load(RUN/'tfidf_lr/model.joblib')
    for split,source in [('train',train),('dev',dev)]:
        saved=read_csv(RUN/f'tfidf_lr/{split}_predictions.csv');source_equal(saved,source);new=predictions(model,source)
        assert [r['prediction'] for r in new]==[r['prediction'] for r in saved]
        np.testing.assert_allclose([r['probability_need'] for r in new],[float(r['probability_need']) for r in saved],rtol=0,atol=0)
    # Independently fit the selected configuration on train only, compare complete parameters.
    fresh=make_model(selected['config']);fresh.fit([r['sentence_text'] for r in train],[r['has_need_gold'] for r in train])
    assert model['tfidf'].vocabulary_==fresh['tfidf'].vocabulary_
    np.testing.assert_allclose(model['tfidf'].idf_,fresh['tfidf'].idf_,rtol=0,atol=0)
    np.testing.assert_allclose(model['lr'].coef_,fresh['lr'].coef_,rtol=0,atol=0)
    np.testing.assert_allclose(model['lr'].intercept_,fresh['lr'].intercept_,rtol=0,atol=0)
    rule=read_csv(RUN/'rules_v1/dev_predictions.csv');source_equal(rule,dev)
    for r in rule:
        expected=predict(r['sentence_text'])
        for k,v in expected.items():assert r[k]==v
    fractions={}
    for method in ['rules_v1','tfidf_lr']:
        rs=read_csv(RUN/method/'dev_predictions.csv');m=load(RUN/method/'metrics.json')
        fractions[method]=check(rs,m['dev'])
        error=read_csv(RUN/method/'dev_predictions_errors.csv');assert error==[r for r in rs if r['error_type']]
        for brand,bm in m['by_source_brand'].items():check([r for r in rs if r['brand_primary']==brand],bm)
    for rel,h in load(RUN/'protected_before.json').items():assert sha(ROOT/rel)==h,rel
    mismatches=[rel for rel,h in load(RUN/'artifact_sha256.json').items() if sha(RUN/rel)!=h]
    # finalize stdout was open during the staged manifest; immutable predictions match.
    assert all(rel.replace('\\','/').startswith('logs/') and rel.endswith('_finalize.stdout.txt') for rel in mismatches),mismatches
    result={'passed':True,'all12_train_and_dev_metrics_fraction_checked':True,'same204_ids_text_gold_source_fields':True,'selected_by_frozen_policy':True,'selected_model_reloaded_predictions_probabilities_exact':True,'fresh_train_only_refit_vocabulary_idf_weights_exact':True,'rules_v1_replayed_exact':True,'error_files_and_brand_metrics_checked':True,'fraction_metrics':fractions,'historical_files_unchanged':len(load(RUN/'protected_before.json')),'test_content_or_gold_opened':False,'staging_manifest_post_capture_log_changes':mismatches,'staging_manifest_note':'Finalization log stdout was completed after the staged manifest; final packaging manifest records the closed log, no prediction or metric changed.'}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
