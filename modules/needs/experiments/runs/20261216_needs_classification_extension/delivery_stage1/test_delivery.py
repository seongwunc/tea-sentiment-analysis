"""Executable stage1 functional acceptance; synthetic examples are not evaluation gold."""
from stage_common import *
import subprocess,copy,traceback
from predict_offline import DeliveryPredictor,read_input,save_results,check_catalog
import argparse
CODE_STAGE=STAGE
ap=argparse.ArgumentParser();ap.add_argument('phase',choices=['core','cli','edge']);ap.add_argument('--run-dir',type=pathlib.Path)
a=ap.parse_args();phase=a.phase
if a.run_dir:
 STAGE=a.run_dir.resolve()
 if not STAGE.is_relative_to(CODE_STAGE):raise ValueError('run-dir must remain inside delivery_stage1')
 STAGE.mkdir(parents=True,exist_ok=True)
checks=[]
def check(name,condition,detail=None):
 checks.append({'name':name,'passed':bool(condition),'detail':detail})
def cli(args):
 p=subprocess.run([sys.executable,'-B','-X','utf8',str(CODE_STAGE/'predict_offline.py'),*map(str,args)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
 return p
cases=[
 ('explicit','这杯奶茶太甜了，希望以后可以增加三分糖选项。'),
 ('neutral','今天和朋友一起路过这家店。'),
 ('implicit','每次喝到最后都剩下一大杯冰块。'),
 ('disagreement','这杯奶茶太甜了，希望以后可以增加三分糖选项。'),
 ('minority_advice','建议把吸管和杯盖做成更方便回收的材质。'),
 ('possible_unknown','希望奶茶杯可以自动显示饮品的实时温度。'),
 ('return','希望重新上架以前的桂花乌龙。'),
 ('taste','这次奶茶味道不对，喝起来有股怪味。'),
]
items=[{'record_id':k,'doc_id':'DEMO_'+k,'text':t,'brand':'演示品牌','source':'synthetic_functional_demo','source_url':'demo://'+k} for k,t in cases]
items += [{'record_id':'empty','doc_id':'DEMO_empty','text':'','brand':'演示品牌','source':'synthetic_functional_demo'},{'record_id':'missing','doc_id':'DEMO_missing'},{'record_id':'numeric','text':123},'invalid_record']
if not (STAGE/'examples/batch.json').exists():
 (STAGE/'examples').mkdir(exist_ok=True)
 dump(STAGE/'examples/batch.json',items)
 write(STAGE/'examples/batch.csv',[{k:r.get(k,'') for k in ['record_id','doc_id','text','brand','source','source_url']} for r in items[:9]])
 with (STAGE/'examples/batch.jsonl').open('x',encoding='utf-8') as f:
  for row in items:f.write(json.dumps(row,ensure_ascii=False)+'\n')
  f.write('{ malformed json\n')
if phase=='core':
 p=DeliveryPredictor(with_bert=True)
 check('default_and_optional_bert_loaded',p.engine is not None and p.engine.bert is not None,p.initialization_error)
 check('resource_hashes_match',p.check['ok'],len(p.check['checked_files']))
 check('type_labels_match',set(p.engine.type_model.classes_)=={'痛点','期望','建议','未满足'},list(p.engine.type_model.classes_))
 check('formal26_and_index',len(p.engine.legal)==26 and p.engine.ref_emb.shape==(397,384))
 rows=[p.one(x) for x in items];save_results(STAGE/'results/batch_with_bert.jsonl',rows)
 check('single_positive_prediction',rows[0]['binary_prediction']==1,rows[0]['binary_score'])
 check('negative_skips_downstream',rows[1]['binary_prediction']==0 and rows[1]['type_candidate'] is None and rows[1]['topic_candidate'] is None)
 bc=rows[0]['binary_comparators']
 check('known_disagreement_retained',int(bc['rules']['prediction'])==1 and bc['tfidf']['prediction']==1 and bc['bert_seed42']['prediction']==0 and rows[0]['binary_disagreement'],bc)
 check('four_type_candidates',all(len(r['type_candidates'])==4 for r in rows if r.get('binary_prediction')==1))
 check('type_rejection_preserves_candidate',rows[0]['type_candidate'] is not None and rows[0]['type_prediction'] is None)
 check('topic_rejection_preserves_candidate',rows[0]['topic_candidate'] is not None and rows[0]['formal_topic_prediction'] is None)
 check('legal_formal_candidates_only',all(r.get('topic_candidate') in p.engine.legal or r.get('topic_candidate') is None for r in rows))
 check('all_machine_unconfirmed',all(r['human_confirmed'] is False and r['requires_human_review'] is True for r in rows))
 check('versions_and_provenance',all(r['model_versions'] and r['pipeline_version'] and r['doc_id']==items[i]['doc_id'] and r['input_metadata']['source_url']==items[i]['source_url'] for i,r in enumerate(rows[:8])))
 check('invalid_records_explicit_errors',all(r['status']=='error' and r['errors'] and r['binary_prediction'] is None for r in rows[8:]))
 check('repeat_same_process_exact',p.one(items[0])==rows[0])
 plain=DeliveryPredictor();plainrow=plain.one(items[0])
if phase=='cli':
 plain=DeliveryPredictor();plainrow=plain.one(items[0])
 for fmt in ['json','csv','jsonl']:
  out=STAGE/f'results/cli_{fmt}.jsonl';proc=cli(['--input',STAGE/f'examples/batch.{fmt}','--out',out])
  saved=[json.loads(x) for x in out.read_text(encoding='utf-8').splitlines()] if out.exists() else []
  check('cli_'+fmt,proc.returncode==0 and len(saved)==({'json':12,'csv':9,'jsonl':13}[fmt]),{'returncode':proc.returncode,'rows':len(saved),'stderr':proc.stderr[-1000:]})
  check('cli_'+fmt+'_repeat_score',bool(saved) and saved[0]==plainrow)
 proc=cli(['--text',items[0]['text'],'--doc-id','DEMO_single','--brand','演示品牌','--source','synthetic_functional_demo','--out',STAGE/'results/cli_single.jsonl'])
 check('cli_single',proc.returncode==0,proc.stderr[-1000:])
 for name,text in [('malformed.json','{broken'),('unsupported.txt','text')]:
  (STAGE/'examples'/name).write_text(text,encoding='utf-8')
 for name in ['malformed.json','unsupported.txt','not_found.json']:
  proc=cli(['--input',STAGE/'examples'/name,'--out',STAGE/'results'/f'error_{name}.jsonl'])
  saved=json.loads((STAGE/'results'/f'error_{name}.jsonl').read_text(encoding='utf-8'))
  check('file_error_'+name,proc.returncode==0 and saved['status']=='error' and bool(saved['errors']))
if phase=='edge':
 p=DeliveryPredictor();plain=p;rows=[p.one(x) for x in items]
 for mode in ['missing','sha','omitted','bert_missing']:
  cat=copy.deepcopy(p.catalog)
  if mode=='missing':cat['resources']['type_tfidf_lr']['files'][0]['path']='delivery_nonexistent_model.joblib'
  elif mode=='sha':cat['resources']['topic_index']['files'][0]['sha256']='0'*64
  elif mode=='omitted':del cat['resources']['binary_tfidf']
  else:cat['resources']['bert_comparator']['files'][0]['path']='delivery_nonexistent_bert.bin'
  path=STAGE/f'examples/catalog_{mode}.json';dump(path,cat)
  blocked=DeliveryPredictor(with_bert=mode=='bert_missing',catalog_path=path).one(items[0]);dump(STAGE/f'results/blocked_{mode}.json',blocked)
  check('resource_failure_'+mode,blocked['status']=='blocked_resource_error' and blocked['binary_prediction'] is None and blocked['human_confirmed'] is False)
 check('missing_metadata_not_inferred',bool(plain.one({'text':items[0]['text']})['review_reasons']) and plain.one({'text':items[0]['text']})['brand'] is None)
 existing=STAGE/'results/cli_single.jsonl';before=sha(existing)
 proc=cli(['--text','测试','--out',existing]);check('cli_refuses_overwrite',proc.returncode!=0 and sha(existing)==before)
 try:save_results(ROOT/'stage1_should_never_exist.jsonl',[]);blocked=False
 except ValueError:blocked=True
 check('outside_output_rejected',blocked and not (ROOT/'stage1_should_never_exist.jsonl').exists())
 try:read_input(ROOT/'.local-test/do_not_read.csv');blocked=False
 except ValueError:blocked=True
 check('private_test_input_rejected_without_access',blocked)
 proc=cli(['--retry-errors',STAGE/'results/cli_json.jsonl','--out',STAGE/'results/retry.jsonl'])
 retry=[json.loads(x) for x in (STAGE/'results/retry.jsonl').read_text(encoding='utf-8').splitlines()]
 original=[json.loads(x) for x in (STAGE/'results/cli_json.jsonl').read_text(encoding='utf-8').splitlines()]
 check('retry_keeps_good_rows',proc.returncode==0 and retry[:8]==original[:8] and len(retry)==len(original))
 check('possible_unknown_not_forced',rows[5]['formal_topic_prediction'] is None,{'binary':rows[5]['binary_prediction'],'candidate':rows[5]['topic_candidate'],'unknown':rows[5]['topic_unknown']})
 check('minority_case_executed_no_quality_claim',rows[4]['status'] not in ['error','blocked_resource_error'],{'binary':rows[4]['binary_prediction'],'type':rows[4]['type_candidate']})
 # Optional saved baselines: deserialize only; no fitting or rescoring.
 import joblib
 optional={}
 for name in ['type_svm','type_embedding_lr']:
  resource=p.catalog['resources'][name];path=next(ROOT/f['path'] for f in resource['files'] if f['path'].endswith('.joblib'))
  try:
   model=joblib.load(path);optional[name]={'loaded':True,'classes':[str(x) for x in model.classes_]}
  except Exception as e:optional[name]={'loaded':False,'error':str(e)}
 check('optional_type_baselines_load',all(x['loaded'] for x in optional.values()),optional)
report={'scope':'functional tests only; synthetic examples are not consumer data or accuracy evaluation','checks':checks,'passed':sum(x['passed'] for x in checks),'failed':sum(not x['passed'] for x in checks),'phase':phase,'lda_bertopic':'Not used by default pipeline; prior transform checks referenced in parent verification.json, not rerun in stage1.'}
dump(STAGE/f'test_results_{phase}.json',report)
print(json.dumps({'passed':report['passed'],'failed':report['failed']},ensure_ascii=False))
