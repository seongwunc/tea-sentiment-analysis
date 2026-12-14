from pathlib import Path
import json,hashlib,subprocess,shutil,re,collections,ast,csv
ROOT=Path.cwd();SRC=Path(r'C:\Users\wongc\Downloads\tea-sentiment-analysis-main');DESK=Path(r'C:\Users\wongc\Desktop\tea-sentiment-analysis-main2\tea-sentiment-analysis-main');OUT=ROOT/'docs/d_integration_20261215'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
tracked=[x for x in subprocess.check_output(['git','ls-files','-z']).decode().split('\0') if x]
before={n:sha(ROOT/n) for n in tracked};dump(OUT/'remote_baseline_sha256.json',before)
# Compare textual content while preserving exact binary hashes.
binary={'.xlsx','.png','.jpg','.gz','.docx','.pkl','.joblib','.npy','.npz','.pt','.safetensors'}
def equivalent(a,b):
 x,y=a.read_bytes(),b.read_bytes()
 return x==y if a.suffix in binary else x.replace(b'\r\n',b'\n')==y.replace(b'\r\n',b'\n')
comparison={'remote_commit':subprocess.check_output(['git','rev-parse','HEAD']).decode().strip(),'remote_branch':'main','desktop_tracked_files':len(tracked),'desktop_content_matches_all_remote_tracked':all((DESK/n).is_file() and equivalent(ROOT/n,DESK/n) for n in tracked),'main_A_documents_matches_remote_ignoring_line_endings':equivalent(ROOT/'dataset/processed/documents.csv',SRC/'dataset/processed/documents.csv')}
assert comparison['desktop_content_matches_all_remote_tracked'] and comparison['main_A_documents_matches_remote_ignoring_line_endings']
dump(OUT/'remote_desktop_comparison.json',comparison)
# Explicit run whitelist excludes all annotation candidate/test directories.
runs=['20261212_five_brand_data_v2','20261212_five_brand_baselines_v2','20261212_five_brand_bert_v4','20261213_five_brand_qwen_v1','20261213_five_brand_qwen_reparse_v2','20261213_topics_v2','20261213_topics_v3','20261213_topics_review_v1','20261213_topics_issue_audit_v1']
selected=list((SRC/'modules/needs/experiments').glob('*.py'))
for run in runs:
 d=SRC/'modules/needs/experiments/runs'/run
 assert d.is_dir(),run
 selected.extend(p for p in d.rglob('*') if p.is_file())
for d in [SRC/'modules/needs/integration',SRC/'docs/cross_module_audit_20261213']:
 selected.extend(p for p in d.rglob('*') if p.is_file())
# Include context as a historical reference, not a replacement of root project instructions.
selected=list(dict.fromkeys(selected));included=[];omitted=[];suspects=[]
for p in selected:
 rel=p.relative_to(SRC);name=str(rel).replace('\\','/');reason=''
 if p.suffix.lower() in {'.pt','.safetensors','.bin','.pkl','.joblib','.npy','.npz','.pyc'}:reason='binary_model_or_cache_not_in_git'
 elif p.stat().st_size>10_000_000:reason='over10MB_not_in_git'
 elif '__pycache__' in rel.parts:reason='cache'
 elif any(t in name.lower() for t in ['independent_test','test_reserved','sealed_test','test_gold']):reason='sealed_test_name_guard'
 if reason:omitted.append({'path':name,'bytes':p.stat().st_size,'sha256':sha(p),'reason':reason});continue
 if p.suffix.lower() in {'.py','.json','.csv','.md','.txt','.log','.html','.yaml','.toml'}:
  text=p.read_text(encoding='utf-8-sig',errors='replace')
  if re.search(r'(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{25,}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)',text):suspects.append(name)
 if p.suffix=='.py':ast.parse(p.read_text(encoding='utf-8-sig'),filename=name)
 included.append({'path':name,'bytes':p.stat().st_size,'sha256':sha(p)})
assert not suspects,'Credential-pattern findings; inspect filenames without disclosing values: '+str(suspects)
for entry in included:
 dest=ROOT/entry['path'];assert not dest.exists(),'Never overwrite tracked teammate file: '+entry['path'];dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(SRC/entry['path'],dest)
context=OUT/'D_PROJECT_CONTEXT_HISTORY.md';shutil.copy2(SRC/'PROJECT_CONTEXT_FOR_CODEX.md',context)
dump(OUT/'included_D_files.json',included);dump(OUT/'local_only_model_artifacts.json',omitted)
# Byte-preserving attributes keep original experiment manifests meaningful for included files.
(ROOT/'.gitattributes').write_text('''# D frozen experiment and review snapshots preserve their original bytes.
modules/needs/experiments/** -text
modules/needs/integration/** -text
docs/cross_module_audit_20261213/** -text
''',encoding='utf-8')
extra='''
# D experimental environments, pretrained weights and sealed evaluation data
.venv-*/
node_modules/
dist/
modules/needs/experiments/pretrained/
modules/needs/experiments/**/last_training_state.pt
modules/needs/experiments/**/*.safetensors
modules/needs/experiments/**/*.bin
modules/needs/experiments/**/*.pkl
modules/needs/experiments/**/*.joblib
modules/needs/experiments/**/*.npy
modules/needs/experiments/**/*.npz
annotation/needs_experiment_*/independent_test*/
annotation/needs_experiment_*/test_reserved*/
'''
with (ROOT/'.gitignore').open('a',encoding='utf-8') as f:f.write(extra)
# No runtime files, B/C/E outputs, base CSV or original D formal outputs are changed.
changed=[n for n,h in before.items() if sha(ROOT/n)!=h];assert changed==['.gitignore'],changed
assert all(sha(ROOT/e['path'])==e['sha256'] for e in included)
summary={'status':'LOCAL_D_ARTIFACT_INTEGRATION_PREPARED_NOT_PUSHED','base_commit':comparison['remote_commit'],'branch':'integration/d-needs-20261215','included_files':len(included),'included_bytes':sum(e['bytes'] for e in included),'omitted_binary_or_cache_files':len(omitted),'omitted_bytes':sum(e['bytes'] for e in omitted),'secret_pattern_findings':suspects,'teammate_tracked_files_modified':changed,'desktop_content_matches_remote':True,'independent250_read_or_copied':False,'runtime_frontend_changed':False,'B_official_version_selected':False,'model_training_performed':False,'push_performed':False,'copied_python_syntax_validated':sum(e['path'].endswith('.py') for e in included)}
dump(OUT/'preparation_summary.json',summary)
print(json.dumps(summary,ensure_ascii=False,indent=2))
