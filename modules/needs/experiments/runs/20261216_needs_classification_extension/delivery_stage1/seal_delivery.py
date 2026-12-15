"""Seal a finished stage1 delivery; manifests cannot be overwritten."""
from stage_common import *
import ast
for p in STAGE.glob('*.py'):ast.parse(p.read_text(encoding='utf-8-sig'))
test=json.loads((STAGE/'test_results.json').read_text(encoding='utf-8'))
protected=json.loads((STAGE/'original_files_final_verified.json').read_text(encoding='utf-8'))
report={'stage':'delivery_stage1','date':'2026-12-16','engineering_acceptance':'PASS' if test['failed']==0 and protected['status']=='PASS' else 'FAIL','functional_passed':test['passed'],'functional_failed':test['failed'],'protected_files':protected['protected_files'],'protected_mismatches':protected['mismatches'],'model_quality_approved_for_unreviewed_use':False,'portable_standalone':False,'models_retrained':False,'web_integrated':False,'git_commit':False,'all_delivery_python_syntax_checked':True,'final_acceptance_results':'acceptance_runs/final','extra_acceptance_results':'acceptance_runs/final_extra','note':'Frozen results unchanged; inherited group overmerging documented; source and brand passed through, not automatically verified.'}
dump(STAGE/'delivery_verification.json',report)
files=[]
for p in sorted(STAGE.rglob('*')):
 if not p.is_file() or 'runtime_cache' in p.parts or '__pycache__' in p.parts or p.name in ['FILE_MANIFEST.csv','delivery_sha256.json']:continue
 files.append({'path':p.relative_to(STAGE).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)})
write(STAGE/'FILE_MANIFEST.csv',files)
entries={r['path']:r['sha256'] for r in files};entries['FILE_MANIFEST.csv']=sha(STAGE/'FILE_MANIFEST.csv')
dump(STAGE/'delivery_sha256.json',{'path_basis':'delivery_stage1','excludes':['delivery_sha256.json','runtime_cache/','__pycache__/'],'files':entries})
print(json.dumps({'status':report['engineering_acceptance'],'artifact_files_hashed':len(entries),'original_files_unchanged':protected['protected_files'],'test_passed':test['passed'],'test_failed':test['failed']}))
