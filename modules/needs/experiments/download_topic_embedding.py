"""Download public multilingual sentence embedding source only; no corpus upload."""
import argparse,concurrent.futures,json,urllib.request,hashlib,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'modules/needs/experiments/pretrained/paraphrase-multilingual-MiniLM-L12-v2'
MODEL='sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
def dump(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  while b:=f.read(4*1024*1024):h.update(b)
 return h.hexdigest()
def main():
 a=argparse.ArgumentParser();a.add_argument('--chunks',type=int,default=16);args=a.parse_args();OUT.mkdir(parents=True,exist_ok=True)
 if not (OUT/'source_metadata.json').exists():
  with urllib.request.urlopen(f'https://huggingface.co/api/models/{MODEL}?blobs=true',timeout=20) as f:d=json.load(f)
  dump(OUT/'source_metadata.json',d)
 else:d=json.loads((OUT/'source_metadata.json').read_text(encoding='utf-8'))
 rev=d['sha'];files={x['rfilename']:x for x in d['siblings']}
 for name in ['config.json','config_sentence_transformers.json','modules.json','sentence_bert_config.json','special_tokens_map.json','tokenizer.json','tokenizer_config.json','unigram.json','vocab.txt','1_Pooling/config.json','README.md']:
  if name not in files or (OUT/name).exists():continue
  with urllib.request.urlopen(f'https://huggingface.co/{MODEL}/resolve/{rev}/{name}',timeout=20) as f:content=f.read()
  (OUT/name).parent.mkdir(parents=True,exist_ok=True);(OUT/name).write_bytes(content);print('saved',name,len(content),flush=True)
 name='model.safetensors' if 'model.safetensors' in files else 'pytorch_model.bin';info=files[name];size=info['size'];expected=info['lfs']['sha256'];chunk=16*1024*1024;n=(size+chunk-1)//chunk;parts=OUT/'download_parts';parts.mkdir(exist_ok=True)
 dump(OUT/'download_manifest.json',{'model_id':MODEL,'revision':rev,'file':name,'bytes':size,'official_lfs_sha256':expected,'chunk_bytes':chunk})
 if not (OUT/name).exists():
  def get(i):
   p=parts/f'{i:04d}.part';lo=i*chunk;hi=min(size,lo+chunk)-1
   if p.exists() and p.stat().st_size==hi-lo+1:return i
   url=f'https://huggingface.co/{MODEL}/resolve/{rev}/{name}?download=true&start={lo}&end={hi}'
   req=urllib.request.Request(url,headers={'Range':f'bytes={lo}-{hi}'})
   with urllib.request.urlopen(req,timeout=20) as f:
    assert f.status==206 and f.headers.get('Content-Range')==f'bytes {lo}-{hi}/{size}'
    with p.open('wb') as out:
     while b:=f.read(1024*1024):out.write(b)
   assert p.stat().st_size==hi-lo+1;return i
  pending=[i for i in range(n) if not (parts/f'{i:04d}.part').exists() or (parts/f'{i:04d}.part').stat().st_size!=min(chunk,size-i*chunk)]
  with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
   for i in pool.map(get,pending[:args.chunks]):print('chunk',i,flush=True)
  complete=sum((parts/f'{i:04d}.part').exists() and (parts/f'{i:04d}.part').stat().st_size==min(chunk,size-i*chunk) for i in range(n));print('complete',complete,'of',n,flush=True)
  if complete<n:return
  tmp=OUT/(name+'.pending')
  with tmp.open('wb') as out:
   for i in range(n):out.write((parts/f'{i:04d}.part').read_bytes())
  assert sha(tmp)==expected;tmp.replace(OUT/name)
 assert sha(OUT/name)==expected
 dump(OUT/'sha256.json',{str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and 'download_parts' not in p.parts and p.name!='sha256.json'})
 print('SOURCE_COMPLETE',rev,expected,flush=True)
if __name__=='__main__':main()
