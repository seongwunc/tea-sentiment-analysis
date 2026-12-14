"""Resumable, range-validated download of the exact official CUDA torch wheel."""
import concurrent.futures,hashlib,json,re,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[3];out=root/'modules/needs/experiments/setup_downloads_bert';out.mkdir(exist_ok=True)
manifest=out/'torch_download.json'
if not manifest.exists():
 with urllib.request.urlopen('https://download.pytorch.org/whl/cu128/torch/',timeout=30) as f:html=f.read().decode()
 links=re.findall(r'href="([^"]+)"',html)
 link=next(x for x in links if 'torch-2.11.0%2Bcu128-cp314-cp314-win_amd64.whl#' in x)
 url,fragment=link.split('#');digest=fragment.split('sha256=')[1]
 if url.startswith('/'):url='https://download.pytorch.org'+url
 request=urllib.request.Request(url,headers={'Range':'bytes=0-0'})
 with urllib.request.urlopen(request,timeout=30) as f:
  cr=f.headers.get('Content-Range');assert cr and f.status==206,(f.status,cr)
  size=int(cr.split('/')[-1]);assert len(f.read())==1
 data={'url':url,'official_sha256':digest,'size':size,'chunk_size':32*1024*1024,'wheel':'torch-2.11.0+cu128-cp314-cp314-win_amd64.whl'}
 manifest.write_text(json.dumps(data,indent=2),encoding='utf-8')
d=json.loads(manifest.read_text(encoding='utf-8'));chunks=(d['size']+d['chunk_size']-1)//d['chunk_size']
def download(i):
 lo=i*d['chunk_size'];hi=min(d['size'],lo+d['chunk_size'])-1;p=out/f'chunk_{i:03d}'
 expected=hi-lo+1
 if p.exists() and p.stat().st_size==expected:return
 for attempt in range(3):
  try:
   resume=lo+(p.stat().st_size if p.exists() else 0)
   request=urllib.request.Request(d['url'],headers={'Range':f'bytes={resume}-{hi}'})
   with urllib.request.urlopen(request,timeout=30) as f:
    assert f.status==206 and f.headers['Content-Range']==f'bytes {resume}-{hi}/{d["size"]}'
    with p.open('ab') as target:
     while block:=f.read(1024*1024):target.write(block)
   assert p.stat().st_size==expected
   return i
  except Exception:
   if attempt==2:raise
pending=[i for i in range(chunks) if not (out/f'chunk_{i:03d}').exists() or (out/f'chunk_{i:03d}').stat().st_size!=min(d['chunk_size'],d['size']-i*d['chunk_size'])]
with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
 for i in pool.map(download,pending[:24]):print('chunk_complete',i,flush=True)
complete=sum((out/f'chunk_{i:03d}').exists() and (out/f'chunk_{i:03d}').stat().st_size==min(d['chunk_size'],d['size']-i*d['chunk_size']) for i in range(chunks))
print('chunks',complete,'/',chunks,flush=True)
if complete==chunks:
 wheel=out/d['wheel'];h=hashlib.sha256()
 if not wheel.exists():
  with wheel.open('wb') as target:
   for i in range(chunks):
    with (out/f'chunk_{i:03d}').open('rb') as part:
     while block:=part.read(4*1024*1024):target.write(block);h.update(block)
 else:
  with wheel.open('rb') as f:
   while block:=f.read(4*1024*1024):h.update(block)
 assert h.hexdigest()==d['official_sha256'],h.hexdigest()
 (out/'VERIFIED.txt').write_text(h.hexdigest(),encoding='ascii');print('VERIFIED_OFFICIAL_WHEEL',flush=True)