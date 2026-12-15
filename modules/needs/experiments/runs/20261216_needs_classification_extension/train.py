"""Grouped nested CV of fixed type candidates and honest held-group topic retrieval."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',TOKENIZERS_PARALLELISM='false')
import json,collections,time,pathlib,sys,joblib,numpy as np
from common import *
from sklearn.model_selection import StratifiedGroupKFold,GroupKFold
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.metrics import classification_report,confusion_matrix,f1_score,accuracy_score
CANDIDATES=['tfidf_lr','tfidf_svm','embedding_lr']
def splits(y,g,k):
 for seed in range(42,242):
  out=list(StratifiedGroupKFold(n_splits=k,shuffle=True,random_state=seed).split(np.zeros(len(y)),y,g))
  if all(len(set(y[t]))==4 and len(set(y[v]))==4 for t,v in out):return out,seed
 raise ValueError(f'No valid {k}-fold partition with all4labels on both sides; no metric-driven split search')
def make(name):
 if name=='tfidf_svm':clf=LinearSVC(C=1.,class_weight='balanced',random_state=42,max_iter=10000)
 else:clf=LogisticRegression(alpha=1.,l1_ratio=0.,class_weight='balanced',solver='lbfgs',max_iter=2000,random_state=42)
 return clf if name=='embedding_lr' else Pipeline([('tfidf',TfidfVectorizer(analyzer='char',ngram_range=(1,3),sublinear_tf=True)),('classifier',clf)])
def feature(name,ids,texts,emb):return emb[ids] if name=='embedding_lr' else texts[ids].tolist()
def metrics(y,p,labels):return {'n':len(y),'accuracy':accuracy_score(y,p),'macro_f1':f1_score(y,p,labels=labels,average='macro',zero_division=0),'weighted_f1':f1_score(y,p,labels=labels,average='weighted',zero_division=0),'per_class':classification_report(y,p,labels=labels,output_dict=True,zero_division=0),'confusion_matrix':confusion_matrix(y,p,labels=labels).tolist(),'label_order':labels}
def graphic(m,path,title):
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 plt.rcParams['font.sans-serif']=['Microsoft YaHei','SimHei','DejaVu Sans'];plt.rcParams['axes.unicode_minus']=False
 fig,ax=plt.subplots(figsize=(7,6));im=ax.imshow(m['confusion_matrix'],cmap='Greens');ax.set_xticks(range(len(m['label_order'])),m['label_order'],rotation=30);ax.set_yticks(range(len(m['label_order'])),m['label_order']);ax.set_xlabel('预测');ax.set_ylabel('原标签');ax.set_title(title)
 for i,row in enumerate(m['confusion_matrix']):
  for j,v in enumerate(row):ax.text(j,i,str(v),ha='center',va='center',color='white' if v>np.max(m['confusion_matrix'])/2 else 'black')
 fig.colorbar(im,ax=ax);fig.tight_layout();path.parent.mkdir(parents=True,exist_ok=True);fig.savefig(path,dpi=180);plt.close(fig)
def cv_scores(rows,texts,emb,folds):
 y=np.array([r['label'] for r in rows]);allres={}
 for name in CANDIDATES:
  pred=np.empty(len(y),dtype=object)
  for tr,va in folds:
   model=make(name);model.fit(feature(name,tr,texts,emb),y[tr]);pred[va]=model.predict(feature(name,va,texts,emb))
  allres[name]={'macro_f1':float(f1_score(y,pred,labels=LABELS,average='macro',zero_division=0))}
 return allres

def main():
 assert not (RUN/'training_complete.json').exists()
 audit=json.loads((RUN/'audit.json').read_text(encoding='utf-8'));rows=read(RUN/'data/type_dataset.csv');topics=read(RUN/'data/topic_dataset.csv');y=np.array([r['label'] for r in rows]);g=np.array([r['group'] for r in rows]);texts=np.array([r['text'] for r in rows])
 assert all(v['n']>=5 and v['groups']>=3 for v in audit['merged_type_counts'].values()),'Insufficient even for grouped exploratory lightweight CV'
 outer,seed=splits(y,g,3);inner=[]
 for tr,va in outer:
  f,s=splits(y[tr],g[tr],2);inner.append((f,s))
 protocol={'frozen_before_metrics':True,'seed':42,'task':'positive-only4type, not binary and not5class','labels':LABELS,'type_n':len(rows),'candidates':CANDIDATES,'fixed_hyperparameters':{'tfidf':'char1-3, sublinear_tf, train fold only','lr':'alpha1 (C1), balanced, l2, max_iter2000','svm':'LinearSVC C1 balanced max_iter10000'},'evaluation':'3outer x2inner grouped nestedCV; inner selects method by macroF1; outer compares fixed candidates descriptively and evaluates selected pipeline. Final method chosen via full-data3groupCV, then refit on all derived data. No untouched final gold test; no frozen250 access. Method comparison on same CV is exploratory.','split_seed':seed,'inner_split_seeds':[s for _,s in inner],'split_search':'first seed42..241 meeting label presence only; no scores consulted','groups':'doc/note/previous conservative components/exact/near','type_review':'all predictions provisional; LR threshold maxprob>=.60 and margin>=.15, SVM margin>=.50; fixed uncalibrated policy, no claim of calibrated confidence','bert_gate':{'min_per_class':20,'min_independent_groups_per_class':5,'status':'SKIPPED_DATA_INSUFFICIENT','reason':'建议10条仅3独立组；强行微调和模型选择不具备稳定评测条件。GPU RTX4050 6GB available, not resource blocker. Gate is conservative experiment eligibility, not a universal minimum.'},'topic_methods':['tfidf nearest confirmed example','frozen multilingual MiniLM cosine nearest example'],'topic_rejection':{'tfidf_min':.35,'semantic_min':.50,'top2_margin_min':.05,'review_always':True,'calibrated':False},'topic_eval':'3fold held-group retrieval; all26 and absent-label cases included; no self-match. Small classes cannot support26way supervised model.','label_quality':'Single-human / AI-assisted labels; no independent double-human gold. Two sources merged only with provenance, same-label dedup and conflicts excluded; no adjudication.'}
 dump(RUN/'protocol.json',protocol)
 splitrows=[]
 for fold,(tr,va) in enumerate(outer):
  assert not set(g[tr])&set(g[va]);assert not {rows[i]['normalized'] for i in tr}&{rows[i]['normalized'] for i in va}
  for i in va:splitrows.append(dict(uid=rows[i]['uid'],group=rows[i]['group'],label=rows[i]['label'],outer_fold=fold))
 write(RUN/'data/type_outer_folds.csv',splitrows)
 print('PROTOCOL_FROZEN; encoding fixed pretrained vectors',flush=True)
 embeddings=embed(texts.tolist());np.save(RUN/'data/type_embeddings.npy',embeddings)
 pred={n:np.empty(len(rows),dtype=object) for n in CANDIDATES};nested=np.empty(len(rows),dtype=object);foldlog=[]
 for fold,(tr,va) in enumerate(outer):
  subrows=[rows[i] for i in tr];sf,_=inner[fold];inner_scores=cv_scores(subrows,texts[tr],embeddings[tr],sf);chosen=max(CANDIDATES,key=lambda n:inner_scores[n]['macro_f1']);print('OUTER',fold,'train',len(tr),'val',len(va),'selected_on_inner',chosen,flush=True)
  for name in CANDIDATES:
   model=make(name);model.fit(feature(name,tr,texts,embeddings),y[tr]);p=model.predict(feature(name,va,texts,embeddings));pred[name][va]=p
   if name==chosen:nested[va]=p
  foldlog.append({'fold':fold,'train_n':len(tr),'test_n':len(va),'train_counts':dict(collections.Counter(y[tr])),'test_counts':dict(collections.Counter(y[va])),'inner_scores':inner_scores,'chosen':chosen,'group_overlap':0})
 reports={n:metrics(y,p,LABELS) for n,p in pred.items()};reports['nested_selected_pipeline']=metrics(y,nested,LABELS)
 for name,m in reports.items():
  dump(RUN/f'metrics/type_{name}.json',m);graphic(m,RUN/f'figures/type_{name}_confusion.png',name+' · 分组交叉验证')
  write(RUN/f'metrics/type_{name}_errors.csv',[dict(uid=r['uid'],doc_id=r['doc_id'],group=r['group'],text=r['text'],gold=r['label'],prediction=p,source_record_ids=r['source_record_ids']) for r,p in zip(rows,nested if name=='nested_selected_pipeline' else pred[name]) if p!=r['label']])
 dump(RUN/'metrics/type_fold_details.json',foldlog)
 scores=cv_scores(rows,texts,embeddings,outer);winner=max(CANDIDATES,key=lambda n:scores[n]['macro_f1'])
 for name in CANDIDATES:
  model=make(name);model.fit(feature(name,np.arange(len(rows)),texts,embeddings),y);(RUN/'models').mkdir(exist_ok=True);joblib.dump(model,RUN/f'models/type_{name}.joblib')
 dump(RUN/'models/type_selection.json',{'best_experimental_method':winner,'selection':'full-data grouped3CV macroF1, fixed configs; no final holdout','full_group_cv_scores':scores,'nested_pipeline_estimate':reports['nested_selected_pipeline'],'type_label_mapping':{i:l for i,l in enumerate(joblib.load(RUN/f'models/type_{winner}.joblib').classes_.tolist())},'evaluation_label_order':LABELS,'score_column_label_order_by_model':{n:joblib.load(RUN/f'models/type_{n}.joblib').classes_.tolist() for n in CANDIDATES},'not_production_validated':True})
 print('TYPE_DONE',winner,flush=True)
 # All26 legal names retained; nearest-example retrieval is not supervised26class training.
 refs=topics;tt=[r['text'] for r in refs];ty=[r['label'] for r in refs];tg=[r['group'] for r in refs];te=embed(tt);np.save(RUN/'models/topic_reference_embeddings.npy',te);write(RUN/'models/topic_references.csv',refs)
 tax=read(OLD/'20261213_topics_v3/data/manual26_snapshot.csv');legal=[r['topic_label'] for r in tax];dump(RUN/'models/formal26_labels.json',legal)
 vector=TfidfVectorizer(analyzer='char',ngram_range=(1,3),sublinear_tf=True);tx=vector.fit_transform(tt);joblib.dump({'vectorizer':vector,'matrix':tx},RUN/'models/topic_tfidf_index.joblib')
 topicpred={n:[] for n in ['tfidf','semantic']};topicfolds=list(GroupKFold(n_splits=3).split(tt,ty,tg));pd=[]
 for fold,(tr,va) in enumerate(topicfolds):
  assert not set(np.array(tg)[tr])&set(np.array(tg)[va]);assert not {refs[i]['normalized'] for i in tr}&{refs[i]['normalized'] for i in va}
  v=TfidfVectorizer(analyzer='char',ngram_range=(1,3),sublinear_tf=True);xx=v.fit_transform([tt[i] for i in tr]);cs=(v.transform([tt[i] for i in va])@xx.T).toarray();ss=te[va]@te[tr].T;trainrefs=[refs[i] for i in tr];available=set(ty[i] for i in tr)
  for pos,i in enumerate(va):
   pd.append(dict(uid=refs[i]['uid'],group=tg[i],fold=fold,gold=ty[i],gold_available_in_reference=ty[i] in available))
   for method,sim,minscore in [('tfidf',cs[pos],.35),('semantic',ss[pos],.50)]:
    c=topic_candidates(sim,trainrefs);margin=c[0]['score']-(c[1]['score'] if len(c)>1 else 0);accepted=c[0]['score']>=minscore and margin>=.05
    topicpred[method].append(dict(uid=refs[i]['uid'],doc_id=refs[i]['doc_id'],group=tg[i],text=tt[i],fold=fold,gold=ty[i],top1=c[0]['label'],prediction=c[0]['label'] if accepted else '__unknown__',score=c[0]['score'],margin=margin,reference_id=c[0]['reference_id'],reference_doc=c[0]['doc_id'],gold_available=ty[i] in available,top3_hit=ty[i] in [q['label'] for q in c]))
 topicmetrics={}
 for method,ps in topicpred.items():
  yy=[p['gold'] for p in ps];pp=[p['prediction'] for p in ps];accepted=[p for p in ps if p['prediction']!='__unknown__'];m=metrics(yy,pp,legal);m.update(scope='held-group CV retrieval, not independent-test26class accuracy',coverage=len(accepted)/len(ps),accepted_n=len(accepted),accepted_accuracy=sum(p['prediction']==p['gold'] for p in accepted)/len(accepted) if accepted else None,top1_before_rejection=sum(p['top1']==p['gold'] for p in ps)/len(ps),top3_recall=sum(p['top3_hit'] for p in ps)/len(ps),gold_not_in_reference=sum(not p['gold_available'] for p in ps),unknown_n=len(ps)-len(accepted));m['label_order']=legal+['__unknown__'];m['confusion_matrix']=confusion_matrix(yy,pp,labels=m['label_order']).tolist();m['confusion_note']='Includes unknown rejection column; no unknown-labelled gold for novelty accuracy';topicmetrics[method]=m;dump(RUN/f'metrics/topic_{method}.json',m);write(RUN/f'metrics/topic_{method}_oof.csv',ps)
 write(RUN/'data/topic_outer_folds.csv',pd)
 dump(RUN/'models/topic_selection.json',{'method':'semantic','reason':'predeclared semantic retrieval for review; tfidf comparator retained; no threshold selection from CV','all_predictions_require_review':True,'legal_labels':legal})
 dump(RUN/'training_complete.json',{'type_models':CANDIDATES,'type_n':len(rows),'type_counts':dict(collections.Counter(y)),'topic_reference_n':len(refs),'bert_trained':False,'bert_skip_reason':protocol['bert_gate'],'best_type':winner,'type_metrics_summary':{n:{k:m[k] for k in ['accuracy','macro_f1','weighted_f1']} for n,m in reports.items()},'topic_summary':{n:{k:m[k] for k in ['coverage','accepted_accuracy','top1_before_rejection','top3_recall','gold_not_in_reference','macro_f1']} for n,m in topicmetrics.items()}})
 print('TRAINING_COMPLETE',flush=True)
if __name__=='__main__':main()
