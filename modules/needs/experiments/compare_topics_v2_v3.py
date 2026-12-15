"""Pair v2/v3 on common IDs; topic IDs never treated as semantic labels."""
import json,collections,itertools,ast,shutil
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from prepare_annotation import ROOT,read_csv,write_csv,sha
from run_topics_v3 import RUN,intrinsic,reference_windows,load,dump
OLD=RUN.parent/'20261213_topics_v2'
def main():
 assert not (RUN/'comparison/version_comparison.json').exists()
 oldrows=read_csv(OLD/'data/corpus.csv');newrows=read_csv(RUN/'data/corpus.csv');oldby={r['sentence_id']:r for r in oldrows};newby={r['sentence_id']:r for r in newrows};ids=[r['sentence_id'] for r in newrows];assert set(oldby)-set(ids)=={'D0216-01'}
 parentp=load(OLD/'protocol.json');p=load(RUN/'protocol.json');assert p['configs']==parentp['configs'] and p['seeds']==parentp['seeds'] and p['selection']==parentp['selection']
 # Unchanged actual fitting/evaluation functions, not just configuration claims.
 a=ast.parse((OLD/'code/run_topic_experiments_zh.py').read_text(encoding='utf-8-sig'));b=ast.parse((RUN/'code/run_topics_v3.py').read_text(encoding='utf-8-sig'));function_checks={}
 for name in ['clean','norm','embed','reference_windows','intrinsic','trial']:
  fn=lambda tree:ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
  assert fn(a)==fn(b),name;function_checks[name]='AST_identical'
 for sid in ids:
  assert oldby[sid]['token_text']==newby[sid]['token_text']
  if sid!='N0091':assert oldby[sid]['model_text']==newby[sid]['model_text'] and oldby[sid]['raw_excerpt']==newby[sid]['raw_excerpt']
 oldemb=np.load(OLD/'embeddings.npy');newemb=np.load(RUN/'embeddings.npy');oldindex={r['sentence_id']:i for i,r in enumerate(oldrows)};diff=[]
 for i,sid in enumerate(ids):
  a=oldemb[oldindex[sid]];b=newemb[i];diff.append({'sentence_id':sid,'raw_input_changed':sid=='N0091','cosine':float(np.clip(np.dot(a.astype(float),b.astype(float)),-1,1)),'max_abs_component_difference':float(np.max(np.abs(a-b)))})
 write_csv(RUN/'comparison/embedding_old_new_common_ids.csv',list(diff[0]),diff)
 ref=reference_windows(newrows);assert len(ref)==323
 metrics=[];alignments=[];overlaps=[];paired=[];nrecords=[];versions=[]
 def align(oldid,newid,role='same_configuration'):
  oldfolder=OLD/'trials'/oldid;newfolder=RUN/'trials'/newid;oa={r['sentence_id']:r for r in read_csv(oldfolder/'assignments.csv')};na={r['sentence_id']:r for r in read_csv(newfolder/'assignments.csv')};assert set(na)==set(ids)
  owords=load(oldfolder/'keyword_weights.json');nwords=load(newfolder/'keyword_weights.json');ot=sorted(int(k) for k in owords);nt=sorted(int(k) for k in nwords)
  os={t:{sid for sid in ids if int(oa[sid]['topic_id'])==t} for t in ot};ns={t:{sid for sid in ids if int(na[sid]['topic_id'])==t} for t in nt}
  mat=np.array([[len(os[x]&ns[y])/len(os[x]|ns[y]) if os[x]|ns[y] else 0 for y in nt] for x in ot]);ii,jj=linear_sum_assignment(-mat);mapping={ot[i]:nt[j] for i,j in zip(ii,jj)}
  out=[]
  for i,j in zip(ii,jj):
   x,y=ot[i],nt[j];wa={w for w,_ in owords[str(x)]};wb={w for w,_ in nwords[str(y)]};out.append({'role':role,'v2_trial':oldid,'v3_trial':newid,'v2_topic':x,'v3_topic':y,'intersection_common_texts':len(os[x]&ns[y]),'v2_common_member_n':len(os[x]),'v3_member_n':len(ns[y]),'membership_jaccard':float(mat[i,j]),'keyword_jaccard':len(wa&wb)/len(wa|wb),'v2_keywords':' | '.join(w for w,_ in owords[str(x)]),'v3_keywords':' | '.join(w for w,_ in nwords[str(y)]),'mapping_status':'algorithmic_overlap_only_not_human_signoff'})
  for x in set(ot)-set(mapping):out.append({'role':role,'v2_trial':oldid,'v3_trial':newid,'v2_topic':x,'v3_topic':'unmatched','intersection_common_texts':0,'v2_common_member_n':len(os[x]),'v3_member_n':0,'membership_jaccard':0,'keyword_jaccard':0,'v2_keywords':' | '.join(w for w,_ in owords[str(x)]),'v3_keywords':'','mapping_status':'unmatched_old_topic'})
  for y in set(nt)-set(mapping.values()):out.append({'role':role,'v2_trial':oldid,'v3_trial':newid,'v2_topic':'unmatched','v3_topic':y,'intersection_common_texts':0,'v2_common_member_n':0,'v3_member_n':len(ns[y]),'membership_jaccard':0,'keyword_jaccard':0,'v2_keywords':'','v3_keywords':' | '.join(w for w,_ in nwords[str(y)]),'mapping_status':'unmatched_new_topic'})
  return out,oa,na,mapping,owords,nwords
 for cfg in p['configs']:
  name=cfg['id'];oldm=load(OLD/'trials'/name/'metrics.json');newm=load(RUN/'trials'/name/'metrics.json');alignment,oa,na,mapping,owords,nwords=align(name,name);alignments+=alignment
  counts=collections.Counter((oa[sid]['topic_id'],na[sid]['topic_id']) for sid in ids)
  overlaps += [{'trial':name,'v2_topic':a,'v3_topic':b,'common_sample_count':n,'includes_outlier':a=='-1' or b=='-1'} for (a,b),n in counts.items()]
  la=np.array([int(oa[sid]['topic_id']) for sid in ids]);lb=np.array([int(na[sid]['topic_id']) for sid in ids]);mask=(la!=-1)&(lb!=-1)
  matched=sum(mapping.get(int(oa[sid]['topic_id']))==int(na[sid]['topic_id']) for sid in ids if int(oa[sid]['topic_id'])!=-1 and int(na[sid]['topic_id'])!=-1)
  commonold=intrinsic([[w for w,_ in ws] for ws in owords.values()],ref)['coherence_c_npmi'];commonnew=intrinsic([[w for w,_ in ws] for ws in nwords.values()],ref)['coherence_c_npmi'];assert abs(commonnew-newm['coherence_c_npmi'])<1e-12
  metrics.append({'trial':name,'method':cfg['method'],'seed':cfg['seed'],'v2_n':311,'v3_n':310,'v2_topics':oldm['topic_count'],'v3_topics':newm['topic_count'],'v2_outliers':oldm['outlier_count'],'v3_outliers':newm['outlier_count'],'v2_outlier_ratio':oldm['outlier_ratio'],'v3_outlier_ratio':newm['outlier_ratio'],'v2_c_npmi_own_reference':oldm['coherence_c_npmi'],'v3_c_npmi_own_reference':newm['coherence_c_npmi'],'delta_c_npmi_own_reference':newm['coherence_c_npmi']-oldm['coherence_c_npmi'],'v2_diversity':oldm['topic_diversity'],'v3_diversity':newm['topic_diversity'],'v2_fit_save_seconds':oldm['seconds_fit_save_excludes_import_and_evaluation'],'v3_fit_save_seconds':newm['seconds_fit_save_excludes_import_and_evaluation'],'common310_ARI_including_outliers':adjusted_rand_score(la,lb),'common_both_inlier_n':int(mask.sum()),'common_both_inlier_ARI':adjusted_rand_score(la[mask],lb[mask]),'hungarian_matched_members_in_common310':matched,'aux_v2_keywords_NPMI_on_fixed_v3_reference':commonold,'aux_v3_keywords_NPMI_on_fixed_v3_reference':commonnew,'aux_reference_windows':323})
  for sid in ids:paired.append({'trial':name,'sentence_id':sid,'doc_id':na[sid]['doc_id'],'v2_topic':oa[sid]['topic_id'],'v3_topic':na[sid]['topic_id'],'v2_topic_corresponding_v3_by_overlap':mapping.get(int(oa[sid]['topic_id']),'outlier_or_unmatched'),'topic_id_equality_is_not_semantic_equality':True})
  o=oa['N0091'];n=na['N0091'];oldtopic=int(o['topic_id']);newtopic=int(n['topic_id']);expect=mapping.get(oldtopic)
  nrecords.append({'trial':name,'v2_topic':oldtopic,'v3_topic':newtopic,'overlap_mapped_v2_topic_in_v3':expect if expect is not None else 'outlier_or_unmatched','remains_in_corresponding_cluster':expect==newtopic if expect is not None else False,'v2_keywords':' | '.join(w for w,_ in owords.get(str(oldtopic),[])),'v3_keywords':' | '.join(w for w,_ in nwords.get(str(newtopic),[])),'v2_confidence':o['confidence'],'v3_confidence':n['confidence'],'causal_note':'Both approved edits applied together; different clustering/word vocabulary/retraining. Do not attribute single-row reassignment solely to emoji repair.'})
 write_csv(RUN/'comparison/all18_configuration_metric_deltas.csv',list(metrics[0]),metrics);write_csv(RUN/'comparison/topic_correspondence_all18.csv',list(alignments[0]),alignments);write_csv(RUN/'comparison/all_nonzero_topic_overlaps.csv',list(overlaps[0]),overlaps);write_csv(RUN/'comparison/paired_assignments_common310_all18.csv',list(paired[0]),paired);write_csv(RUN/'comparison/N0091_topic_assignments_all18.csv',list(nrecords[0]),nrecords)
 oldsel=load(OLD/'selection.json');newsel=load(RUN/'selection.json');selectedalign=[]
 for method in ['lda','bertopic']:selectedalign+=align(oldsel['selected'][method],newsel['selected'][method],role='selected_models_cross_version')[0]
 write_csv(RUN/'comparison/selected_models_topic_alignment.csv',list(selectedalign[0]),selectedalign)
 oldreview=read_csv(OLD/'review/topic_semantic_review.csv');assert len(oldreview)==33
 versioned=[{**r,'review_applies_to_corpus_version':'topics_v2','review_applies_to_run':'20261213_topics_v2','transfer_to_v3':'NO; requires new review'} for r in oldreview];write_csv(RUN/'review/prior33_reviews_topics_v2_only.csv',list(versioned[0]),versioned)
 # Preserve returned pre-review separately and explicitly bind to v2; no final human signoff inferred.
 imported=read_csv(RUN.parent/'20261213_topics_review_v1/topic_pre_review_import.csv');write_csv(RUN/'review/returned_pre_review_topics_v2_only.csv',list(imported[0])+['applies_to_version'],[{**r,'applies_to_version':'topics_v2'} for r in imported])
 evidence=read_csv(OLD/'review/need_evidence_candidates.csv');erows=[];fine='bertopic_m8_s42_zh';oa={r['sentence_id']:r for r in read_csv(OLD/'trials'/fine/'assignments.csv')};na={r['sentence_id']:r for r in read_csv(RUN/'trials'/fine/'assignments.csv')};nw=load(RUN/'trials'/fine/'keyword_weights.json')
 for e in evidence:
  sid=e['sentence_id'];assert sid in newby and e['raw_excerpt']==newby[sid]['raw_excerpt']
  erows.append({**e,'comparison_trial':fine,'v2_topic':oa[sid]['topic_id'],'v3_topic':na[sid]['topic_id'],'v3_topic_keywords':' | '.join(w for w,_ in nw.get(na[sid]['topic_id'],[])),'evidence_retained':True,'v3_human_signoff':'pending','evidence_transfer_scope':'original quote retained, not confirmation of entire new cluster'})
 write_csv(RUN/'comparison/prior18_evidence_v3_locations.csv',list(erows[0]),erows)
 dump(RUN/'comparison/version_comparison.json',{'status':'COMPARISON_COMPLETE','same18configs':True,'actual_fit_evaluation_function_checks':function_checks,'common_sample_count':310,'removed_sample_ids':['D0216-01'],'only_changed_remaining_raw_and_encoder_text_id':'N0091','all_remaining_bag_of_words_texts_unchanged':True,'vocabulary_removed':sorted(set(load(OLD/'data/vocabulary.json'))-set(load(RUN/'data/vocabulary.json'))),'v2_selected':oldsel['selected'],'v3_selected':newsel['selected'],'N0091_details':nrecords,'prior_evidence_quotes_retained':18,'human_signoff_transferred':False,'original33review_version':'topics_v2','causal_limit':'No exclusion-only vs repair-only trained ablation; BERTopic joint changes cannot be causally decomposed. LDA token inputs differ only via removed D0216 and vocabulary reindex; N0091 word tokens unchanged.','embedding_N0091':next(r for r in diff if r['sentence_id']=='N0091'),'embedding_unmodified_inputs_max_abs_difference':max(r['max_abs_component_difference'] for r in diff if r['sentence_id']!='N0091'),'reference_scope_note':'primary metrics each on own corpus; supplementary common-reference NPMI uses exactly v3 310 excerpts and323 windows for both sets of topic words, does not replace primary or imply independent evaluation'})
 print(json.dumps({'selected':newsel['selected'],'N0091':[(r['trial'],r['v2_topic'],r['v3_topic'],r['remains_in_corresponding_cluster']) for r in nrecords],'prior18_evidence':[(r['candidate'],r['sentence_id'],r['v2_topic'],r['v3_topic']) for r in erows]},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
