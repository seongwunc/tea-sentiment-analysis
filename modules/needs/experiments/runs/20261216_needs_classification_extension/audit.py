"""Read-only audit of frozen sources; writes exclusively inside this new run."""
import os
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTHONDONTWRITEBYTECODE='1', TOKENIZERS_PARALLELISM='false')
import csv,json,pathlib,hashlib,re,unicodedata,collections,difflib,datetime,sys,platform
RUN=pathlib.Path(__file__).resolve().parent
ROOT=RUN.parents[4]
LABELS=['痛点','期望','建议','未满足']
def dump(p,o):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf-8')
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(p,rs):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]) if rs else ['empty']);w.writeheader();w.writerows(rs)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def norm(t):
 t=unicodedata.normalize('NFKC',t).lower();t=re.sub(r'\[[^\[\]\n]{1,35}R\]',' ',t)
 return re.sub(r'[^\u4e00-\u9fffa-z0-9]','',t)
def main():
 assert not (RUN/'audit.json').exists(),'Audit immutable; choose another run'
 protected=[]
 roots=['annotation','modules/needs/output','modules/needs/experiments/pretrained','modules/needs/integration','server','src','docs/d_final_single_20261215_v2']
 for name in roots:protected.extend(p for p in (ROOT/name).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
 for p in (ROOT/'modules/needs/experiments/runs').iterdir():
  if p.is_dir() and p!=RUN:protected.extend(x for x in p.rglob('*') if x.is_file() and '__pycache__' not in x.parts)
 protected.extend((ROOT/'modules/needs/experiments').glob('*.py'))
 protected.extend([ROOT/'dataset/processed/documents.csv',ROOT/'server.ts',ROOT/'src/App.tsx'])
 dump(RUN/'protection_before.json',{str(p.relative_to(ROOT)):sha(p) for p in sorted(set(protected))})
 docs={r['doc_id']:r for r in read(ROOT/'dataset/processed/documents.csv')}
 base=ROOT/'modules/needs/experiments/runs';a=[]
 for split in ['train','dev']:
  for r in read(base/'20261212_five_brand_data_v2/data'/f'{split}.csv'):
   a.append(dict(uid='805:'+r['sentence_id'],sentence_id=r['sentence_id'],source='805_'+split,text=r['sentence_text'],doc_id=r['doc_id'],note_id=r['note_id'],original_group=r['experiment_group_id'],has_need=r['has_need_gold'],type=r['need_type_gold'],topic='',provenance=r['label_provenance']))
 b=read(ROOT/'annotation/need_sentences_400_confirmed.csv');old={r['sentence_id']:r for r in read(base/'20261213_topics_v3/data/corpus_audit_all400.csv')}
 for r in b:
  q=old[r['sentence_id']]
  a.append(dict(uid='400:'+r['sentence_id'],sentence_id=r['sentence_id'],source='formal400',text=r['need_sentence'],doc_id=r['doc_id'],note_id=q['note_id'],original_group=q['corpus_group_id'],has_need='1',type=r['need_type_gold'],topic=r['topic_label_gold'],provenance='Historical confirmed annotation; not independent double-human gold',prior_scope_exclusion=q['revision_reason'] if 'outside_current' in q['excluded_reasons'] else ''))
 for r in a:
  r.setdefault('prior_scope_exclusion','');r['normalized']=norm(r['text']);r['brand']=docs.get(r['doc_id'],{}).get('brand_primary','');r['parent_note']=docs.get(r['doc_id'],{}).get('note_id','')
 parent=list(range(len(a)))
 def find(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 def union(i,j):
  i,j=find(i),find(j)
  if i!=j:parent[max(i,j)]=min(i,j)
 bykey={};links=[]
 for i,r in enumerate(a):
  for kind,value in [('doc',r['doc_id']),('note',r['note_id']),('note',r['parent_note']),('group',r['original_group']),('exact',r['normalized'])]:
   if not value:continue
   k=(kind,value)
   if k in bykey:union(i,bykey[k])
   else:bykey[k]=i
 # Character ngram candidate screening, then explicit sequence and length ratio check.
 from sklearn.feature_extraction.text import TfidfVectorizer
 v=TfidfVectorizer(analyzer='char',ngram_range=(2,4));x=v.fit_transform([r['normalized'] or '__empty__' for r in a]);sim=(x@x.T).tocoo()
 for i,j,s in zip(sim.row,sim.col,sim.data):
  if i>=j or s<.65:continue
  u,w=a[i]['normalized'],a[j]['normalized']
  if u==w or min(len(u),len(w))<10 or min(len(u),len(w))/max(len(u),len(w))<.85:continue
  ratio=difflib.SequenceMatcher(None,u,w,autojunk=False).ratio()
  if ratio>=.92:
   union(i,j);links.append(dict(left=a[i]['uid'],right=a[j]['uid'],sequence_ratio=ratio,cosine=float(s),type_conflict=a[i]['type']!=a[j]['type']))
 exact=collections.defaultdict(list)
 for r in a:exact[r['normalized']].append(r)
 conflicts=[];bad_type=set();bad_topic=set();cross=[]
 for text,rs in exact.items():
  types={r['type'] for r in rs if r['has_need']=='1'};binary={r['has_need'] for r in rs};topics={r['topic'] for r in rs if r['topic']}
  if len({r['source'].split('_')[0] for r in rs})>1:cross.append(dict(normalized=text,record_ids='|'.join(r['uid'] for r in rs),types='|'.join(sorted(types))))
  if len(types)>1 or len(binary)>1 or len(topics)>1:
   conflicts.append(dict(normalized=text,record_ids='|'.join(r['uid'] for r in rs),binary_labels='|'.join(sorted(binary)),type_labels='|'.join(sorted(types)),topic_labels='|'.join(sorted(topics))))
   if len(types)>1 or len(binary)>1:bad_type.add(text)
   if len(topics)>1 or len(binary)>1:bad_topic.add(text)
 for i,r in enumerate(a):r['group']='G'+str(find(i)).zfill(4)
 write(RUN/'data/all1205_provenance.csv',a);write(RUN/'data/conflicts_exact.csv',conflicts);write(RUN/'data/cross_source_exact.csv',cross);write(RUN/'data/near_duplicate_links.csv',links)
 # No majority adjudication: discard exact-label conflicts, known scope exclusions, and retain provenance lists.
 def build(task):
  selected=[]
  for text,rs in exact.items():
   eligible=[r for r in rs if not r['prior_scope_exclusion'] and r['has_need']=='1' and (r['type'] in LABELS if task=='type' else bool(r['topic']))]
   if not eligible or text in (bad_type if task=='type' else bad_topic):continue
   r=sorted(eligible,key=lambda r:(not r['source'].startswith('805'),r['uid']))[0].copy();r['source_record_ids']='|'.join(x['uid'] for x in eligible);r['label']=r[task];selected.append(r)
  return selected
 typed=build('type');themes=build('topic');write(RUN/'data/type_dataset.csv',typed);write(RUN/'data/topic_dataset.csv',themes)
 def counts(rs):return {l:dict(n=sum(r['label']==l for r in rs),groups=len({r['group'] for r in rs if r['label']==l})) for l in sorted({r['label'] for r in rs})}
 import torch,importlib.metadata as md
 env={'python':sys.version,'platform':platform.platform(),'packages':{k:md.version(k) for k in ['torch','transformers','scikit-learn','sentence-transformers','bertopic','hdbscan','umap-learn','matplotlib']},'cuda_available':torch.cuda.is_available(),'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,'cuda_memory_free_total':torch.cuda.mem_get_info() if torch.cuda.is_available() else None}
 dump(RUN/'environment.json',env)
 result={'at':datetime.datetime.now().isoformat(),'source805_types':dict(collections.Counter(r['type'] for r in a[:805])),'formal400_types':dict(collections.Counter(r['need_type_gold'] for r in b)),'formal26_counts':dict(collections.Counter(r['topic_label_gold'] for r in b)),'cross_source_doc_overlap':len({r['doc_id'] for r in a[:805]}&{r['doc_id'] for r in a[805:]}),'cross_source_normalized_exact_groups':len(cross),'exact_conflict_groups':len(conflicts),'near_duplicate_links':len(links),'merged_type_n':len(typed),'merged_type_counts':counts(typed),'topic_n':len(themes),'topic_counts':counts(themes),'group_sizes':collections.Counter(r['group'] for r in typed).most_common(8),'private_holdout_opened':False,'label_quality':'single-human / AI-assisted provenance; historical confirmed labels not double-human gold','merge_rule':'new derived version; exact same-label dedup, discard exact type/binary conflicts for type; discard exact theme/binary conflicts for retrieval; known scope exclusions removed; no relabel; doc/note/original conservative group/exact/near duplicate connected components','near_rule':'normalized char2-4 cosine>=.65 screening, sequence>=.92, length>=10 and length_ratio>=.85; group only, no automatic relabel','holdout_limit':'Private250 never opened; no new independent gold test. Existing public topic audit records contain no reserved-test exclusion among400; no additional claim of new holdout disjointness.'}
 dump(RUN/'audit.json',result);print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
