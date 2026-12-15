"""Capture actual BERT training stdout/stderr and subprocess return code."""
import json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3];logs=root/'modules/needs/experiments/setup_logs_bert'
command=[sys.executable,'-X','utf8',str(root/'modules/needs/experiments/train_bert.py')]
start=time.time()
with (logs/'training.stdout.txt').open('x',encoding='utf-8') as stdout,(logs/'training.stderr.txt').open('x',encoding='utf-8') as stderr:
 p=subprocess.run(command,cwd=root,stdout=stdout,stderr=stderr)
(logs/'training.execution.json').write_text(json.dumps({'command':command,'returncode':p.returncode,'seconds':time.time()-start},indent=2),encoding='utf-8')
print('TRAINING_RETURN_CODE',p.returncode,flush=True)