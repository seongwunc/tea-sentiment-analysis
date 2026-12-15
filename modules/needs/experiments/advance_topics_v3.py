"""Archive bounded topic commands, stderr, stdout and return code."""
import argparse,json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3];logs=root/'modules/needs/experiments/setup_logs_topics_v3/executions';logs.mkdir(parents=True,exist_ok=True)
a=argparse.ArgumentParser();a.add_argument('action',choices=['init','embed','trial']);a.add_argument('--id');args=a.parse_args()
cmd=[sys.executable,'-u','-X','utf8',str(root/'modules/needs/experiments/run_topics_v3.py'),args.action]
if args.id:cmd+=['--id',args.id]
i=len(list(logs.glob('*.stdout.txt')))+1;tag=f'{i:03d}_{args.action}'+('_'+args.id if args.id else '');start=time.perf_counter()
with (logs/(tag+'.stdout.txt')).open('x',encoding='utf-8') as out,(logs/(tag+'.stderr.txt')).open('x',encoding='utf-8') as err:r=subprocess.run(cmd,cwd=root,stdout=out,stderr=err)
(logs/(tag+'.execution.json')).write_text(json.dumps({'command':cmd,'returncode':r.returncode,'seconds':time.perf_counter()-start},ensure_ascii=False,indent=2),encoding='utf-8')
print((logs/(tag+'.stdout.txt')).read_text(encoding='utf-8')[-8000:],flush=True)
if r.returncode:print((logs/(tag+'.stderr.txt')).read_text(encoding='utf-8')[-5000:])
assert r.returncode==0
