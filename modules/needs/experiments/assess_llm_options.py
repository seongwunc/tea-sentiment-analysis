"""Archive public provider documentation for options assessment, never call inference APIs."""
import hashlib,json,urllib.request
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[3];out=root/'modules/needs/experiments/llm_options_20261212';out.mkdir(exist_ok=True)
records=[]
for name,url in [('deepseek_pricing','https://api-docs.deepseek.com/quick_start/pricing'),('deepseek_privacy','https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html')]:
 try:
  with urllib.request.urlopen(url,timeout=15) as f:content=f.read();status=f.status
  (out/(name+'.html')).write_bytes(content)
  records.append({'name':name,'url':url,'retrieved_at':datetime.now().isoformat(),'status':status,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest(),'request':'public documentation GET, no API inference, no comments/labels/keys'})
 except Exception as e:records.append({'name':name,'url':url,'retrieved_at':datetime.now().isoformat(),'error':f'{type(e).__name__}: {e}'})
(out/'sources.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(records,ensure_ascii=False,indent=2))