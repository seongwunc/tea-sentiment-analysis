"""Reconstruct grouping evidence without changing any split/model/score."""
import sys,collections,json
from stage_common import *
sys.path.insert(0,str(ROOT/'modules/needs/experiments'))
from prepare_annotation import Groups,normalize,sentence_spans

def main():
 allrows=read(EXPERIMENT/'data/all1205_provenance.csv');typed=read(EXPERIMENT/'data/type_dataset.csv');near=read(EXPERIMENT/'data/near_duplicate_links.csv');big=collections.Counter(r['group'] for r in typed).most_common(1)[0][0];wanted={r['uid'] for r in typed if r['group']==big}
 def local(keep_original=True,keep_exact=True,keep_near=True):
  parent=list(range(len(allrows)));by={};edges=[]
  def find(i):
   while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
   return i
  def union(i,j,kind,value):
   a,b=find(i),find(j)
   if a!=b:
    parent[max(a,b)]=min(a,b);edges.append({'left':allrows[i]['uid'],'right':allrows[j]['uid'],'kind':kind,'key':value})
  for i,r in enumerate(allrows):
   keys=[('doc',r['doc_id']),('note',r['note_id']),('note',r['parent_note'])]
   if keep_original:keys.append(('inherited_group',r['original_group']))
   if keep_exact:keys.append(('normalized_exact',r['normalized']))
   for kind,value in keys:
    if not value:continue
    key=(kind,value)
    if key in by:union(i,by[key],kind,value)
    else:by[key]=i
  ids={r['uid']:i for i,r in enumerate(allrows)}
  if keep_near:
   for r in near:union(ids[r['left']],ids[r['right']],'near_duplicate',r['sequence_ratio'])
  groups={r['uid']:find(i) for i,r in enumerate(allrows)};sizes=collections.Counter(groups[r['uid']] for r in typed);targetroots={groups[u] for u in wanted}
  return groups,edges,{'largest_training_component':max(sizes.values()),'components_in_training':len(sizes),'327_members_split_into':len(targetroots),'327_largest_subcomponent':max(collections.Counter(groups[u] for u in wanted).values())}
 groups,edges,stat=local();assert all('G'+str(groups[r['uid']]).zfill(4)==r['group'] for r in allrows)
 root=groups[next(iter(wanted))];bigraw=[r for r in allrows if groups[r['uid']]==root];bedges=[e for e in edges if groups[e['left']]==root]
 write(STAGE/'audit/group327_members.csv',[{k:r[k] for k in ['uid','doc_id','note_id','parent_note','original_group','source','text','label','source_record_ids']} for r in typed if r['uid'] in wanted])
 write(STAGE/'audit/group327_successful_union_edges.csv',bedges)
 modes={'original_rules':stat}
 for name,args in [('without_inherited_group',(False,True,True)),('doc_and_note_only',(False,False,False)),('without_exact_and_near',(True,False,False))]:modes[name]=local(*args)[2]
 fold=read(EXPERIMENT/'data/type_outer_folds.csv');byfold={r['uid']:r['outer_fold'] for r in fold};assert len({byfold[u] for u in wanted})==1
 # Reconstruct ONLY the source graph on authoritative historical A data. No private250 labels/targets loaded.
 print('RECONSTRUCTING_A_SOURCE_GRAPH',flush=True)
 docs=read(ROOT/'dataset/processed/documents.csv');dm={d['doc_id']:d for d in docs};g=Groups();full={};sents={};links=[];occ=collections.defaultdict(set)
 def link(left,right,kind,shared):
  a=left['note_id'] or left['doc_id'];b=right['note_id'] or right['doc_id']
  if a!=b:occ[(kind,shared)].update([left['doc_id'],right['doc_id']])
  if g.find(a)!=g.find(b):links.append({'left_note':a,'right_note':b,'left_doc':left['doc_id'],'right_doc':right['doc_id'],'kind':kind,'shared_normalized':shared});g.union(a,b)
 for d in docs:
  key=d['note_id'] or d['doc_id'];g.find(key);t=normalize(d['text_clean'])
  if len(t)>=4:
   if t in full:link(d,full[t],'full_document_exact>=4',t)
   else:full[t]=d
  for _,_,text in sentence_spans(d['text_clean']):
   t=normalize(text)
   if len(t)>=12:
    if t in sents:link(d,sents[t],'sentence_exact>=12',t)
    else:sents[t]=d
 dg={d['doc_id']:g.find(d['note_id'] or d['doc_id']) for d in docs};corpuscounts=collections.Counter(dg.values());origroots=collections.Counter(r['original_group'] for r in bigraw);major=origroots.most_common(1)[0][0];reconstructedroot=g.find(major)
 # Label-free graph control; counts do not score or reassign any model split.
 eligiblebridges=[]
 for (kind,text),ids in occ.items():
  if dg[next(iter(ids))]!=reconstructedroot:continue
  notes={dm[i]['note_id'] or i for i in ids};brands={dm[i]['brand_primary'] for i in ids}
  eligiblebridges.append({'kind':kind,'shared_normalized':text,'doc_count':len(ids),'note_count':len(notes),'brands':'|'.join(sorted(brands)),'example_doc_ids':'|'.join(sorted(ids)[:4])})
 eligiblebridges.sort(key=lambda r:(-r['note_count'],-r['doc_count']))
 write(STAGE/'audit/source_graph_top_shared_bridges.csv',eligiblebridges[:60])
 # A sparse tree supplies literal source doc IDs/text for the original inherited joins.
 treelinks=[r for r in links if g.find(r['left_note'])==reconstructedroot]
 write(STAGE/'audit/source_graph_successful_union_tree.csv',treelinks)
 reconstructedmatch=sum(dg.get(r['doc_id'])==g.find(r['original_group']) for r in bigraw)
 summary={'giant_group':big,'training_members':len(wanted),'raw_provenance_members':len(bigraw),'training_docs':len({r['doc_id'] for r in typed if r['uid'] in wanted}),'training_notes':len({r['note_id'] or r['parent_note'] or r['doc_id'] for r in typed if r['uid'] in wanted}),'training_type_counts':dict(collections.Counter(r['label'] for r in typed if r['uid'] in wanted)),'raw_sources':dict(collections.Counter(r['source'] for r in bigraw)),'raw_original_groups':dict(origroots),'successful_union_edge_kinds':dict(collections.Counter(e['kind'] for e in bedges)),'sensitivity_diagnostics_only':modes,'all327_in_outer_fold':next(iter({byfold[u] for u in wanted})),'old_cv_modified':False,'full_source_graph':{'source_docs':len(docs),'connected_components':len(corpuscounts),'largest_group':corpuscounts.most_common(1)[0],'inherited_major_group':major,'reconstructed_major_group':reconstructedroot,'major_group_source_docs':corpuscounts[reconstructedroot],'bigraw_source_members_consistent':reconstructedmatch,'bigraw_members_checked':len(bigraw),'successful_union_edges_in_major_tree':len(treelinks),'top_bridges':eligiblebridges[:8]},'interpretation':'The inherited conservative exact-text graph is reproducible. Same graph component is not semantic equivalence or same actual discussion. Full doc>=4 and any shared sentence>=12 bridge unrelated discussions via generic lines/boilerplate and transitive closure. No changed grouping or rescoring.','leakage_boundary':'No group/doc/norm overlap under declared grouping; absence of all semantic leakage is not proved. Grouping uses label-free all-source graph and is conservative. No private250 files opened.'}
 dump(STAGE/'audit/group327_audit.json',summary);print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
