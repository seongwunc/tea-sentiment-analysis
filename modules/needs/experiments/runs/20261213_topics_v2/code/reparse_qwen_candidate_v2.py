"""Posthoc parsing-only candidate; original raw generations and strict v1 untouched."""
import ast,json,re,shutil,time,collections
from pathlib import Path
from fractions import Fraction
from prepare_annotation import ROOT,read_csv,write_csv,sha
from evaluate_rules import metrics
BASE=ROOT/'modules/needs/experiments';OLD=BASE/'runs/20261213_five_brand_qwen_v1';OUT=BASE/'runs/20261213_five_brand_qwen_reparse_v2'
def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
# Exact original parser AST, without importing inference framework/model.
source=OLD/'code/run_five_brand_qwen.py';tree=ast.parse(source.read_text(encoding='utf-8-sig'));fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='guarded_json');scope={'json':json};exec(compile(ast.Module(body=[fn],type_ignores=[]),str(source),'exec'),scope);strict=scope['guarded_json']
def relaxed(raw):
 pred,status,reason=strict(raw)
 if status=='ok':return pred,'strict_json',''
 s=raw.strip()
 if s in {'0','1'}:return s,'exact_bare_binary',''
 match=re.fullmatch(r'```(?:json)?\s*\n(.*?)\n```',s,flags=re.DOTALL)
 if match:
  pred,status,reason=strict(match.group(1))
  if status=='ok':return pred,'whole_fenced_json',''
 return '0','fallback_zero',reason

