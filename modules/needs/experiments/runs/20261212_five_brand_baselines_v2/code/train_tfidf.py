"""Train-only TF-IDF/LR fits, fixed dev selection. Never loads blind-test data.
Run with .venv-tfidf/Scripts/python.exe -X utf8 modules/needs/experiments/train_tfidf.py
A run refuses overwrite; frozen 20261211_v1 remains unchanged.
"""
import argparse, collections, itertools, json, platform, shutil, subprocess, sys, time, warnings
from datetime import datetime
from pathlib import Path
import joblib
import numpy as np
import scipy
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import precision_recall_fscore_support, accuracy_score, confusion_matrix
from prepare_annotation import ROOT, read_csv, write_csv, sha
from evaluate_rules import metrics


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')


def frozen_check(old):
    manifest=json.loads((old/'final_artifact_sha256.json').read_text(encoding='utf-8'))
    for rel, digest in manifest.items():
        assert sha(old/rel)==digest, rel
    return manifest


def make_model(config):
    return Pipeline([
        ('tfidf',TfidfVectorizer(analyzer='char',ngram_range=tuple(config['ngram_range']),
            min_df=1,sublinear_tf=True,norm='l2',smooth_idf=True,lowercase=True)),
        ('lr',LogisticRegression(alpha=config['alpha'],class_weight=config['class_weight'],
            solver='lbfgs',l1_ratio=0.,max_iter=2000,tol=1e-6,random_state=20261212))])


def predictions(model, rows):
    probability=model.predict_proba([r['sentence_text'] for r in rows])[:,list(model.classes_).index('1')]
    result=[]
    for row,p in zip(rows,probability):
        r=dict(row);r['probability_need']=float(p);r['prediction']='1' if p>=.5 else '0'
        r['error_type']='FP' if r['has_need_gold']=='0' and r['prediction']=='1' else 'FN' if r['has_need_gold']=='1' and r['prediction']=='0' else ''
        result.append(r)
    return result


def score(rows):
    return metrics([r['has_need_gold'] for r in rows],[r['prediction'] for r in rows])


