"""Five-brand BERT experiment: frozen v2 inputs, train-only gradients, sealed test.
Run: .venv-bert/Scripts/python.exe -X utf8 modules/needs/experiments/train_five_brand_bert_chunked.py
"""
import os
os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
import argparse,collections,csv,gc,hashlib,json,math,platform,random,shutil,subprocess,sys,time
from datetime import datetime
from pathlib import Path
import numpy as np
import torch
import transformers
from torch.utils.data import Dataset,DataLoader
from transformers import AutoTokenizer,BertForSequenceClassification,get_linear_schedule_with_warmup
from prepare_annotation import ROOT,read_csv,write_csv,sha
from evaluate_rules import metrics


def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def verify_manifest(folder,name='final_artifact_sha256.json'):
    saved=json.loads((folder/name).read_text(encoding='utf-8'))
    for rel,digest in saved.items():assert sha(folder/rel)==digest,(str(folder),rel)
    return saved


class Encoded(Dataset):
    def __init__(self,rows,tokenizer,max_length):
        self.rows=rows
        self.enc=tokenizer([r['sentence_text'] for r in rows],truncation=True,max_length=max_length,padding=False)
    def __len__(self):return len(self.rows)
    def __getitem__(self,i):return {k:v[i] for k,v in self.enc.items()},int(self.rows[i]['has_need_gold'])


class Collate:
    def __init__(self,tokenizer):self.tokenizer=tokenizer
    def __call__(self,batch):
        inputs=self.tokenizer.pad([x[0] for x in batch],padding=True,pad_to_multiple_of=8,return_tensors='pt')
        return inputs,torch.tensor([x[1] for x in batch],dtype=torch.long)


def setup_seed(seed):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark=False;torch.backends.cudnn.deterministic=True
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False


