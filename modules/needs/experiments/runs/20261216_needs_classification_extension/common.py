"""Shared experiment-only helpers. No writes to frozen sources."""
import os
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1')
import sys,pathlib,json,numpy as np
from audit import RUN,ROOT,LABELS,read,write,dump,norm
BASE=ROOT/'modules/needs/experiments'; OLD=BASE/'runs'; EMBED_PATH=BASE/'pretrained/paraphrase-multilingual-MiniLM-L12-v2'
def embed(texts,device=None):
 import torch
 from sentence_transformers import SentenceTransformer
 torch.set_num_threads(4);torch.manual_seed(42)
 model=SentenceTransformer(str(EMBED_PATH),device=device or ('cuda' if torch.cuda.is_available() else 'cpu'),local_files_only=True)
 chunks=[];owners=[];weights=[];limit=model.max_seq_length
 for i,text in enumerate(texts):
  enc=model.tokenizer(text,add_special_tokens=False,return_offsets_mapping=True,truncation=False);offs=enc['offset_mapping'];step=limit-4
  parts=[text] if len(offs)+2<=limit else [text[offs[j][0]:offs[min(j+step,len(offs))-1][1]] for j in range(0,len(offs),step)]
  for p in parts:chunks.append(p);owners.append(i);weights.append(max(1,len(model.tokenizer(p,add_special_tokens=True)['input_ids'])-2))
 vs=model.encode(chunks,batch_size=16,show_progress_bar=False,convert_to_numpy=True,normalize_embeddings=True)
 result=np.zeros((len(texts),vs.shape[1]),dtype=np.float32)
 for v,i,w in zip(vs,owners,weights):result[i]+=v*w
 result/=np.maximum(np.linalg.norm(result,axis=1,keepdims=True),1e-12)
 del model
 if torch.cuda.is_available():torch.cuda.empty_cache()
 return result

def clean_topic(text):
 import re,unicodedata
 text=unicodedata.normalize('NFKC',text);text=re.sub(r'\[[^\[\]\n]{1,35}R\]',' ',text);text=re.sub(r'https?://\S+|#[^#\n]{1,70}#|@[\w\u4e00-\u9fff]+',' ',text)
 return re.sub(r'\s+',' ',text).strip()
def topic_tokens(text):
 import jieba,re
 tok=jieba.Tokenizer();tok.initialize()
 for b in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']:tok.add_word(b,freq=100000)
 stops=set((OLD/'20261213_topics_v3/data/stopwords.txt').read_text(encoding='utf-8').splitlines())
 return ' '.join(w for w in tok.lcut(clean_topic(text),HMM=False) if len(w)>=2 and re.fullmatch(r'[\u4e00-\u9fff]+',w) and w not in stops)

def topic_candidates(sim,refs,k=3):
 best={}
 for j in np.argsort(sim)[::-1]:
  label=refs[j]['label']
  if label not in best:best[label]={'label':label,'score':float(sim[j]),'reference_id':refs[j]['uid'],'doc_id':refs[j]['doc_id'],'reference_text':refs[j]['text']}
  if len(best)>=k:break
 return list(best.values())
