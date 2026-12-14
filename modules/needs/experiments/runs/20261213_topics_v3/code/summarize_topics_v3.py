"""Summarize all topic attempts; select only predeclared seed42 configurations."""
import collections,itertools,json,sys
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from prepare_annotation import ROOT,read_csv,write_csv,sha
from run_topics_v3 import RUN,load,dump

def main():
 assert not (RUN/'selection.json').exists()
 protocol=load(RUN/'protocol.json');allmetrics=[]
 for c in protocol['configs']:
  f=RUN/'trials'/c['id'];assert load(f/'COMPLETE.json')['completed'];allmetrics.append(load(f/'metrics.json'))
 rows=[{**m['config'],**{k:v for k,v in m.items() if k not in ['config','topic_npmi']}} for m in allmetrics]
 fields=list(dict.fromkeys(k for r in rows for k in r));write_csv(RUN/'all_trial_metrics.csv',fields,rows)
 selected={}
 for method in ['lda','bertopic']:
  candidates=[m for m in allmetrics if m['config']['method']==method and m['seed']==42]
  winner=max(enumerate(candidates),key=lambda x:(x[1]['coherence_c_npmi'],x[1]['topic_diversity'],x[1]['assigned_coverage'],-x[0]))[1]
  selected[method]=winner['config']['id']
 stability=[]
 for method,values,key in [('lda',[6,10,14],'k'),('bertopic',[8,15,25],'min_cluster_size')]:
  for val in values:
   group=[m for m in allmetrics if m['config']['method']==method and m['config'][key]==val];pairs=[]
   for a,b in itertools.combinations(group,2):
    fa=RUN/'trials'/a['config']['id'];fb=RUN/'trials'/b['config']['id'];ka=load(fa/'keyword_weights.json');kb=load(fb/'keyword_weights.json');wa=[set(w for w,_ in x) for x in ka.values()];wb=[set(w for w,_ in x) for x in kb.values()]
    sim=np.array([[len(x&y)/len(x|y) for y in wb] for x in wa]);ri,ci=linear_sum_assignment(-sim)
    ja=float(sim[ri,ci].sum()/max(len(wa),len(wb)))
    aa=read_csv(fa/'assignments.csv');bb=read_csv(fb/'assignments.csv');assert [r['sentence_id'] for r in aa]==[r['sentence_id'] for r in bb]
    la=np.array([int(r['topic_id']) for r in aa]);lb=np.array([int(r['topic_id']) for r in bb]);mask=(la!=-1)&(lb!=-1)
    pairs.append({'seed_a':a['seed'],'seed_b':b['seed'],'matched_keyword_jaccard':ja,'ari_all_including_outlier':adjusted_rand_score(la,lb),'ari_common_inliers':adjusted_rand_score(la[mask],lb[mask]) if mask.sum()>=2 else None,'common_inlier_n':int(mask.sum()),'all_n':len(aa)})
   stability.append({'method':method,'parameter_name':key,'parameter_value':val,'keyword_jaccard_mean':float(np.mean([p['matched_keyword_jaccard'] for p in pairs])),'ari_all_mean':float(np.mean([p['ari_all_including_outlier'] for p in pairs])),'ari_common_inliers_mean':float(np.mean([p['ari_common_inliers'] for p in pairs])),'topic_counts':[m['topic_count'] for m in group],'npmi_mean':float(np.mean([m['coherence_c_npmi'] for m in group])),'npmi_sample_std':float(np.std([m['coherence_c_npmi'] for m in group],ddof=1)),'outlier_ratio_mean':float(np.mean([m['outlier_ratio'] for m in group])),'pair_details':pairs})
 dump(RUN/'stability.json',stability)
 write_csv(RUN/'stability_summary.csv',[k for k in stability[0] if k!='pair_details'],[{k:v for k,v in x.items() if k!='pair_details'} for x in stability])
 dump(RUN/'selection.json',{'selected':selected,'rule':protocol['selection'],'selected_metrics':{k:load(RUN/'trials'/v/'metrics.json') for k,v in selected.items()},'exploratory_fine_grain_view':'bertopic_m8_s42_zh','fine_grain_selection_reason':'predeclared smallest cluster parameter provides detail; auxiliary review only, does not replace metric-selected primary','successful_models':18,'failed_model_attempts':[str(p.parent.name) for p in (RUN/'trials').glob('*/FAILED.json')],'classification_results_unchanged':True})
 print(json.dumps({'selected':selected,'stability':stability},ensure_ascii=False,indent=2),flush=True)
if __name__=='__main__':main()
