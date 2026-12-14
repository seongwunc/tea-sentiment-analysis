"""Install the verified official torch wheel in the separate interpreter only."""
import hashlib,json,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[3];downloads=root/'modules/needs/experiments/setup_downloads_bert';logs=root/'modules/needs/experiments/setup_logs_bert'
d=json.loads((downloads/'torch_download.json').read_text(encoding='utf-8'));wheel=downloads/d['wheel']
assert (downloads/'VERIFIED.txt').read_text(encoding='ascii')==d['official_sha256']
h=hashlib.sha256()
with wheel.open('rb') as f:
 while block:=f.read(4*1024*1024):h.update(block)
assert h.hexdigest()==d['official_sha256']
command=[sys.executable,'-m','pip','install','--only-binary=:all:',str(wheel),'--progress-bar','off','--retries','1','--timeout','30']
with (logs/'torch_verified_install.stdout.txt').open('w',encoding='utf-8') as stdout,(logs/'torch_verified_install.stderr.txt').open('w',encoding='utf-8') as stderr:
 p=subprocess.run(command,stdout=stdout,stderr=stderr)
(logs/'torch_verified_install.execution.json').write_text(json.dumps({'command':command,'returncode':p.returncode,'official_wheel_sha256':h.hexdigest()},indent=2),encoding='utf-8')
assert p.returncode==0
print('VERIFIED_TORCH_INSTALLED',flush=True)