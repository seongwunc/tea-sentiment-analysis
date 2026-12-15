"""Run one durable BERT segment and archive command, logs and return code."""
import json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3]
run=root/'modules/needs/experiments/runs/20261212_five_brand_bert_v4'
logs=root/'modules/needs/experiments/setup_logs_five_brand_bert/v4';logs.mkdir(parents=True,exist_ok=True)
i=len(list(logs.glob('*.stdout.txt')))+1;tag=f'{i:03d}'
cmd=[sys.executable,'-u','-X','utf8',str(root/'modules/needs/experiments/train_five_brand_bert_chunked.py')]
if run.exists():cmd.append('--resume')
start=time.perf_counter()
with (logs/(tag+'.stdout.txt')).open('x',encoding='utf-8') as stdout,(logs/(tag+'.stderr.txt')).open('x',encoding='utf-8') as stderr:
 p=subprocess.run(cmd,cwd=root,stdout=stdout,stderr=stderr)
(logs/(tag+'.execution.json')).write_text(json.dumps({'command':cmd,'returncode':p.returncode,'seconds':time.perf_counter()-start},indent=2),encoding='utf-8')
print((logs/(tag+'.stdout.txt')).read_text(encoding='utf-8')[-4500:],flush=True)
if p.returncode:print((logs/(tag+'.stderr.txt')).read_text(encoding='utf-8')[-4000:])
assert p.returncode==0
