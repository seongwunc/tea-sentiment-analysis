"""Frozen five-brand rules-v1 and train-only TF-IDF/LR; bounded, append-only trials."""
import argparse, collections, itertools, json, platform, shutil, subprocess, sys, time, warnings
from datetime import datetime
from pathlib import Path
import joblib
import numpy as np
import scipy
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from prepare_annotation import ROOT,read_csv,write_csv,sha,normalize
from needs_rule_baseline import predict,configuration
from evaluate_rules import metrics
from train_tfidf import make_model,predictions,score,independent_metrics_check

EXP=ROOT/'modules/needs/experiments'
DATA=EXP/'runs/20261212_five_brand_data_v2'
RUN=EXP/'runs/20261212_five_brand_baselines_v2'

def load(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def check_inputs():
    for rel,h in load(DATA/'final_artifact_sha256.json').items():assert sha(DATA/rel)==h,rel
    summary=load(DATA/'data_summary.json');assert summary['data_audit_passed_for_current_scope']
    train=read_csv(DATA/'data/train.csv');dev=read_csv(DATA/'data/dev.csv')
    assert len(train)==601 and len(dev)==204
    for key in ['sentence_id','doc_id','note_id','group_id','experiment_group_id']:
        assert not {r[key] for r in train if r[key]} & {r[key] for r in dev if r[key]},key
    return train,dev

def check_frozen():
    assert not (RUN/'complete.json').exists(),'Completed run is immutable'
    p=load(RUN/'protocol.json')
    for rel,h in p['source_sha256'].items():assert sha(EXP/rel)==h,rel
    for rel,h in p['data_sha256'].items():assert sha(DATA/rel)==h,rel
    return p

def saved_predictions(path,rs):
    write_csv(path,list(rs[0]),rs)
    write_csv(path.with_name(path.stem+'_errors.csv'),list(rs[0]),[r for r in rs if r['error_type']])

def cm_csv(path,m):
    c=m['confusion_matrix'];write_csv(path,['gold_label','pred0','pred1'],[{'gold_label':'0','pred0':c['TN'],'pred1':c['FP']},{'gold_label':'1','pred0':c['FN'],'pred1':c['TP']}])

def init():
    if RUN.exists():raise FileExistsError(RUN)
    train,dev=check_inputs()
    assert sha(EXP/'needs_rule_baseline.py')==sha(EXP/'runs/20261211_v1/rules_v1/needs_rule_baseline.py')
    assert sha(EXP/'evaluate_rules.py')==sha(EXP/'runs/20261211_v1/rules_v1/evaluate_rules.py')
    # Snapshot all historical runs and UI before the first new score.
    protected={}
    for folder in [EXP/'runs',ROOT/'modules/needs/output']:
        for p in folder.rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts:protected[str(p.relative_to(ROOT))]=sha(p)
    protected['app.py']=sha(ROOT/'app.py')
    for name in ['rules_v1','tfidf_lr','trials','code','logs']:(RUN/name).mkdir(parents=True,exist_ok=True)
    sources=['run_five_brand_baselines.py','train_tfidf.py','needs_rule_baseline.py','evaluate_rules.py','prepare_annotation.py']
    for name in sources:shutil.copy2(EXP/name,RUN/'code'/name)
    configs=[{'candidate_id':f'lr_{i:02d}','ngram_range':list(ng),'alpha':alpha,'equivalent_C':1/alpha,'class_weight':weight} for i,(ng,alpha,weight) in enumerate(itertools.product([(1,3),(2,4)],[.1,1.,10.],[None,'balanced']),1)]
    protocol={'frozen_at_before_any_score':datetime.now().isoformat(),'data_version':'five_brand_v2','n_train':601,'n_dev':204,'configs':configs,'selection':'highest dev macro_f1, then positive f1, then accuracy, then earliest listed candidate','threshold':.5,'seed':20261212,'features':'sentence_text verbatim only; char TF-IDF train-only vocabulary and IDF, min_df1/sublinear/l2/smooth_idf','fit_scope':'train601 only; no dev fitting; no train+dev refit; fresh model per candidate; never load old model','rules_version':configuration()['version'],'sklearn_regularization':'alpha=1/C in installed sklearn1.10, L2 l1_ratio0, lbfgs max_iter2000 tol1e-6','dev_exposure':'new split contains54 former training rows; use only freshly fitted models; development not blind test','limitations':'single-human labels with AI assistance; conservative giant component; source brand not target-brand gold','independent_test_used':False,'paid_api_calls':0,'source_sha256':{name:sha(EXP/name) for name in sources},'data_sha256':{name:sha(DATA/name) for name in ['data/train.csv','data/dev.csv','data/excluded.csv','data_summary.json']}}
    dump(RUN/'protocol.json',protocol);dump(RUN/'protected_before.json',protected)
    (RUN/'requirements.lock.txt').write_text(subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True).stdout,encoding='utf-8')
    dump(RUN/'environment.json',{'executable':sys.executable,'python':sys.version,'platform':platform.platform(),'sklearn':sklearn.__version__,'scipy':scipy.__version__,'numpy':np.__version__,'joblib':joblib.__version__,'isolated':sys.prefix!=sys.base_prefix,'dependencies_installed_or_changed':False})
    rules=[]
    for r in dev:
        v=dict(r);v.update(predict(r['sentence_text']));v['error_type']='FP' if v['has_need_gold']=='0' and v['prediction']=='1' else 'FN' if v['has_need_gold']=='1' and v['prediction']=='0' else '';rules.append(v)
    saved_predictions(RUN/'rules_v1/dev_predictions.csv',rules)
    m=score(rules);independent_metrics_check(rules,m)
    dump(RUN/'rules_v1/metrics.json',{'dev':m,'by_source_brand':{b:score([r for r in rules if r['brand_primary']==b]) for b in sorted({r['brand_primary'] for r in rules})},'fit_performed':False,'independent_test_used':False})
    dump(RUN/'rules_v1/rule_config.json',configuration());cm_csv(RUN/'rules_v1/confusion_matrix.csv',m)
    print(json.dumps({'initialized':True,'rules_dev':m},ensure_ascii=False))