def main():
 assert not OUT.exists(),'No overwrite';OUT.mkdir();(OUT/'code').mkdir();(OUT/'raw_snapshot').mkdir()
 shutil.copy2(__file__,OUT/'code'/Path(__file__).name);shutil.copy2(source,OUT/'code/original_parser_source.py')
 manifest=json.loads((OLD/'final_artifact_sha256.json').read_text(encoding='utf-8'))
 for rel,h in manifest.items():assert sha(OLD/rel)==h
 protocol={'status':'posthoc_parser_candidate_not_independent_test','frozen_before_scoring':True,'policy':['original strict parser first','whole stripped bare 0 or1 only','whole fenced json or unlabeled codeblock; newline delimiters; schema exact and duplicate keys forbidden','otherwise fallback0; no explanatory text extraction'],'paid_calls':0,'new_generated_tokens':0,'original_generation_unchanged':True,'source_parser_sha256':sha(source),'dev_n':204,'no_prompt_change':True,'no_test_access':True}
 dump(OUT/'protocol.json',protocol)
 # Regression cases for dangerous ambiguity/schema coercion, not label examples.
 valid={'0':'0','1':'1',' {"has_need":1} ':'1','```json\n{"has_need":0}\n```':'0','```\n{"has_need":1}\n```':'1'}
 invalid=['true','2','0 or 1','解释：1','{"has_need":true}','{"has_need":1,"has_need":0}','```json\n{"has_need":1}\n```理由','```json\n{"has_need":"1"}\n```']
 for raw,y in valid.items():assert relaxed(raw)[0]==y and relaxed(raw)[1]!='fallback_zero'
 for raw in invalid:assert relaxed(raw)[1]=='fallback_zero',raw
 start=time.perf_counter();rows=read_csv(OLD/'dev_predictions.csv');predictions=[];rawmap={json.loads(p.read_text(encoding='utf-8'))['sentence_id']:p for p in (OLD/'raw').glob('*.json')}
 for r in rows:
  p=rawmap[r['sentence_id']];raw=json.loads(p.read_text(encoding='utf-8'));assert r['raw_return']==raw['raw_return']
  old,status,why=strict(raw['raw_return']);assert (old if status=='ok' else '0')==r['prediction']
  pred,mode,reason=relaxed(raw['raw_return']);x={k:r[k] for k in ['sentence_id','doc_id','brand_primary','sentence_text','has_need_gold']};x.update(raw_return=raw['raw_return'],strict_prediction=r['prediction'],strict_parse_status=status,prediction=pred,parse_mode=mode,parse_success=str(mode!='fallback_zero'),failure_reason=reason,fallback_count=int(mode=='fallback_zero'),raw_source=p.relative_to(ROOT).as_posix(),raw_sha256=sha(p));predictions.append(x);shutil.copy2(p,OUT/'raw_snapshot'/p.name)
 seconds=time.perf_counter()-start
 write_csv(OUT/'dev_predictions.csv',list(predictions[0]),predictions)
 write_csv(OUT/'dev_errors.csv',list(predictions[0])+['error_type'],[{**r,'error_type':'FP' if r['prediction']=='1' else 'FN'} for r in predictions if r['prediction']!=r['has_need_gold']])
 score=lambda rs,key='prediction':metrics([r['has_need_gold'] for r in rs],[r[key] for r in rs])
 result={'candidate':score(predictions),'strict_v1':score(predictions,'strict_prediction'),'parse_counts':dict(collections.Counter(r['parse_mode'] for r in predictions)),'by_brand':{b:score([r for r in predictions if r['brand_primary']==b]) for b in sorted({r['brand_primary'] for r in predictions})},'changed_predictions':sum(r['prediction']!=r['strict_prediction'] for r in predictions),'reparse_seconds_including_snapshot_copy':seconds,'new_generated_tokens':0,'new_api_cost_cny':0,'synthetic_parser_cases_passed':len(valid)+len(invalid)}
 dump(OUT/'metrics.json',result)
 # Readback and exact count-based rational arithmetic, independent of shared evaluator.
 reread=read_csv(OUT/'dev_predictions.csv');assert len(reread)==204 and len({r['sentence_id'] for r in reread})==204
 tp=sum(r['prediction']=='1' and r['has_need_gold']=='1' for r in reread);tn=sum(r['prediction']=='0' and r['has_need_gold']=='0' for r in reread);fp=sum(r['prediction']=='1' and r['has_need_gold']=='0' for r in reread);fn=sum(r['prediction']=='0' and r['has_need_gold']=='1' for r in reread)
 exact={'precision':Fraction(tp,tp+fp),'recall':Fraction(tp,tp+fn),'f1':Fraction(2*tp,2*tp+fp+fn),'macro_f1':(Fraction(2*tp,2*tp+fp+fn)+Fraction(2*tn,2*tn+fp+fn))/2,'accuracy':Fraction(tp+tn,204)}
 for k,v in exact.items():assert abs(float(v)-result['candidate'][k])<1e-12
 for rel,h in manifest.items():assert sha(OLD/rel)==h
 dump(OUT/'verification.json',{'status':'PASS','exact_fraction_scores':{k:str(v) for k,v in exact.items()},'strict_files_unchanged':len(manifest),'raw_sources':204,'parser_tests':len(valid)+len(invalid),'no_new_generation':True})
 s=result['strict_v1'];v=result['candidate'];text=f'''# Qwen v2：仅重解析候选实验\n\n固定裸数字/完整合法代码块规则后，仅重读原204句输出，无新生成、无Prompt修改、无API费用、无测试集访问。该策略在看过开发集格式失败后提出，属于事后候选，不替换v1主表。\n\n|方案|P|R|F1|Macro-F1|Accuracy|TN/FP/FN/TP|\n|---|---:|---:|---:|---:|---:|---|\n'''
 for name,m in [('严格v1',s),('宽松v2候选',v)]:
  c=m['confusion_matrix'];text+=f"|{name}|{m['precision']:.6f}|{m['recall']:.6f}|{m['f1']:.6f}|{m['macro_f1']:.6f}|{m['accuracy']:.6f}|{c['TN']}/{c['FP']}/{c['FN']}/{c['TP']}|\n"
 text+=f"\n解析模式：{result['parse_counts']}。预测改变{result['changed_predictions']}句。格式可用性改善不等于需求判别改善；裸数字1会使原回退0变为1，同时增加召回和误报。保留候选用于工程解析说明，不据此重新选主分类模型。逐品牌成绩在metrics.json，逐条原始输出和错误均留存。原v1哈希核验通过。\n"
 (OUT/'Qwen_v2_仅重解析候选报告.md').write_text(text,encoding='utf-8')
 dump(OUT/'final_artifact_sha256.json',{str(p.relative_to(OUT)):sha(p) for p in OUT.rglob('*') if p.is_file()})
 print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
