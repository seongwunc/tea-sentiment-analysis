"""Read-only deployment timing; saved model predictions must match frozen records."""
import argparse,json,time,statistics,sys,os
from pathlib import Path
os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8';os.environ['HF_HUB_OFFLINE']='1'
from prepare_annotation import ROOT,read_csv
RUN=ROOT/'modules/needs/experiments/runs/20261213_five_brand_qwen_v1'
DATA=ROOT/'modules/needs/experiments/runs/20261212_five_brand_data_v2'
BASE=ROOT/'modules/needs/experiments/runs/20261212_five_brand_baselines_v2'
BERT=ROOT/'modules/needs/experiments/runs/20261212_five_brand_bert_v4'

def main():
    ap=argparse.ArgumentParser();ap.add_argument('model',choices=['rules','tfidf','bert']);a=ap.parse_args()
    dest=RUN/f'deployment_{a.model}.json';assert not dest.exists()
    rows=read_csv(DATA/'data/dev.csv');texts=[r['sentence_text'] for r in rows]
    started=time.perf_counter();weight_bytes=0;gpu=0
    if a.model=='rules':
        from needs_rule_baseline import predict
        source=BASE/'rules_v1/dev_predictions.csv'
        infer=lambda:[predict(t)['prediction'] for t in texts]
    elif a.model=='tfidf':
        import joblib
        p=BASE/'tfidf_lr/model.joblib';model=joblib.load(p);weight_bytes=p.stat().st_size
        source=BASE/'tfidf_lr/dev_predictions.csv'
        infer=lambda:[str(x) for x in model.predict(texts)]
    else:
        import torch
        from transformers import AutoTokenizer,BertForSequenceClassification
        from train_five_brand_bert_chunked import setup_seed,Encoded,Collate
        from torch.utils.data import DataLoader
        setup_seed(42);torch.set_num_threads(4)
        cp=BERT/'seed_42/best_checkpoint';tok=AutoTokenizer.from_pretrained(cp,local_files_only=True)
        model=BertForSequenceClassification.from_pretrained(cp,local_files_only=True,attn_implementation='eager').to('cuda').eval()
        torch.cuda.synchronize();source=BERT/'dev_predictions.csv';weight_bytes=(cp/'model.safetensors').stat().st_size
        def infer():
            data=Encoded(rows,tok,512);loader=DataLoader(data,batch_size=4,shuffle=False,num_workers=0,collate_fn=Collate(tok))
            result=[]
            with torch.inference_mode():
                for inputs,_ in loader:
                    logits=model(**{k:v.to('cuda') for k,v in inputs.items()}).logits
                    probs=torch.softmax(logits.float(),dim=-1)[:,1].cpu().tolist();result+=['1' if p>=.5 else '0' for p in probs]
            torch.cuda.synchronize();return result
    load=time.perf_counter()-started
    expected=[r['prediction'] for r in read_csv(source)]
    warm=infer();assert warm==expected
    if a.model=='bert':torch.cuda.reset_peak_memory_stats()
    timings=[]
    for _ in range(3):
        start=time.perf_counter();got=infer();timings.append(time.perf_counter()-start);assert got==expected
    if a.model=='bert':gpu=torch.cuda.max_memory_allocated()
    result={'model':a.model,'n':204,'device':'cuda FP32 batch4' if a.model=='bert' else 'CPU','load_including_method_imports_seconds':load,'warmup_full_dev_runs':1,'measured_repetitions':3,'inference_including_text_preprocessing_seconds':timings,'median_seconds':statistics.median(timings),'median_ms_per_sentence':statistics.median(timings)/204*1000,'model_artifact_bytes':weight_bytes,'peak_gpu_allocated_bytes':gpu,'predictions_match_frozen_all_repetitions':True,'new_training_or_selection':False,'independent_test_opened':False,'note':'Baseline repeated warm measurements; Qwen primary is once-per-row sequential generation with first-call overhead. Approximate hardware feasibility, not controlled cross-device throughput ranking; timing excludes metrics/CSV serialization.'}
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
