"""Run bounded BERT epochs with persisted stdout/stderr and exit codes."""
import argparse,json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3];run=root/'modules/needs/experiments/runs/20261212_five_brand_bert_v2'
logs=root/'modules/needs/experiments/setup_logs_five_brand_bert';logs.mkdir(exist_ok=True)
a=argparse.ArgumentParser();a.add_argument('--epochs',type=int,default=1);args=a.parse_args()
cmd=[sys.executable,'-X','utf8',str(root/'modules/needs/experiments/train_five_brand_bert.py'),'--max-new-epochs',str(args.epochs)]
if run.exists():cmd.append('--resume')
i=len(list(logs.glob('*.execution.json')))+1;tag=f'{i:03d}_train';start=time.perf_counter()
with (logs/(tag+'.stdout.txt')).open('x',encoding='utf-8') as stdout,(logs/(tag+'.stderr.txt')).open('x',encoding='utf-8') as stderr:
 p=subprocess.run(cmd,cwd=root,stdout=stdout,stderr=stderr)
(logs/(tag+'.execution.json')).write_text(json.dumps({'command':cmd,'returncode':p.returncode,'seconds':time.perf_counter()-start},ensure_ascii=False,indent=2),encoding='utf-8')
print((logs/(tag+'.stdout.txt')).read_text(encoding='utf-8')[-6000:],flush=True)
if p.returncode:print((logs/(tag+'.stderr.txt')).read_text(encoding='utf-8')[-4000:])
assert p.returncode==0
