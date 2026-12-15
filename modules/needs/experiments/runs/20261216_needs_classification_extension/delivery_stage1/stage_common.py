"""Stage1 paths and IO; never writes outside delivery_stage1."""
import os,sys,pathlib,json,csv,hashlib
STAGE=pathlib.Path(__file__).resolve().parent
EXPERIMENT=STAGE.parent
ROOT=EXPERIMENT.parents[4]
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',TOKENIZERS_PARALLELISM='false',MPLCONFIGDIR=str(STAGE/'runtime_cache/matplotlib'),NUMBA_CACHE_DIR=str(STAGE/'runtime_cache/numba'))
def read(p):
 with pathlib.Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def dump(p,obj):
 p=pathlib.Path(p);assert p.resolve().is_relative_to(STAGE);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8') as f:json.dump(obj,f,ensure_ascii=False,indent=2)
def write(p,rows):
 p=pathlib.Path(p);assert p.resolve().is_relative_to(STAGE);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]) if rows else ['empty']);w.writeheader();w.writerows(rows)
def sha(p):
 h=hashlib.sha256()
 with pathlib.Path(p).open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()
def block_private(path):
 p=pathlib.Path(path).resolve()
 if any(x.casefold()=='.local-test' for x in p.parts):raise ValueError('Private frozen test directory is not an input source for this delivery')
 return p
