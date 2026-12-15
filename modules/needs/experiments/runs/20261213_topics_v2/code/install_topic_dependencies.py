"""Install topic-only dependencies without uninstalling any shared package."""
import json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[3];logs=root/'modules/needs/experiments/setup_logs_topics'
assert Path(sys.prefix).name=='.venv-topics'
# Explicit no-deps avoids changing the shared frozen torch/transformers/numpy files.
packages=['bertopic==0.17.4','sentence-transformers==3.4.1','scikit-learn==1.10.0','scipy==1.18.1','pandas==3.1.2','plotly==7.2.0','umap-learn==0.6.0','hdbscan==0.8.44','numba==0.68.1','llvmlite==0.50.0','pynndescent==0.8.0','joblib==1.6.0','cloudpickle==3.1.3','threadpoolctl==3.8.0','narwhals==2.31.0','python-dateutil==4.0.0','six==1.17.0','tzdata==2026.6','matplotlib==3.11.2','contourpy==1.4.0','cycler==0.12.1','fonttools==4.69.1','kiwisolver==1.5.1','pillow==13.0.0','pyparsing==3.3.3','psutil==7.2.2','jieba==0.42.1']
cmd=[sys.executable,'-m','pip','install','--no-deps','--progress-bar','off','--retries','1','--timeout','15',*packages]
i=len(list(logs.glob('install_*.stdout.txt')))+1;start=time.perf_counter()
with (logs/f'install_{i}.stdout.txt').open('x',encoding='utf-8') as out,(logs/f'install_{i}.stderr.txt').open('x',encoding='utf-8') as err:r=subprocess.run(cmd,stdout=out,stderr=err)
(logs/f'install_{i}.execution.json').write_text(json.dumps({'command':cmd,'returncode':r.returncode,'seconds':time.perf_counter()-start},indent=2),encoding='utf-8')
print((logs/f'install_{i}.stdout.txt').read_text(encoding='utf-8')[-4000:]);print((logs/f'install_{i}.stderr.txt').read_text(encoding='utf-8')[-2000:]);assert r.returncode==0