def trial(count):
    protocol=check_frozen();train,dev=check_inputs();done=0
    for c in protocol['configs']:
        folder=RUN/'trials'/c['candidate_id']
        if (folder/'complete.json').exists():continue
        assert not folder.exists(),'Partial trial directory requires explicit recovery review'
        folder.mkdir();start=time.perf_counter();model=make_model(c)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always');model.fit([r['sentence_text'] for r in train],[r['has_need_gold'] for r in train])
        assert not any(issubclass(w.category,ConvergenceWarning) for w in caught),'Convergence failed'
        tr=predictions(model,train);dv=predictions(model,dev);tm=score(tr);dm=score(dv)
        independent_metrics_check(dv,dm);independent_metrics_check(tr,tm)
        joblib.dump(model,folder/'model.joblib');saved_predictions(folder/'dev_predictions.csv',dv)
        write_csv(folder/'train_predictions.csv',list(tr[0]),tr)
        record={'config':c,'train':tm,'dev':dm,'seconds':time.perf_counter()-start,'vocabulary_size':len(model['tfidf'].vocabulary_),'iterations':model['lr'].n_iter_.tolist(),'warnings':[str(w.message) for w in caught]}
        dump(folder/'metrics.json',record);dump(folder/'complete.json',{'completed':True,'model_sha256':sha(folder/'model.joblib'),'metrics_sha256':sha(folder/'metrics.json')})
        print(json.dumps({'trial':c['candidate_id'],'train_f1':tm['f1'],'dev_f1':dm['f1'],'dev_macro_f1':dm['macro_f1'],'seconds':record['seconds']},ensure_ascii=False),flush=True)
        done+=1
        if done>=count:break
    print('Completed trials',sum((RUN/'trials'/c['candidate_id']/'complete.json').exists() for c in protocol['configs']))

