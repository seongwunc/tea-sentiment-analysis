"""Finalize environment and saved-file integrity after topic experiments."""
import json,subprocess,sys,shutil,hashlib,os
from pathlib import Path
from datetime import datetime
from prepare_annotation import ROOT,sha,read_csv
BASE=ROOT/'modules/needs/experiments';RUN=BASE/'runs/20261213_topics_v2'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
 logs=RUN/'logs';logs.mkdir(exist_ok=True)
 envcheck={}
 for name in ['venv-bert','venv-tfidf']:
  python=ROOT/f'.{name}/Scripts/python.exe';proc=subprocess.run([str(python),'-m','pip','freeze'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
  assert proc.returncode==0,proc.stderr
  (logs/f'{name}_after.lock.txt').write_text(proc.stdout,encoding='utf-8')
  before=(BASE/f'setup_logs_topics/{name}_before.lock.txt').read_text(encoding='utf-8-sig')
  assert sorted(before.splitlines())==sorted(proc.stdout.splitlines()),name
  envcheck[name]={'freeze_unchanged':True,'entries':len(proc.stdout.splitlines())}
 proc=subprocess.run([sys.executable,'-m','pip','check'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
 (logs/'pip_check.stdout.txt').write_text(proc.stdout,encoding='utf-8');(logs/'pip_check.stderr.txt').write_text(proc.stderr,encoding='utf-8');assert proc.returncode==0,proc.stdout+proc.stderr
 envcheck['topics_pip_check']={'returncode':proc.returncode,'stdout':proc.stdout}
 dump(RUN/'environment_verification.json',envcheck)
 command=[sys.executable,'-X','utf8',str(BASE/'verify_topic_experiments.py')];start=datetime.now();proc=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
 (logs/'independent_verify.stdout.txt').write_text(proc.stdout,encoding='utf-8');(logs/'independent_verify.stderr.txt').write_text(proc.stderr,encoding='utf-8');dump(logs/'independent_verify.execution.json',{'command':command,'start':start.isoformat(),'end':datetime.now().isoformat(),'returncode':proc.returncode});assert proc.returncode==0,proc.stdout+proc.stderr
 for name in ['verify_topic_experiments.py','report_topic_experiments.py','summarize_topic_experiments.py','advance_topic_experiments.py','install_topic_dependencies.py','download_topic_embedding.py','finalize_topic_experiments.py','reparse_qwen_candidate_v2.py']:
  shutil.copy2(BASE/name,RUN/'code'/name)
 # Archive setup/each bounded training invocation. All logs already closed.
 target=logs/'setup_and_training';assert not target.exists(),'No log overwrite';shutil.copytree(BASE/'setup_logs_topics',target)
 htmlfile=RUN/'visualizations/主题模型交互浏览.html';page=htmlfile.read_text(encoding='utf-8');assert 'plotly.js' in page and len(page)>1000000 and '<table>' in page
 from PIL import Image
 imgs=[]
 for path in (RUN/'visualizations').glob('*.png'):
  with Image.open(path) as im:im.verify()
  imgs.append(path.name)
 from openpyxl import load_workbook
 wb=load_workbook(RUN/'review/主题语义与原句证据_待组员签核.xlsx',read_only=True);assert wb['逐主题审阅'].max_row==34 and wb['需求原句证据'].max_row==19;wb.close()
 assert len(read_csv(RUN/'review/topic_semantic_review.csv'))==33
 q=BASE/'runs/20261213_five_brand_qwen_reparse_v2';qm=json.loads((q/'final_artifact_sha256.json').read_text(encoding='utf-8'))
 for rel,h in qm.items():assert sha(q/rel)==h
 dump(RUN/'final_verification.json',{'status':'PASS','time':datetime.now().isoformat(),'independent_model_metrics_verified':18,'review_topics':33,'evidence_rows':18,'workbook_readback':'PASS','png_files_checked':imgs,'self_contained_interactive_html_bytes':htmlfile.stat().st_size,'classification_files_unchanged':681,'protected_files_unchanged':16,'embedding_source_files_unchanged':13,'original_environment_freezes_unchanged':envcheck,'qwen_candidate_files_verified':len(qm),'independent_test_opened':False,'manual_semantic_signoff':'pending; no fabricated human review','no_D_UI_or_teammate_code_changed':True})
 dump(RUN/'COMPLETE.json',{'status':'COMPLETE','completed':datetime.now().isoformat(),'successful_trials':18,'primary_lda':'lda_k14_s42','primary_bertopic':'bertopic_m25_s42_zh','auxiliary_bertopic':'bertopic_m8_s42_zh','report':'D模块_LDA与BERTopic主题挖掘对比报告.md','human_topic_signoff_pending':True,'independent_test_opened':False})
 # Manifest after closed output files; this script's stdout is not part of run files.
 manifest={str(p.relative_to(RUN)):sha(p) for p in RUN.rglob('*') if p.is_file() and p.name!='final_artifact_sha256.json'};dump(RUN/'final_artifact_sha256.json',manifest)
 for rel,h in manifest.items():assert sha(RUN/rel)==h
 print(json.dumps({'status':'FINAL_PASS','files_hashed':len(manifest),'env':envcheck},ensure_ascii=False))
if __name__=='__main__':main()
