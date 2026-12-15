"""Label-free frozen four-method inference on250 targets; no fitting or score access."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['TOKENIZERS_PARALLELISM']='false';os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
import argparse,csv,datetime,hashlib,json,pathlib,random,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1];EXP=ROOT/'modules/needs/experiments';RUN=EXP/'runs';PRIVATE=ROOT/'.local-test/final_single_v2';PUBLIC=ROOT/'docs/d_final_single_20261215_v2';sys.path.insert(0,str(EXP))
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf-8')
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def locks():
 release=json.loads((PRIVATE/'release.json').read_text(encoding='utf-8'));assert release['status']=='single_human_reviewed_AI_assisted_ready'
 assert sha(PUBLIC/'protocol.json')==release['protocol_sha256'];p=json.loads((PUBLIC/'protocol.json').read_text(encoding='utf-8'))
 for rel,h in {**p['frozen_sha256'],**p['new_script_sha256']}.items():assert sha(ROOT/rel)==h,rel
 assert sha(PRIVATE/'inputs250.csv')==release['input_sha256']
 return release,p
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--method',choices=['rules','tfidf','bert','qwen'],required=True);ap.add_argument('--count',type=int,default=250);ap.add_argument('--resume',action='store_true');a=ap.parse_args();assert a.count>0
 release,protocol=locks();rows=read(PRIVATE/'inputs250.csv');assert len(rows)==250 and len({r['sentence_id'] for r in rows})==250;assert not any('gold' in k for k in rows[0])
 out=PRIVATE/'runs'/a.method
 if out.exists():assert a.resume,'Explicit resume required';assert not (out/'COMPLETE.json').exists(),'Completed run is immutable'
 else:out.mkdir(parents=True);dump(out/'configuration.json',{'method':a.method,'protocol_sha256':release['protocol_sha256'],'input_sha256':release['input_sha256'],'script_sha256':sha(pathlib.Path(__file__)),'python':sys.version,'model_fitted':False,'gold_loaded':False,'api_calls':0})
 rawdir=out/'raw';rawdir.mkdir(exist_ok=True);saved={}
 for f in rawdir.glob('*.json'):
  d=json.loads(f.read_text(encoding='utf-8'));assert d['sentence_id'] not in saved;saved[d['sentence_id']]=d
 assert set(saved).issubset(r['sentence_id'] for r in rows)
 pending=[(i,r) for i,r in enumerate(rows) if r['sentence_id'] not in saved][:a.count]
 import psutil
 process=psutil.Process();rss=process.memory_info().rss;start=time.perf_counter();load_start=start
 device='cpu';torch=None;config=None
 if a.method=='rules':
  from needs_rule_baseline import predict
 elif a.method=='tfidf':
  import joblib
  model=joblib.load(RUN/'20261212_five_brand_baselines_v2/tfidf_lr/model.joblib');positive=list(model.classes_).index('1')
 else:
  import numpy as np
  import torch
  from transformers import AutoTokenizer,BertForSequenceClassification,AutoModelForCausalLM,GenerationConfig
  random.seed(42);np.random.seed(42);torch.manual_seed(42);torch.cuda.manual_seed_all(42);torch.use_deterministic_algorithms(True);torch.backends.cudnn.benchmark=False;torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
  device='cuda' if torch.cuda.is_available() else 'cpu'
  if a.method=='bert':
   folder=RUN/'20261212_five_brand_bert_v4/seed_42/best_checkpoint';tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True);model=BertForSequenceClassification.from_pretrained(folder,local_files_only=True,attn_implementation='eager').to(device).eval()
  else:
   assert device=='cuda' and torch.cuda.is_bf16_supported(),'Fixed Qwen protocol requires BF16 CUDA'
   folder=EXP/'pretrained/Qwen2.5-1.5B-Instruct';tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True);model=AutoModelForCausalLM.from_pretrained(folder,local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa').to(device).eval()
   from run_five_brand_qwen import guarded_json
   prompt=json.loads((RUN/'20261213_five_brand_qwen_v1/prompt.json').read_text(encoding='utf-8'))
   config=GenerationConfig(do_sample=False,num_beams=1,max_new_tokens=32,temperature=None,top_p=None,top_k=None,repetition_penalty=1.,eos_token_id=model.generation_config.eos_token_id,pad_token_id=tokenizer.pad_token_id,bos_token_id=tokenizer.bos_token_id,use_cache=True)
 load_seconds=time.perf_counter()-load_start
 if torch is not None and device=='cuda':torch.cuda.reset_peak_memory_stats()
 invocation=datetime.datetime.now().strftime('%Y%m%dT%H%M%S_%f');done=[]
 def save(i,r,d):
  nonlocal rss
  record={'sentence_id':r['sentence_id'],'input_index':i,'method':a.method,'protocol_sha256':release['protocol_sha256'],'inference_invocation':invocation,'attempt':1,**d}
  assert record['prediction'] in ['0','1']
  f=rawdir/f'{i:04d}.json';assert not f.exists();tmp=f.with_suffix('.tmp');dump(tmp,record);tmp.replace(f);saved[r['sentence_id']]=record;done.append(r['sentence_id']);rss=max(rss,process.memory_info().rss)
  if len(done)%10==0:print(json.dumps({'method':a.method,'saved':len(saved),'total':250}),flush=True)
 if a.method=='bert':
  for j in range(0,len(pending),4):
   batch=pending[j:j+4];t=time.perf_counter();inputs=tokenizer([r['sentence_text'] for i,r in batch],truncation=True,max_length=512,padding=True,pad_to_multiple_of=8,return_tensors='pt').to(device)
   with torch.inference_mode():probs=torch.softmax(model(**inputs).logits.float(),dim=-1)[:,1].cpu().tolist()
   elapsed=time.perf_counter()-t
   for (i,r),p in zip(batch,probs):save(i,r,{'prediction':str(int(p>=.5)),'probability_need':p,'batch_seconds':elapsed,'batch_size':len(batch),'input_tokens_after_truncation':int(inputs['attention_mask'][0].sum()) if len(batch)==1 else None})
 else:
  for i,r in pending:
   t=time.perf_counter()
   if a.method=='rules':d=predict(r['sentence_text']);d['latency_seconds']=time.perf_counter()-t
   elif a.method=='tfidf':
    p=float(model.predict_proba([r['sentence_text']])[0,positive]);d={'prediction':str(int(p>=.5)),'probability_need':p,'latency_seconds':time.perf_counter()-t}
   else:
    msgs=[{'role':'system','content':prompt['system']},{'role':'user','content':prompt['user_template'].format(sentence_text=r['sentence_text'])}];ids=tokenizer.apply_chat_template(msgs,tokenize=True,add_generation_prompt=True,return_tensors='pt').to(device);assert ids.shape[1]+32<=32768
    try:
     with torch.inference_mode():output=model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),generation_config=config)
     torch.cuda.synchronize();generated=output[0,ids.shape[1]:].cpu().tolist();text=tokenizer.decode(generated,skip_special_tokens=True);p,status,reason=guarded_json(text);eos=model.generation_config.eos_token_id;eos=[eos] if isinstance(eos,int) else eos;terminated=bool(generated and generated[-1] in eos)
     if not terminated and len(generated)>=32:p=None;status='generation_limit';reason='max_new_tokens_reached_without_eos'
     d={'prediction':p if p is not None else '0','raw_return':text,'raw_return_with_special_tokens':tokenizer.decode(generated,skip_special_tokens=False),'input_token_ids':ids[0].cpu().tolist(),'output_token_ids':generated,'input_tokens':int(ids.shape[1]),'output_tokens':len(generated),'parse_status':status,'failure_reason':reason,'parsed_has_need':p,'eos_terminated':terminated,'fallback_count':int(p is None),'fallback_strategy':'invalid_output_to_0' if p is None else 'none','latency_seconds':time.perf_counter()-t}
    except Exception as e:d={'prediction':'0','raw_return':'','parse_status':'runtime_error','failure_reason':f'{type(e).__name__}: {e}','fallback_count':1,'fallback_strategy':'runtime_error_to_0','input_tokens':int(ids.shape[1]),'output_tokens':None,'latency_seconds':time.perf_counter()-t}
   save(i,r,d)
 info={'method':a.method,'invocation':invocation,'device':device,'completed_this_invocation':len(done),'saved_total':len(saved),'load_seconds':load_seconds,'total_seconds':time.perf_counter()-start,'process_peak_sampled_rss_bytes':rss,'gpu_peak_allocated_bytes':torch.cuda.max_memory_allocated() if torch is not None and device=='cuda' else 0,'gpu_peak_reserved_bytes':torch.cuda.max_memory_reserved() if torch is not None and device=='cuda' else 0,'device_name':torch.cuda.get_device_name() if torch is not None and device=='cuda' else 'CPU','api_calls':0,'api_charge_cny':0,'electricity':'not metered; no assertion of zero cost','quantization':'none','temperature':0 if a.method=='qwen' else None,'max_new_tokens':32 if a.method=='qwen' else None,'gold_loaded':False,'model_fitted':False}
 dump(out/('invocation_'+invocation+'.json'),info)
 if len(saved)==250:
  ordered=[{**r,**saved[r['sentence_id']]} for r in rows];fields=list(dict.fromkeys(k for r in ordered for k in r))
  with (out/'predictions250.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(ordered)
  dump(out/'COMPLETE.json',{'n':250,'input_sha256':release['input_sha256'],'prediction_sha256':sha(out/'predictions250.csv'),'protocol_sha256':release['protocol_sha256'],'method':a.method,'all_gold_unseen_by_inference':True,'frozen_model_unchanged':True})
 print(json.dumps(info,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
