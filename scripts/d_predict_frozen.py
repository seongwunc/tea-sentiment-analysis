"""Offline inference with frozen models. Default input is exposed dev204 only."""
import os
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1';os.environ['TOKENIZERS_PARALLELISM']='false';os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
import argparse,csv,hashlib,importlib.util,json,pathlib,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1];EXP=ROOT/'modules/needs/experiments';RUN=EXP/'runs';sys.path.insert(0,str(EXP))
def read(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf-8')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--method',choices=['rules','tfidf','bert','qwen'],required=True);ap.add_argument('--out',required=True);ap.add_argument('--limit',type=int);ap.add_argument('--final-gold');a=ap.parse_args()
 out=(ROOT/a.out).resolve();assert out.is_relative_to(ROOT);assert not out.exists(),'Refuse to overwrite inference record'
 if a.final_gold:
  assert a.limit is None,'Final test may not be truncated'
  protocol=json.loads((ROOT/'docs/d_delivery_20261215/final_test_protocol.json').read_text(encoding='utf-8'))
  approval=json.loads((ROOT/'.local-test/gold_release.json').read_text(encoding='utf-8'))
  assert approval['status']=='human_gold_ready';assert approval['protocol_sha256']==sha(ROOT/'docs/d_delivery_20261215/final_test_protocol.json')
  source=pathlib.Path(a.final_gold).resolve();assert source==ROOT/'.local-test/gold.csv';assert sha(source)==approval['gold_sha256']
  # Lock checks happen before opening target text.
  for rel,h in protocol['frozen_sha256'].items():assert sha(ROOT/rel)==h,rel
 else:source=RUN/'20261212_five_brand_data_v2/data/dev.csv'
 rows=read(source);assert len(rows)==(250 if a.final_gold else 204)
 if a.limit:rows=rows[:a.limit]
 out.mkdir(parents=True);start=time.perf_counter();extra={'method':a.method,'python':sys.version,'input_sha256':sha(source),'input_scope':'final250' if a.final_gold else 'dev204_replay','model_fitted':False,'external_api_calls':0};pred=[]
 if a.method=='rules':
  from needs_rule_baseline import predict
  pred=[dict(r,**predict(r['sentence_text'])) for r in rows]
 elif a.method=='tfidf':
  import joblib
  model=joblib.load(RUN/'20261212_five_brand_baselines_v2/tfidf_lr/model.joblib');ix=list(model.classes_).index('1')
  ps=model.predict_proba([r['sentence_text'] for r in rows])[:,ix]
  pred=[dict(r,prediction=str(int(p>=.5)),probability_need=float(p)) for r,p in zip(rows,ps)]
 elif a.method=='bert':
  import torch
  from transformers import AutoTokenizer,BertForSequenceClassification
  torch.manual_seed(42);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.use_deterministic_algorithms(True)
  device='cuda' if torch.cuda.is_available() else 'cpu';folder=RUN/'20261212_five_brand_bert_v4/seed_42/best_checkpoint'
  tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True);model=BertForSequenceClassification.from_pretrained(folder,local_files_only=True,attn_implementation='eager').to(device).eval()
  for i in range(0,len(rows),4):
   batch=rows[i:i+4];features=tokenizer([r['sentence_text'] for r in batch],truncation=True,max_length=512,padding=True,pad_to_multiple_of=8,return_tensors='pt').to(device)
   with torch.inference_mode():ps=torch.softmax(model(**features).logits.float(),dim=-1)[:,1].cpu().tolist()
   pred.extend(dict(r,prediction=str(int(p>=.5)),probability_need=p) for r,p in zip(batch,ps))
  extra.update(device=device,threshold=.5,epoch=1,seed=42,inference_precision='fp32')
 else:
  import torch
  from transformers import AutoTokenizer,AutoModelForCausalLM,GenerationConfig
  from run_five_brand_qwen import guarded_json
  assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(),'Frozen Qwen protocol requires BF16 CUDA; no silent device change'
  torch.manual_seed(42);torch.cuda.manual_seed_all(42);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.use_deterministic_algorithms(True)
  source_model=EXP/'pretrained/Qwen2.5-1.5B-Instruct';tokenizer=AutoTokenizer.from_pretrained(source_model,local_files_only=True)
  model=AutoModelForCausalLM.from_pretrained(source_model,local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa').to('cuda').eval()
  prompt=json.loads((RUN/'20261213_five_brand_qwen_v1/prompt.json').read_text(encoding='utf-8'))
  config=GenerationConfig(do_sample=False,num_beams=1,max_new_tokens=32,temperature=None,top_p=None,top_k=None,repetition_penalty=1.,eos_token_id=model.generation_config.eos_token_id,pad_token_id=tokenizer.pad_token_id,bos_token_id=tokenizer.bos_token_id,use_cache=True)
  raw=[]
  for r in rows:
   t=time.perf_counter();msgs=[{'role':'system','content':prompt['system']},{'role':'user','content':prompt['user_template'].format(sentence_text=r['sentence_text'])}]
   ids=tokenizer.apply_chat_template(msgs,tokenize=True,add_generation_prompt=True,return_tensors='pt').to('cuda');assert ids.shape[1]+32<=32768
   item=dict(r)
   try:
    with torch.inference_mode():output=model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),generation_config=config)
    generated=output[0,ids.shape[1]:].cpu().tolist();text=tokenizer.decode(generated,skip_special_tokens=True);p,status,reason=guarded_json(text)
    eos=model.generation_config.eos_token_id;eos=[eos] if isinstance(eos,int) else eos;terminated=bool(generated and generated[-1] in eos)
    if not terminated and len(generated)>=32:p=None;status='generation_limit';reason='max_new_tokens_reached_without_eos'
    item.update(raw_return=text,prediction=p if p is not None else '0',parse_status=status,failure_reason=reason,fallback_count=int(p is None),input_tokens=int(ids.shape[1]),output_tokens=len(generated),latency_seconds=time.perf_counter()-t)
   except Exception as e:item.update(raw_return='',prediction='0',parse_status='runtime_error',failure_reason=f'{type(e).__name__}: {e}',fallback_count=1,latency_seconds=time.perf_counter()-t)
   pred.append(item)
   with (out/'raw.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(item,ensure_ascii=False)+'\n')
  extra.update(device='cuda',dtype='bfloat16',temperature=0,max_new_tokens=32,quantization='none')
 fields=list(dict.fromkeys(k for r in pred for k in r))
 with (out/'predictions.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(pred)
 from evaluate_rules import metrics
 result=metrics([r['has_need_gold'] for r in pred],[r['prediction'] for r in pred]);dump(out/'metrics.json',result)
 errors=[dict(r,error_type='FP' if r['prediction']=='1' else 'FN') for r in pred if r['prediction']!=r['has_need_gold']]
 with (out/'errors.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields+['error_type']);w.writeheader();w.writerows(errors)
 extra.update(n=len(pred),seconds=time.perf_counter()-start,script_sha256=sha(pathlib.Path(__file__)))
 if not a.final_gold:
  history={'rules':'20261212_five_brand_baselines_v2/rules_v1','tfidf':'20261212_five_brand_baselines_v2/tfidf_lr','bert':'20261212_five_brand_bert_v4','qwen':'20261213_five_brand_qwen_v1'}
  old=read(RUN/history[a.method]/'dev_predictions.csv')[:len(rows)]
  assert [(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in old]==[(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in rows]
  differences=[r['sentence_id'] for r,p in zip(old,pred) if r['prediction']!=p['prediction']];extra.update(differences_from_frozen_predictions=differences,all_frozen_predictions_reproduced=not differences)
 dump(out/'execution.json',extra);dump(out/'artifact_sha256.json',{p.name:sha(p) for p in out.iterdir() if p.is_file()})
 print(json.dumps({'execution':extra,'metrics':result},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