def evaluate(model,dataset,tokenizer,device,batch_size=4):
    model.eval();loader=DataLoader(dataset,batch_size=batch_size,shuffle=False,num_workers=0,collate_fn=Collate(tokenizer))
    rows=[];loss_sum=0.
    with torch.inference_mode():
        for inputs,labels in loader:
            inputs={k:v.to(device) for k,v in inputs.items()};labels=labels.to(device)
            # Evaluation is FP32, no active dropout. Replayed checkpoints use identical mode.
            logits=model(**inputs).logits
            loss_sum+=torch.nn.functional.cross_entropy(logits,labels,reduction='sum').item()
            probability=torch.softmax(logits.float(),dim=-1)[:,1].cpu().tolist()
            for p in probability:
                r=dict(dataset.rows[len(rows)]);r['probability_need']=p;r['prediction']='1' if p>=.5 else '0'
                r['error_type']='FP' if r['has_need_gold']=='0' and r['prediction']=='1' else 'FN' if r['has_need_gold']=='1' and r['prediction']=='0' else ''
                rows.append(r)
    result=metrics([r['has_need_gold'] for r in rows],[r['prediction'] for r in rows]);result['loss']=loss_sum/len(rows)
    return result,rows


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',default='modules/needs/experiments/runs/20261212_five_brand_bert_v4');parser.add_argument('--resume',action='store_true');parser.add_argument('--max-new-epochs',type=int,default=2);args=parser.parse_args();budget=args.max_new_epochs
    out=(ROOT/args.out).resolve();assert out.is_relative_to(ROOT)
    resuming=out.exists()
    if resuming and not args.resume:raise FileExistsError('Explicit --resume required for existing run')
    if resuming:
        assert sha(Path(__file__))==sha(out/'code'/Path(__file__).name),'Resume code must match snapshot'
        assert not (out/'execution.json').exists(),'Completed experiment is immutable'
    old=ROOT/'modules/needs/experiments/runs/20261212_five_brand_data_v2';tfidf=ROOT/'modules/needs/experiments/runs/20261212_five_brand_baselines_v2'
    frozen={'rules_and_data':verify_manifest(old),'tfidf':verify_manifest(tfidf)}
    train=read_csv(old/'data/train.csv');dev=read_csv(old/'data/dev.csv')
    assert len(train)==601 and len(dev)==204
    for key in ['sentence_id','doc_id','note_id','experiment_group_id']:
        assert not {r[key] for r in train if r[key]}&{r[key] for r in dev if r[key]}
    rules=read_csv(tfidf/'rules_v1/dev_predictions.csv');tfpred=read_csv(tfidf/'tfidf_lr/dev_predictions.csv')
    expected=[(r['sentence_id'],r['has_need_gold'],r['sentence_text']) for r in dev]
    for rs in [rules,tfpred]:assert [(r['sentence_id'],r['has_need_gold'],r['sentence_text']) for r in rs]==expected
    reserved={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
    assert not reserved&{r['group_id'] for r in train+dev}
    source=ROOT/'modules/needs/experiments/pretrained/bert-base-chinese';source_hashes=verify_manifest(source,'sha256.json')
    source_meta=json.loads((source/'source_metadata.json').read_text(encoding='utf-8'))
    assert torch.cuda.is_available(),'CUDA must be actually usable; no silent CPU fallback'
    device=torch.device('cuda');torch.set_num_threads(4)
    x=torch.randn(64,64,device=device,requires_grad=True);(x@x.T).sum().backward();torch.cuda.synchronize();assert x.grad.isfinite().all()
    del x;torch.cuda.empty_cache()
    out.mkdir(parents=True,exist_ok=True);(out/'code').mkdir(exist_ok=True)
    for name in ['train_five_brand_bert.py','train_bert_resumable.py','train_bert.py','evaluate_rules.py','needs_rule_baseline.py','prepare_annotation.py','download_bert_source.py']:shutil.copy2(Path(__file__).with_name(name),out/'code'/name)
    if not resuming:dump(out/'frozen_inputs_before.json',frozen)
    else:assert json.loads((out/'frozen_inputs_before.json').read_text(encoding='utf-8'))==frozen
    protocol={'frozen_at':datetime.now().isoformat(),'task':'sentence-level has_need binary classification; actual pain included',
        'model_id':'google-bert/bert-base-chinese','revision':source_meta['sha'],'source':'https://huggingface.co/google-bert/bert-base-chinese',
        'model_source_files_sha256':source_hashes,'seeds':[42,2026,20261212],'primary_seed':42,
        'seed_policy':'42 is primary chosen before training; other two are stability repeats, never select highest seed',
        'epochs':5,'learning_rate':2e-5,'weight_decay':.01,'adam_betas':[.9,.999],'adam_epsilon':1e-8,
        'micro_batch_size':4,'gradient_accumulation_steps':4,'effective_batch_size':16,'max_length':512,
        'warmup_ratio':.1,'scheduler':'linear warmup then linear decay','gradient_clip':1.,'class_weights':None,
        'loss':'unweighted cross entropy; train only','mixed_precision_training':'fp16 autocast + GradScaler',
        'eval_precision':'fp32','gradient_checkpointing':True,'dropout':'pretrained config, 0.1',
        'threshold':.5,'selection':'per seed: highest dev macro_f1, then positive f1, then accuracy, then earliest epoch',
        'no_dev_gradient':True,'no_train_dev_refit':True,'independent_test_used':False,
        'input_policy':'frozen sentence_text verbatim, standard tokenizer right truncation at 512 including special tokens; report truncations',
        'train_sha256':sha(old/'data/train.csv'),'dev_sha256':sha(old/'data/dev.csv'),
        'n_train':601,'n_dev':204,'label_limitations':'five source brands; single-human AI-assisted labels; previously exposed dev with54 former train rows; giant group retained; not independent gold test',
        'candidate501_used':False,'reviewed_bawang465_used':True,'execution_policy':'atomic optimizer-boundary checkpoints; stored epoch permutation; resume without replay; train and evaluation stages separate',
        'hardware_budget':'3 seeds x 5 epochs; 601 training rows; local GPU, no paid API'}
    if resuming:
        previous=json.loads((out/'protocol.json').read_text(encoding='utf-8'))
        assert {k:v for k,v in protocol.items() if k!='frozen_at'}=={k:v for k,v in previous.items() if k!='frozen_at'}
        protocol=previous
    else:dump(out/'protocol.json',protocol)
    tokenizer=AutoTokenizer.from_pretrained(source,local_files_only=True,use_fast=True)
    tokenizer.truncation_side='right';tokenizer.padding_side='right'
    td=Encoded(train,tokenizer,512);dd=Encoded(dev,tokenizer,512)
    audit=[]
    for split,rs in [('train',train),('dev',dev)]:
        for r in rs:
            length=len(tokenizer(r['sentence_text'],truncation=False)['input_ids'])
            audit.append({'sentence_id':r['sentence_id'],'split':split,'token_length_with_special_tokens':length,'truncated':length>512,'tokens_removed':max(0,length-512)})
    if not resuming:write_csv(out/'tokenization_audit.csv',list(audit[0]),audit)
    config=json.loads((source/'config.json').read_text(encoding='utf-8'));dump(out/'pretrained_config.json',config)
    gpu=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader'],capture_output=True,text=True)
    dump(out/'environment.json',{'python_executable':sys.executable,'python':sys.version,'platform':platform.platform(),'torch':torch.__version__,
        'transformers':transformers.__version__,'numpy':np.__version__,'torch_cuda_build':torch.version.cuda,'cuda_available':True,
        'gpu':gpu.stdout.strip(),'compute_capability':torch.cuda.get_device_capability(0),'cuda_matmul_backward_smoke_test':True,
        'cudnn':torch.backends.cudnn.version(),'isolated':sys.prefix!=sys.base_prefix,'deterministic_algorithms':True,
        'warning':'deterministic settings improve repeatability; exact cross-driver/platform bitwise identity is not guaranteed'})
    freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True);(out/'requirements.lock.txt').write_text(freeze.stdout,encoding='utf-8')
    starts=time.perf_counter();seed_summaries=[]
    for seed in protocol['seeds']:
        folder=out/f'seed_{seed}'
        if (folder/'metrics.json').exists():
            seed_summaries.append(json.loads((folder/'metrics.json').read_text(encoding='utf-8')));continue
        setup_seed(seed);folder.mkdir(exist_ok=True);(folder/'epochs').mkdir(exist_ok=True)
        model,loading=BertForSequenceClassification.from_pretrained(source,local_files_only=True,num_labels=2,
            id2label={0:'no_need',1:'has_need'},label2id={'no_need':0,'has_need':1},output_loading_info=True,attn_implementation='eager')
        assert set(loading['missing_keys'])=={'classifier.weight','classifier.bias'},loading
        dump(folder/'loading_info.json',loading)
        model.to(device);model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
        dump(folder/'model_size.json',{'total_parameters':sum(p.numel() for p in model.parameters()),'trainable_parameters':sum(p.numel() for p in model.parameters() if p.requires_grad)})
        decay=[];no_decay=[]
        for name,p in model.named_parameters():
            (no_decay if name.endswith('bias') or 'LayerNorm.weight' in name else decay).append(p)
        optimizer=torch.optim.AdamW([{'params':decay,'weight_decay':.01},{'params':no_decay,'weight_decay':0.}],lr=2e-5,betas=(.9,.999),eps=1e-8,foreach=False)
        gen=torch.Generator().manual_seed(seed)
        loader=DataLoader(td,batch_size=4,shuffle=True,generator=gen,num_workers=0,collate_fn=Collate(tokenizer))
        steps_per_epoch=math.ceil(len(loader)/4);total_steps=steps_per_epoch*5;warmup=math.ceil(total_steps*.1)
        scheduler=get_linear_schedule_with_warmup(optimizer,num_warmup_steps=warmup,num_training_steps=total_steps)
        scaler=torch.amp.GradScaler('cuda');history=[];best_key=None;best_epoch=None;step=0
        state_path=folder/'last_training_state.pt';start_epoch=1
        resume_batch=0;resume_order=None;resume_loss=0.;resume_elapsed=0.
        if state_path.exists():
            state=torch.load(state_path,map_location='cpu',weights_only=False)
            model.load_state_dict(state['model']);optimizer.load_state_dict(state['optimizer']);scheduler.load_state_dict(state['scheduler']);scaler.load_state_dict(state['scaler'])
            history=state['history'];best_key=tuple(state['best_key']) if state['best_key'] is not None else None;best_epoch=state['best_epoch'];step=state['optimizer_steps']
            start_epoch=state['next_epoch'];resume_batch=state['next_batch'];resume_order=state['order'];resume_loss=state['online_loss'];resume_elapsed=state['epoch_elapsed']
            random.setstate(state['python_rng']);np.random.set_state(state['numpy_rng']);torch.set_rng_state(state['torch_rng']);torch.cuda.set_rng_state_all(state['cuda_rng']);gen.set_state(state['shuffle_generator_state'])
            del state
        def save_state(next_epoch,next_batch,order,online_loss,epoch_elapsed):
            durable={'model':model.state_dict(),'optimizer':optimizer.state_dict(),'scheduler':scheduler.state_dict(),'scaler':scaler.state_dict(),
                'next_epoch':next_epoch,'next_batch':next_batch,'order':order,'online_loss':online_loss,'epoch_elapsed':epoch_elapsed,
                'seed':seed,'optimizer_steps':step,'torch_rng':torch.get_rng_state(),'cuda_rng':torch.cuda.get_rng_state_all(),
                'numpy_rng':np.random.get_state(),'python_rng':random.getstate(),'shuffle_generator_state':gen.get_state(),'protocol':protocol,
                'history':history,'best_key':best_key,'best_epoch':best_epoch}
            staging=folder/'training_state.pending.pt';torch.save(durable,staging);staging.replace(state_path)
        for epoch in range(start_epoch,6):
            segment_start=time.perf_counter();epoch_elapsed=resume_elapsed
            order=resume_order if resume_order is not None else torch.randperm(len(td),generator=gen).tolist()
            assert sorted(order)==list(range(len(td)))
            batches=[order[i:i+4] for i in range(0,len(order),4)]
            # Dedicated iterator generator prevents global dropout RNG consumption on resume.
            loader=DataLoader(td,batch_sampler=batches[resume_batch:],generator=torch.Generator().manual_seed(seed+epoch),num_workers=0,collate_fn=Collate(tokenizer))
            model.train();optimizer.zero_grad(set_to_none=True);online_loss=resume_loss
            for batch_index,(inputs,labels) in enumerate(loader,start=resume_batch):
                inputs={k:v.to(device) for k,v in inputs.items()};labels=labels.to(device)
                group_start=(batch_index//4)*16;denominator=min(16,len(td)-group_start)
                with torch.autocast('cuda',dtype=torch.float16):
                    logits=model(**inputs).logits
                    loss_sum=torch.nn.functional.cross_entropy(logits,labels,reduction='sum')
                    loss=loss_sum/denominator
                assert torch.isfinite(loss),f'nonfinite training loss seed={seed} epoch={epoch}'
                online_loss+=loss_sum.detach().float().item();scaler.scale(loss).backward()
                if (batch_index+1)%4==0 or batch_index+1==len(batches):
                    scaler.unscale_(optimizer);norm=torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
                    scale_before=scaler.get_scale();scaler.step(optimizer);scaler.update()
                    stepped=scaler.get_scale()>=scale_before
                    if stepped:scheduler.step();step+=1
                    optimizer.zero_grad(set_to_none=True)
                    log={'seed':seed,'epoch':epoch,'micro_batch':batch_index+1,'optimizer_steps':step,'optimizer_step_skipped':not stepped,'learning_rate':scheduler.get_last_lr()[0],'scaled_loss':float(loss.detach()),'gradient_norm':float(norm),'amp_scale':scaler.get_scale()}
                    with (folder/'training_steps.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(log)+'\n')
                    next_batch=batch_index+1
                    if next_batch==math.ceil(len(td)/4) or time.perf_counter()-segment_start>=22:
                        epoch_elapsed+=time.perf_counter()-segment_start
                        save_state(epoch,next_batch,order,online_loss,epoch_elapsed)
                        print('TRAIN_SEGMENT_SAVED',seed,epoch,next_batch,flush=True)
                        return

            tm,tp=evaluate(model,td,tokenizer,device);dm,dp=evaluate(model,dd,tokenizer,device)
            record={'seed':seed,'epoch':epoch,'online_training_loss':online_loss/len(td),'train':tm,'dev':dm,'train_dev_f1_gap':tm['f1']-dm['f1'],
                'seconds':epoch_elapsed+time.perf_counter()-segment_start,'optimizer_steps':step,'gpu_max_memory_allocated_bytes':torch.cuda.max_memory_allocated()}
            history.append(record);dump(folder/'history.json',history)
            for split,rs in [('train',tp),('dev',dp)]:write_csv(folder/'epochs'/f'epoch_{epoch}_{split}_predictions.csv',list(rs[0]),rs)
            key=(dm['macro_f1'],dm['f1'],dm['accuracy'],-epoch)
            if best_key is None or key>best_key:
                best_key=key;best_epoch=epoch
                model.save_pretrained(folder/'best_checkpoint',safe_serialization=True);tokenizer.save_pretrained(folder/'best_checkpoint')
            save_state(epoch+1,0,None,0.,0.)
            print(json.dumps({'seed':seed,'epoch':epoch,'train_loss':tm['loss'],'train_f1':tm['f1'],'dev_loss':dm['loss'],'dev_f1':dm['f1'],'dev_macro_f1':dm['macro_f1'],'best_epoch':best_epoch,'seconds':record['seconds']},ensure_ascii=False),flush=True)
            print('EPOCH_EVALUATED_AND_SAVED',seed,epoch,flush=True);return
        del optimizer,scheduler,scaler,model;gc.collect();torch.cuda.empty_cache()
        selected=history[best_epoch-1]
        best=BertForSequenceClassification.from_pretrained(folder/'best_checkpoint',local_files_only=True,attn_implementation='eager').to(device)
        tm,tp=evaluate(best,td,tokenizer,device);dm,dp=evaluate(best,dd,tokenizer,device)
        for split,rs in [('train',tp),('dev',dp)]:
            original=read_csv(folder/'epochs'/f'epoch_{best_epoch}_{split}_predictions.csv')
            assert [r['prediction'] for r in original]==[r['prediction'] for r in rs]
            np.testing.assert_allclose([float(r['probability_need']) for r in original],[r['probability_need'] for r in rs],rtol=0,atol=1e-7)
            write_csv(folder/f'{split}_predictions.csv',list(rs[0]),rs)
        write_csv(folder/'dev_errors.csv',list(dp[0]),[r for r in dp if r['error_type']])
        perbrand={b:metrics([r['has_need_gold'] for r in dp if r['brand_primary']==b],[r['prediction'] for r in dp if r['brand_primary']==b]) for b in sorted({r['brand_primary'] for r in dp})}
        result={'seed':seed,'selected_epoch':best_epoch,'train':tm,'dev':dm,'final_epoch':history[-1],
            'train_dev_f1_gap':tm['f1']-dm['f1'],'by_source_brand':perbrand,
            'dev_actual_counts':dict(collections.Counter(r['has_need_gold'] for r in dp)),
            'dev_prediction_counts':dict(collections.Counter(r['prediction'] for r in dp)),
            'checkpoint_reload_verified':True,'epochs':history}
        dump(folder/'metrics.json',result);seed_summaries.append(result)
        if seed==42:
            for file in ['train_predictions.csv','dev_predictions.csv','dev_errors.csv']:shutil.copy2(folder/file,out/file)
        del best;gc.collect();torch.cuda.empty_cache()
        if budget<=0 and seed!=protocol['seeds'][-1]:
            print('PAUSED_AFTER_COMPLETED_SEED',seed,flush=True);return
    primary=next(r for r in seed_summaries if r['seed']==42)
    summary={'scope':'development selected checkpoints; not independent test results','primary_seed':42,'primary':primary,
        'seed_selected_dev_summary':{k:{'mean':float(np.mean([s['dev'][k] for s in seed_summaries])),
        'sample_std':float(np.std([s['dev'][k] for s in seed_summaries],ddof=1)),
        'min':float(min(s['dev'][k] for s in seed_summaries)),'max':float(max(s['dev'][k] for s in seed_summaries))} for k in ['precision','recall','f1','macro_f1','accuracy']},
        'seeds':seed_summaries,'independent_test_used':False,'candidate501_used':False,'reviewed_bawang465_used':True}
    dump(out/'metrics.json',summary)
    baseline=[('rules_v1',json.loads((tfidf/'rules_v1/metrics.json').read_text(encoding='utf-8'))['dev']),('tfidf_lr',json.loads((tfidf/'tfidf_lr/metrics.json').read_text(encoding='utf-8'))['dev'])]
    baseline+=[(f'bert_seed_{s["seed"]}',s['dev']) for s in seed_summaries]
    fields=['model','n','precision','recall','f1','macro_f1','accuracy','TN','FP','FN','TP']
    write_csv(out/'three_algorithm_comparison.csv',fields,[dict(model=name,**{k:m[k] for k in ['n','precision','recall','f1','macro_f1','accuracy']},**{k:m['confusion_matrix'][k] for k in ['TN','FP','FN','TP']}) for name,m in baseline])
    dp=read_csv(out/'dev_predictions.csv')
    paired=[{'sentence_id':r['sentence_id'],'has_need_gold':r['has_need_gold'],'sentence_text':r['sentence_text'],'rules_prediction':r['prediction'],'tfidf_prediction':t['prediction'],'bert_primary_prediction':b['prediction'],'bert_probability':b['probability_need']} for r,t,b in zip(rules,tfpred,dp)]
    write_csv(out/'paired_predictions.csv',list(paired[0]),paired)
    cm=primary['dev']['confusion_matrix'];write_csv(out/'confusion_matrix.csv',['gold_label','pred0','pred1'],[{'gold_label':'0','pred0':cm['TN'],'pred1':cm['FP']},{'gold_label':'1','pred0':cm['FN'],'pred1':cm['TP']}])
    assert verify_manifest(old)==frozen['rules_and_data'];assert verify_manifest(tfidf)==frozen['tfidf']
    dump(out/'verification.json',{'frozen_baselines_unchanged':True,'same_204_ids_text_and_gold':True,'train_dev_group_disjoint':True,
        'reserved_test_group_overlap':0,'independent_test_inputs_or_gold_opened':False,'candidate501_used':False,'reviewed_bawang465_used':True,'checkpoint_replays_verified_all_seeds':True,'all_gradients_train_only':True})
    dump(out/'execution.json',{'argv':sys.argv,'completed_at':datetime.now().isoformat(),'final_invocation_seconds':time.perf_counter()-starts,'total_epoch_seconds':sum(e['seconds'] for s in seed_summaries for e in s['epochs']),'seeds':3,'epochs_each':5,'independent_test_used':False})
    dump(out/'artifact_sha256.json',{str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()})
    print('BERT_EXPERIMENT_COMPLETE',json.dumps({'primary_dev':primary['dev'],'seed_f1':summary['seed_selected_dev_summary']['f1']},ensure_ascii=False),flush=True)


if __name__=='__main__':main()