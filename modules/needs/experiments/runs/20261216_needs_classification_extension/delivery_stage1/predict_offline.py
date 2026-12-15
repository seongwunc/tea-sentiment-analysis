"""Stage1 delivery wrapper: reuses frozen Predictor, adds validated resources and stable IO."""
from stage_common import *
import argparse,datetime,math
sys.path.insert(0,str(EXPERIMENT))
from predict import Predictor as ExistingPredictor
import numpy as np
VERSION='d_needs_delivery_stage1_v1'

def check_catalog(catalog,with_bert=False):
 required={'binary_tfidf','rules','type_tfidf_lr','topic_index','semantic_encoder','legacy_predictor_code'}
 if with_bert:required.add('bert_comparator')
 errors=[];checked=[];versions={}
 for name in sorted(required-set(catalog.get('resources',{}))):errors.append({'resource':name,'error':'required resource missing from catalog'})
 for name,resource in catalog['resources'].items():
  versions[name]=resource['version']
  if name not in required:continue
  if not resource.get('files'):errors.append({'resource':name,'error':'empty resource file list'})
  for f in resource['files']:
   path=(ROOT/f['path']).resolve()
   try:
    if not path.is_relative_to(ROOT):raise ValueError('resource escapes project root')
    if not path.is_file():raise FileNotFoundError(f['path'])
    if sha(path)!=f['sha256']:raise ValueError('SHA256 mismatch: '+f['path'])
    checked.append(f['path'])
   except Exception as e:errors.append({'resource':name,'path':f['path'],'error':f'{type(e).__name__}: {e}'})
 return {'ok':not errors,'errors':errors,'checked_files':checked,'versions':versions}

class DeliveryPredictor:
 def __init__(self,with_bert=False,catalog_path=None):
  self.with_bert=with_bert;self.catalog_path=pathlib.Path(catalog_path or STAGE/'model_catalog.json').resolve()
  if not self.catalog_path.is_relative_to(STAGE):raise ValueError('catalog must remain inside delivery_stage1')
  self.engine=None;self.encoder=None;self.initialization_error=None
  try:
   self.catalog=json.loads(self.catalog_path.read_text(encoding='utf-8-sig'));self.check=check_catalog(self.catalog,with_bert)
  except Exception as e:
   self.catalog={};self.check={'ok':False,'errors':[{'resource':'catalog','error':f'{type(e).__name__}: {e}'}],'checked_files':[],'versions':{}}
  if self.check['ok']:
   try:
    self.engine=ExistingPredictor(with_bert=with_bert,type_method='tfidf_lr')
    assert set(self.engine.type_model.classes_)=={'痛点','期望','建议','未满足'}
    assert len(self.engine.legal)==26 and self.engine.ref_emb.shape==(len(self.engine.refs),384)
    if self.engine.load_errors:raise RuntimeError(json.dumps(self.engine.load_errors,ensure_ascii=False))
   except Exception as e:self.initialization_error=f'{type(e).__name__}: {e}';self.engine=None
 def encode(self,texts):
  import torch
  from sentence_transformers import SentenceTransformer
  if self.encoder is None:
   torch.set_num_threads(4);torch.manual_seed(42)
   encpath=ROOT/'modules/needs/experiments/pretrained/paraphrase-multilingual-MiniLM-L12-v2'
   self.encoder=SentenceTransformer(str(encpath),device='cpu',local_files_only=True).eval()
  chunks=[];owners=[];weights=[];limit=self.encoder.max_seq_length
  for i,text in enumerate(texts):
   offsets=self.encoder.tokenizer(text,add_special_tokens=False,return_offsets_mapping=True,truncation=False)['offset_mapping'];step=limit-4
   parts=[text] if len(offsets)+2<=limit else [text[offsets[j][0]:offsets[min(j+step,len(offsets))-1][1]] for j in range(0,len(offsets),step)]
   for part in parts:chunks.append(part);owners.append(i);weights.append(max(1,len(self.encoder.tokenizer(part,add_special_tokens=True)['input_ids'])-2))
  vs=self.encoder.encode(chunks,batch_size=16,show_progress_bar=False,convert_to_numpy=True,normalize_embeddings=True)
  result=np.zeros((len(texts),vs.shape[1]),dtype=np.float32)
  for v,i,w in zip(vs,owners,weights):result[i]+=v*w
  result/=np.maximum(np.linalg.norm(result,axis=1,keepdims=True),1e-12)
  return result
 def empty(self,item):
  return {'doc_id':item.get('doc_id'),'text':item.get('text'),'brand':item.get('brand'),'source':item.get('source'),'record_id':item.get('record_id'),'binary_prediction':None,'binary_model':'frozen_tfidf_lr_v2','binary_score':None,'binary_comparators':{},'binary_disagreement':None,'type_candidate':None,'type_prediction':None,'type_model':'extension_v1:tfidf_lr','type_score':None,'type_candidates':[],'formal_topic_prediction':None,'topic_candidate':None,'topic_method':'frozen_MiniLM_nearest_confirmed_example_extension_v1','topic_score':None,'topic_top3':[],'topic_tfidf_top3':[],'topic_unknown':None,'status':'error','requires_human_review':True,'human_confirmed':False,'review_reasons':[],'errors':[]}
 def one(self,obj):
  item=obj if isinstance(obj,dict) else {'text':None,'source':'invalid_input_record','_input_error':'record must be a JSON object'};result=self.empty(item)
  if not isinstance(item.get('text'),str) or not item.get('text','').strip():result['errors'].append('invalid_text: text must be a non-empty string')
  if item.get('_input_error'):result['errors'].append('input_error: '+str(item['_input_error']))
  if not result['errors']:
   if not self.check['ok']:result['errors']=['resource_validation_failed'];result['resource_errors']=self.check['errors'];result['status']='blocked_resource_error'
   elif self.engine is None:result['errors']=['model_initialization_failed: '+str(self.initialization_error)];result['status']='blocked_resource_error'
   else:
    try:
     bp=float(self.engine.binary.predict_proba([item['text']])[0,list(self.engine.binary.classes_).index('1')]);vector=self.encode([item['text']])[0] if bp>=.5 else None
     result=self.engine.one(item,vector=vector)
     # Enrich only; retain original labels, thresholds, rejection and disagreement decisions.
     result['record_id']=item.get('record_id');result['type_candidates']=[]
     if result.get('binary_prediction')==1:
      p=self.engine.type_model.predict_proba([item['text']])[0];ix=np.argsort(p)[::-1];result['type_candidates']=[{'label':str(self.engine.type_model.classes_[j]),'score':float(p[j])} for j in ix]
     if self.with_bert:
      import torch
      length=len(self.engine.tokenizer(item['text'],truncation=False,add_special_tokens=True)['input_ids']);result['bert_input_tokens']=length;result['bert_truncated']=length>512
      if length>512:result['review_reasons'].append('bert_input_truncated_to_frozen_512_token_limit')
    except Exception as e:result=self.empty(item);result['errors']=[f'prediction_failed: {type(e).__name__}: {e}']
  result['human_confirmed']=False;result['requires_human_review']=True
  result.setdefault('review_reasons',[])
  if not item.get('doc_id'):result['review_reasons'].append('missing_source_doc_id')
  if not item.get('brand'):result['review_reasons'].append('brand_not_supplied_not_inferred')
  if not item.get('source'):result['review_reasons'].append('source_not_supplied')
  result['review_reasons']=list(dict.fromkeys(result['review_reasons']))
  result['pipeline_version']=VERSION;result['resource_catalog_sha256']=sha(self.catalog_path) if self.catalog_path.is_file() else None;result['model_versions']={k:v for k,v in self.check['versions'].items() if k in ['binary_tfidf','rules','type_tfidf_lr','topic_index','semantic_encoder'] or (self.with_bert and k=='bert_comparator')}
  result['inference_device']='cpu';result['score_interpretation']='uncalibrated classifier probabilities / cosine similarities; not satisfaction, severity or opportunity scores';result['input_metadata']={k:v for k,v in item.items() if k not in ['text','_input_error']}
  return result

