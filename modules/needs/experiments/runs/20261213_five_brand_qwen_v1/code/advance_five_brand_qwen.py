"""Log bounded local LLM invocations including infrastructure failures."""
import argparse,json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3];logs=root/'modules/needs/experiments/setup_logs_five_brand_qwen';logs.mkdir(exist_ok=True)
ap=argparse.ArgumentParser();ap.add_argument('action',choices=['init','infer','finalize','verify']);ap.add_argument('--count',type=int,default=10);a=ap.parse_args()
command=[sys.executable,'-X','utf8',str(root/'modules/needs/experiments'/('verify_five_brand_qwen.py' if a.action=='verify' else 'run_five_brand_qwen.py'))]
if a.action!='verify':command.append(a.action)
if a.action=='infer':command.extend(['--count',str(a.count)])
index=len(list(logs.glob('*.execution.json')))+1;start=time.perf_counter()
with (logs/f'{index:03d}_{a.action}.stdout.txt').open('x',encoding='utf-8') as stdout,(logs/f'{index:03d}_{a.action}.stderr.txt').open('x',encoding='utf-8') as stderr:
 p=subprocess.run(command,cwd=root,stdout=stdout,stderr=stderr)
record={'command':command,'action':a.action,'returncode':p.returncode,'seconds':time.perf_counter()-start,'stdout':f'logs/{index:03d}_{a.action}.stdout.txt','stderr':f'logs/{index:03d}_{a.action}.stderr.txt'}
(logs/f'{index:03d}_{a.action}.execution.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
print((logs/f'{index:03d}_{a.action}.stdout.txt').read_text(encoding='utf-8')[-6500:],flush=True)
if p.returncode:print((logs/f'{index:03d}_{a.action}.stderr.txt').read_text(encoding='utf-8')[-3500:],flush=True)
assert p.returncode==0