def independent_metrics_check(rows, result):
    y=[r['has_need_gold'] for r in rows];p=[r['prediction'] for r in rows]
    pre,rec,f1,_=precision_recall_fscore_support(y,p,average='binary',pos_label='1',zero_division=0)
    macro=precision_recall_fscore_support(y,p,average='macro',zero_division=0)[2]
    for key,v in [('precision',pre),('recall',rec),('f1',f1),('macro_f1',macro),('accuracy',accuracy_score(y,p))]:
        assert abs(result[key]-v)<1e-12,key
    assert result['confusion_matrix']['matrix']==confusion_matrix(y,p,labels=['0','1']).tolist()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='modules/needs/experiments/runs/20261212_tfidf_v1');args=ap.parse_args()
    old=ROOT/'modules/needs/experiments/runs/20261211_v1';out=(ROOT/args.out).resolve()
    assert out.is_relative_to(ROOT)
    if out.exists():raise FileExistsError('Never overwrite an experiment run')
    frozen=frozen_check(old);train=read_csv(old/'data/train.csv');dev=read_csv(old/'data/dev.csv')
    assert len(train)==255 and len(dev)==85
    assert {r['has_need_gold'] for r in train+dev}=={'0','1'}
    for key in ['sentence_id','doc_id','note_id','experiment_group_id']:
        assert not ({r[key] for r in train if r[key]} & {r[key] for r in dev if r[key]})
    rules=read_csv(old/'rules_v1/dev_predictions.csv')
    assert [(r['sentence_id'],r['has_need_gold']) for r in rules]==[(r['sentence_id'],r['has_need_gold']) for r in dev]
    reserved={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
    assert not reserved & {r['group_id'] for r in train+dev}
    out.mkdir(parents=True);(out/'search_predictions').mkdir();(out/'code').mkdir()
    for p in [Path(__file__),Path(__file__).with_name('evaluate_rules.py'),Path(__file__).with_name('prepare_annotation.py'),Path(__file__).with_name('needs_rule_baseline.py')]:shutil.copy2(p,out/'code'/p.name)
    dump(out/'frozen_v1_before.json',frozen)
    configs=[{'candidate_id':f'lr_{i:02d}','ngram_range':list(ng),'alpha':alpha,'equivalent_C':1/alpha,'class_weight':weight} for i,(ng,alpha,weight) in enumerate(itertools.product([(1,3),(2,4)],[.1,1.,10.],[None,'balanced']),1)]
    protocol={'frozen_at_before_any_fit':datetime.now().isoformat(),'n_train':255,'n_dev':85,
        'configs':configs,'selection':'highest dev macro_f1, then positive f1, then accuracy, then earliest listed candidate',
        'threshold':.5,'fit_scope':'train only, including vocabulary, IDF and class weights; no final train+dev refit',
        'sklearn_api_note':'1.10 alpha replaces deprecated C; alpha=1/C, l1_ratio=0 means L2',
        'independent_test_used':False,'seed':20261212,'train_sha256':sha(old/'data/train.csv'),'dev_sha256':sha(old/'data/dev.csv'),
        'label_limitations':'single-human reviewed AI-assisted labels; second round AI-prelabel then user correction; four source brands only; dev is not independent gold test',
        'cost':'12 small CPU fits, no API/model downloads'}
    dump(out/'protocol.json',protocol)
    # Protocol is saved before training and scoring; fixed 12 trials, no error-driven expansion.
    start=time.perf_counter();trials=[];best=None;best_model=None
    for config in configs:
        t=time.perf_counter();model=make_model(config)
        with warnings.catch_warnings(record=True) as ws:
            warnings.simplefilter('always');model.fit([r['sentence_text'] for r in train],[r['has_need_gold'] for r in train])
        if any(issubclass(w.category,ConvergenceWarning) for w in ws):raise RuntimeError('Model did not converge')
        train_pred=predictions(model,train);dev_pred=predictions(model,dev)
        tm=score(train_pred);dm=score(dev_pred);independent_metrics_check(dev_pred,dm)
        trial={'config':config,'train':tm,'dev':dm,'seconds':time.perf_counter()-t,'vocabulary_size':len(model['tfidf'].vocabulary_),
            'iterations':model['lr'].n_iter_.tolist(),'warnings':[str(w.message) for w in ws]};trials.append(trial)
        write_csv(out/'search_predictions'/f"{config['candidate_id']}.csv",list(dev_pred[0]),dev_pred)
        key=(dm['macro_f1'],dm['f1'],dm['accuracy'],-len(trials))
        if best is None or key>best:best=key;best_model=model;selected=trial;selected_train=train_pred;selected_dev=dev_pred
    dump(out/'search_results.json',trials);dump(out/'selected_config.json',selected['config'])
    write_csv(out/'search_scores.csv',['candidate_id','ngram_range','alpha','equivalent_C','class_weight','train_f1','train_macro_f1','dev_precision','dev_recall','dev_f1','dev_macro_f1','dev_accuracy'],[
        dict(t['config'],train_f1=t['train']['f1'],train_macro_f1=t['train']['macro_f1'],**{'dev_'+k:t['dev'][k] for k in ['precision','recall','f1','macro_f1','accuracy']}) for t in trials])
    for split,rs in [('train',selected_train),('dev',selected_dev)]:
        write_csv(out/f'{split}_predictions.csv',list(rs[0]),rs)
    write_csv(out/'dev_errors.csv',list(selected_dev[0]),[r for r in selected_dev if r['error_type']])
    dm=selected['dev'];cm=dm['confusion_matrix']
    write_csv(out/'confusion_matrix.csv',['gold_label','pred0','pred1'],[{'gold_label':'0','pred0':cm['TN'],'pred1':cm['FP']},{'gold_label':'1','pred0':cm['FN'],'pred1':cm['TP']}])
    result={'evaluation_scope':'dev used for selection, not independent test','train':selected['train'],'dev':dm,
        'by_source_brand':{b:score([r for r in selected_dev if r['brand_primary']==b]) for b in sorted({r['brand_primary'] for r in dev})},
        'train_dev_f1_gap':selected['train']['f1']-dm['f1'],
        'dev_actual_counts':dict(collections.Counter(r['has_need_gold'] for r in dev)),
        'dev_prediction_counts':dict(collections.Counter(r['prediction'] for r in selected_dev)),
        'independent_test_used':False,'rules_v1':score(rules),'delta_f1_vs_rules':dm['f1']-score(rules)['f1']}
    dump(out/'metrics.json',result)
    write_csv(out/'rules_vs_tfidf.csv',['model','n','precision','recall','f1','macro_f1','accuracy','TN','FP','FN','TP'],[
        dict(model=name,**{k:m[k] for k in ['n','precision','recall','f1','macro_f1','accuracy']},**{k:m['confusion_matrix'][k] for k in ['TN','FP','FN','TP']}) for name,m in [('rules_v1',score(rules)),('tfidf_lr',dm)]])
    comparison=[{'sentence_id':a['sentence_id'],'has_need_gold':a['has_need_gold'],'rules_prediction':a['prediction'],'tfidf_prediction':b['prediction'],'tfidf_probability':b['probability_need'],'sentence_text':b['sentence_text']} for a,b in zip(rules,selected_dev)]
    write_csv(out/'paired_predictions.csv',list(comparison[0]),comparison)
    joblib.dump(best_model,out/'model.joblib')
    replay=joblib.load(out/'model.joblib');assert predictions(replay,dev)==selected_dev
    # Independently refit vocabulary/IDF on train only and compare to saved vectorizer.
    vec=best_model['tfidf'];fresh=TfidfVectorizer(**vec.get_params()).fit([r['sentence_text'] for r in train])
    assert fresh.vocabulary_==vec.vocabulary_;np.testing.assert_allclose(fresh.idf_,vec.idf_)
    vocab=vec.vocabulary_;analyze=vec.build_analyzer();train_tokens=set().union(*(set(analyze(r['sentence_text'])) for r in train));dev_tokens=set().union(*(set(analyze(r['sentence_text'])) for r in dev))
    assert set(vocab)<=train_tokens;assert not (dev_tokens-train_tokens)&set(vocab)
    names=vec.get_feature_names_out();weights=best_model['lr'].coef_[0];order=np.argsort(weights)
    write_csv(out/'top_coefficients.csv',['feature','coefficient','direction'],[{'feature':str(names[i]),'coefficient':float(weights[i]),'direction':direction} for direction,ids in [('negative',order[:40]),('positive',order[-40:][::-1])] for i in ids])
    freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True)
    (out/'requirements.lock.txt').write_text(freeze.stdout,encoding='utf-8')
    dump(out/'environment.json',{'python_executable':sys.executable,'python':sys.version,'platform':platform.platform(),'sklearn':sklearn.__version__,'scipy':scipy.__version__,'numpy':np.__version__,'joblib':joblib.__version__,'isolated_environment':sys.prefix!=sys.base_prefix,'base_python':sys.base_prefix})
    assert frozen_check(old)==frozen
    dump(out/'verification.json',{'frozen_old_run_54_files_unchanged':True,'same_85_ids_order_and_gold_as_rules':True,'train_dev_group_disjoint':True,'reserved_test_group_overlap':0,'model_reload_exact_predictions':True,'manual_metrics_match_sklearn':True,'vocabulary_and_idf_refit_train_only_match':True,'dev_exclusive_ngrams_in_vocabulary':0,'independent_test_opened':False,'all_12_models_converged':True})
    dump(out/'execution.json',{'argv':sys.argv,'executed_at':datetime.now().isoformat(),'seconds':time.perf_counter()-start,'fits':12,'train_rows':len(train),'dev_rows':len(dev),'independent_test_used':False,'protocol_sha256':sha(out/'protocol.json')})
    dump(out/'artifact_sha256.json',{str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()})
    print(json.dumps({'selected':selected['config'],'train_f1':selected['train']['f1'],'dev':dm,'delta_f1_vs_rules':result['delta_f1_vs_rules']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()