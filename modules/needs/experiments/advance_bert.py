"""Advance at most two BERT epochs, retaining bounded-call execution evidence."""
import json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3];logs=root/'modules/needs/experiments/setup_logs_bert/segmented_invocations';logs.mkdir(exist_ok=True)
run=root/'modules/needs/experiments/runs/20261212_bert_v2'
index=len(list(logs.glob('*.execution.json')))+1
command=[sys.executable,'-X','utf8',str(root/'modules/needs/experiments/train_bert_resumable.py'),'--resume','--max-new-epochs','2']
start=time.time()
with (logs/f'{index:02d}.stdout.txt').open('x',encoding='utf-8') as stdout,(logs/f'{index:02d}.stderr.txt').open('x',encoding='utf-8') as stderr:
 p=subprocess.run(command,cwd=root,stdout=stdout,stderr=stderr)
(logs/f'{index:02d}.execution.json').write_text(json.dumps({'command':command,'returncode':p.returncode,'seconds':time.time()-start},indent=2),encoding='utf-8')
print((logs/f'{index:02d}.stdout.txt').read_text(encoding='utf-8')[-4000:],flush=True)
if p.returncode:print((logs/f'{index:02d}.stderr.txt').read_text(encoding='utf-8')[-3000:],flush=True)
assert p.returncode==0