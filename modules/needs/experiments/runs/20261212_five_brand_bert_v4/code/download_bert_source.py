"""Fetch only fixed BERT source assets; write no credentials or test data."""
import hashlib,json,time,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[3]
out=root/'modules/needs/experiments/pretrained/bert-base-chinese'
out.mkdir(parents=True,exist_ok=True)
api='https://huggingface.co/api/models/google-bert/bert-base-chinese'
with urllib.request.urlopen(api,timeout=60) as f:metadata=json.load(f)
revision=metadata['sha']
meta=out/'source_metadata.json'
if meta.exists():
 previous=json.loads(meta.read_text(encoding='utf-8'))
 assert previous['sha']==revision,'Existing download revision differs; use new directory'
else:meta.write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
files=['config.json','vocab.txt','tokenizer.json','tokenizer_config.json','model.safetensors','README.md']
for name in files:
 dest=out/name
 if dest.exists():continue
 url=f'https://huggingface.co/google-bert/bert-base-chinese/resolve/{revision}/{name}'
 print('download',name,revision,flush=True)
 part=out/(name+'.part')
 for attempt in range(3):
  try:
   with urllib.request.urlopen(url,timeout=90) as response,part.open('wb') as target:
    total=0
    while block:=response.read(4*1024*1024):target.write(block);total+=len(block)
   part.replace(dest);print('saved',name,total,flush=True);break
  except Exception:
   if attempt==2:raise
manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file() and p.name!='sha256.json'}
(out/'sha256.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print('DOWNLOAD_COMPLETE',revision,flush=True)