def finalize():
    protocol=check_frozen();train,dev=check_inputs();trials=[]
    for c in protocol['configs']:
        folder=RUN/'trials'/c['candidate_id'];complete=load(folder/'complete.json');assert sha(folder/'model.joblib')==complete['model_sha256']
        assert sha(folder/'metrics.json')==complete['metrics_sha256'];trials.append(load(folder/'metrics.json'))
    best=max(enumerate(trials),key=lambda p:(p[1]['dev']['macro_f1'],p[1]['dev']['f1'],p[1]['dev']['accuracy'],-p[0]))[1]
    cid=best['config']['candidate_id'];folder=RUN/'trials'/cid;target=RUN/'tfidf_lr'
    model=joblib.load(folder/'model.joblib');tr=predictions(model,train);dv=predictions(model,dev)
    assert [(r['sentence_id'],r['prediction']) for r in dv]==[(r['sentence_id'],r['prediction']) for r in read_csv(folder/'dev_predictions.csv')]
    saved_predictions(target/'dev_predictions.csv',dv);saved_predictions(target/'train_predictions.csv',tr);shutil.copy2(folder/'model.joblib',target/'model.joblib')
    vec=model['tfidf'];fresh=TfidfVectorizer(**vec.get_params()).fit([r['sentence_text'] for r in train])
    assert fresh.vocabulary_==vec.vocabulary_;np.testing.assert_allclose(fresh.idf_,vec.idf_,rtol=0,atol=0)
    analyze=vec.build_analyzer();train_tokens=set().union(*(set(analyze(r['sentence_text'])) for r in train));dev_tokens=set().union(*(set(analyze(r['sentence_text'])) for r in dev))
    assert not (dev_tokens-train_tokens)&set(vec.vocabulary_)
    names=vec.get_feature_names_out();weights=model['lr'].coef_[0];order=np.argsort(weights)
    write_csv(target/'top_coefficients.csv',['feature','coefficient','direction'],[{'feature':str(names[i]),'coefficient':float(weights[i]),'direction':direction} for direction,ids in [('negative',order[:40]),('positive',order[-40:][::-1])] for i in ids])
    result={'scope':'five-source-brand dev204 selected from12 fixed trials, not independent test','train':best['train'],'dev':best['dev'],'train_dev_f1_gap':best['train']['f1']-best['dev']['f1'],'by_source_brand':{b:score([r for r in dv if r['brand_primary']==b]) for b in sorted({r['brand_primary'] for r in dev})},'dev_actual_counts':dict(collections.Counter(r['has_need_gold'] for r in dev)),'dev_prediction_counts':dict(collections.Counter(r['prediction'] for r in dv)),'independent_test_used':False}
    dump(target/'metrics.json',result);dump(target/'selected_config.json',best['config']);cm_csv(target/'confusion_matrix.csv',best['dev'])
    dump(RUN/'search_results.json',trials)
    search=[{'candidate_id':r['config']['candidate_id'],'ngram_range':str(r['config']['ngram_range']),'alpha':r['config']['alpha'],'class_weight':str(r['config']['class_weight']),'train_f1':r['train']['f1'],'dev_f1':r['dev']['f1'],'dev_macro_f1':r['dev']['macro_f1'],'dev_accuracy':r['dev']['accuracy'],'seconds':r['seconds']} for r in trials]
    write_csv(RUN/'search_scores.csv',list(search[0]),search)
    rules=read_csv(RUN/'rules_v1/dev_predictions.csv')
    assert [(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in rules]==[(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in dv]
    comparison=[dict(model=name,**{k:m[k] for k in ['n','precision','recall','f1','macro_f1','accuracy']},**{k:m['confusion_matrix'][k] for k in ['TN','FP','FN','TP']}) for name,m in [('rules_v1',score(rules)),('tfidf_lr',best['dev'])]]
    write_csv(RUN/'two_methods_comparison.csv',list(comparison[0]),comparison)
    paired=[{'sentence_id':a['sentence_id'],'brand_primary':a['brand_primary'],'sentence_text':a['sentence_text'],'has_need_gold':a['has_need_gold'],'rules_prediction':a['prediction'],'tfidf_prediction':b['prediction'],'tfidf_probability':b['probability_need']} for a,b in zip(rules,dv)]
    write_csv(RUN/'paired_dev_predictions.csv',list(paired[0]),paired)
    for rel,h in load(RUN/'protected_before.json').items():assert sha(ROOT/rel)==h,rel
    freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True).stdout
    assert freeze==(RUN/'requirements.lock.txt').read_text(encoding='utf-8')
    dump(RUN/'verification.json',{'passed':True,'same204_ids_text_gold_order':True,'train_only_vocabulary_idf_verified':True,'dev_exclusive_features_in_vocabulary':0,'metrics_match_sklearn':True,'all12_models_converged':True,'environment_packages_unchanged':True,'prior_files_unchanged':len(load(RUN/'protected_before.json')),'independent_test_opened':False,'fresh_model_used_not_old_task_checkpoint':True})
    dump(RUN/'complete.json',{'completed':True,'completed_at':datetime.now().isoformat(),'trials':12,'selected':cid,'no_API_calls':True})
    dump(RUN/'artifact_sha256.json',{str(p.relative_to(RUN)):sha(p) for p in sorted(RUN.rglob('*')) if p.is_file() and '__pycache__' not in p.parts})
    print(json.dumps({'selected':best['config'],'comparison':comparison,'train_f1':best['train']['f1'],'train_dev_gap':result['train_dev_f1_gap']},ensure_ascii=False,indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['init','trial','finalize']);ap.add_argument('--count',type=int,default=3);args=ap.parse_args()
    {'init':init,'trial':lambda:trial(args.count),'finalize':finalize}[args.action]()
