"""Download pinned public Qwen assets with range validation and resumable chunks.
Only HTTP model GETs; no review text, labels or credentials leave the machine.
"""
import argparse,concurrent.futures,hashlib,json,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'modules/needs/experiments/pretrained/Qwen2.5-1.5B-Instruct'

def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  while b:=f.read(4*1024*1024):h.update(b)
 return h.hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--chunks',type=int,default=8);a=ap.parse_args();OUT.mkdir(parents=True,exist_ok=True)
 meta=OUT/'source_metadata.json'
 if not meta.exists():
  with urllib.request.urlopen('https://huggingface.co/api/models/Qwen/Qwen2.5-1.5B-Instruct?blobs=true',timeout=30) as f:d=json.load(f)
  dump(meta,d)
 else:d=json.loads(meta.read_text(encoding='utf-8'))
 revision=d['sha'];siblings={s['rfilename']:s for s in d['siblings']}
 for name in ['config.json','generation_config.json','tokenizer.json','tokenizer_config.json','vocab.json','merges.txt','README.md','LICENSE']:
  if (OUT/name).exists():continue
  if name not in siblings:raise ValueError('Required model/license file missing: '+name)
  with urllib.request.urlopen(f'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/resolve/{revision}/{name}',timeout=30) as f:b=f.read()
  (OUT/name).write_bytes(b);print('saved',name,len(b),flush=True)
 name='model.safetensors';info=siblings[name];size=info['size'];expected=info['lfs']['sha256'];chunk=16*1024*1024;n=(size+chunk-1)//chunk
 parts=OUT/'download_parts';parts.mkdir(exist_ok=True)
 dump(OUT/'download_manifest.json',{'model_id':d['id'],'revision':revision,'file':name,'size':size,'official_lfs_sha256':expected,'chunk_bytes':chunk,'total_chunks':n})
 dest=OUT/name
 if dest.exists():
  assert dest.stat().st_size==size and sha(dest)==expected
 else:
  def get(i):
   p=parts/f'{i:04d}.part';lo=i*chunk;hi=min(size,lo+chunk)-1
   for attempt in range(3):
    offset=p.stat().st_size if p.exists() else 0
    if offset==hi-lo+1:return i
    assert 0<=offset<=hi-lo+1
    start=lo+offset
    url=f'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/resolve/{revision}/{name}?download=true&range_start={start}&range_end={hi}'
    req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{hi}'})
    try:
     with urllib.request.urlopen(req,timeout=25) as f:
      assert f.status==206 and f.headers.get('Content-Range')==f'bytes {start}-{hi}/{size}',(f.status,f.headers.get('Content-Range'))
      with p.open('ab') as target:
       while b:=f.read(1024*1024):target.write(b)
     assert p.stat().st_size==hi-lo+1;return i
    except Exception:
     if attempt==2:raise
  pending=[i for i in range(n) if not (parts/f'{i:04d}.part').exists() or (parts/f'{i:04d}.part').stat().st_size!=min(chunk,size-i*chunk)]
  with concurrent.futures.ThreadPoolExecutor(max_workers=min(16,a.chunks)) as pool:
   for i in pool.map(get,pending[:a.chunks]):print('chunk_complete',i,flush=True)
  complete=sum((parts/f'{i:04d}.part').exists() and (parts/f'{i:04d}.part').stat().st_size==min(chunk,size-i*chunk) for i in range(n))
  print('download_chunks',complete,'/',n,flush=True)
  if complete<n:return
  staging=OUT/'model.pending.safetensors'
  with staging.open('wb') as target:
   for i in range(n):
    with (parts/f'{i:04d}.part').open('rb') as f:
     while b:=f.read(4*1024*1024):target.write(b)
  assert sha(staging)==expected;staging.replace(dest)
 manifest={p.name:sha(p) for p in OUT.iterdir() if p.is_file() and p.name!='sha256.json'};dump(OUT/'sha256.json',manifest)
 print('QWEN_SOURCE_COMPLETE',revision,'official_sha256_verified',expected,flush=True)
if __name__=='__main__':main()