"""Capture bounded experiment commands; no overwriting logs."""
import argparse,json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3]
logs=root/'modules/needs/experiments/runs/20261212_five_brand_baselines_v2/logs'
a=argparse.ArgumentParser();a.add_argument('action',choices=['trial','finalize','verify']);a.add_argument('--count',type=int,default=3);args=a.parse_args()
script='verify_five_brand_baselines.py' if args.action=='verify' else 'run_five_brand_baselines.py'
cmd=[sys.executable,'-X','utf8',str(root/'modules/needs/experiments'/script)]
if args.action!='verify':cmd.append(args.action)
if args.action=='trial':cmd+=['--count',str(args.count)]
i=len(list(logs.glob('*.execution.json')))+1;tag=f'{i:03d}_{args.action}';start=time.perf_counter()
with (logs/(tag+'.stdout.txt')).open('x',encoding='utf-8') as stdout,(logs/(tag+'.stderr.txt')).open('x',encoding='utf-8') as stderr:
 p=subprocess.run(cmd,cwd=root,stdout=stdout,stderr=stderr)
(logs/(tag+'.execution.json')).write_text(json.dumps({'command':cmd,'returncode':p.returncode,'seconds':time.perf_counter()-start},ensure_ascii=False,indent=2),encoding='utf-8')
print((logs/(tag+'.stdout.txt')).read_text(encoding='utf-8'))
if p.returncode:print((logs/(tag+'.stderr.txt')).read_text(encoding='utf-8'))
assert p.returncode==0