def read_input(path):
 path=block_private(path)
 if path.suffix.lower()=='.csv':return read(path)
 if path.suffix.lower()=='.json':
  obj=json.loads(path.read_text(encoding='utf-8-sig'));return obj if isinstance(obj,list) else [obj]
 if path.suffix.lower()!='.jsonl':raise ValueError('Supported input extensions: .csv, .json, .jsonl')
 result=[]
 for i,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
  if not line.strip():continue
  try:obj=json.loads(line)
  except Exception as e:obj={'text':None,'source':f'{path.name}:line{i}','_input_error':f'{type(e).__name__}: {e}'}
  result.append(obj)
 return result

def save_results(path,records):
 path=pathlib.Path(path).resolve()
 if not path.is_relative_to(STAGE):raise ValueError('Outputs must remain within delivery_stage1')
 if path.exists():raise FileExistsError('Refuse overwrite: '+str(path))
 path.parent.mkdir(parents=True,exist_ok=True)
 # Exclusive creation also prevents a check-then-write race from replacing a file.
 with path.open('x',encoding='utf-8') as f:
  for row in records:f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')

def main():
 ap=argparse.ArgumentParser(description=__doc__);group=ap.add_mutually_exclusive_group(required=True);group.add_argument('--text');group.add_argument('--input',type=pathlib.Path);group.add_argument('--retry-errors',type=pathlib.Path);ap.add_argument('--doc-id');ap.add_argument('--brand');ap.add_argument('--source');ap.add_argument('--with-bert',action='store_true');ap.add_argument('--catalog',type=pathlib.Path);ap.add_argument('--out',type=pathlib.Path,required=True);a=ap.parse_args()
 out=a.out.resolve()
 if not out.is_relative_to(STAGE):ap.error('out must be inside delivery_stage1')
 if out.exists():ap.error('Refuse overwrite: choose another output filename')
 try:items=[{'text':a.text,'doc_id':a.doc_id,'brand':a.brand,'source':a.source}] if a.text is not None else read_input(a.input or a.retry_errors)
 except Exception as e:items=[{'text':None,'source':str(a.input or a.retry_errors),'_input_error':f'{type(e).__name__}: {e}'}]
 predictor=DeliveryPredictor(with_bert=a.with_bert,catalog_path=a.catalog);records=[]
 for item in items:
  if a.retry_errors and isinstance(item,dict) and item.get('status') not in ['error','partial_pending_review','blocked_resource_error']:records.append(item);continue
  if a.retry_errors and isinstance(item,dict) and isinstance(item.get('input_metadata'),dict):item={**item['input_metadata'],'text':item.get('text'),'doc_id':item.get('doc_id'),'brand':item.get('brand'),'source':item.get('source')}
  records.append(predictor.one(item))
 save_results(out,records);errors=sum(r['status'] in ['error','blocked_resource_error','partial_pending_review'] for r in records)
 print(json.dumps({'output':str(out),'rows':len(records),'error_or_partial_rows':errors,'pipeline_version':VERSION,'human_confirmed_rows':0,'official_tables_updated':False},ensure_ascii=False))
if __name__=='__main__':main()
