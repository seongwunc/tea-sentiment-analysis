"""Synthetic CPU check: optimizer-boundary resume preserves dropout RNG and samples."""
import copy,json,random
from pathlib import Path
import numpy as np
import torch
from torch.utils.data import DataLoader
from transformers import BertConfig,BertForSequenceClassification,get_linear_schedule_with_warmup
from train_five_brand_bert_chunked import setup_seed,ROOT,dump


def trial(cut):
    setup_seed(42);torch.set_num_threads(1)
    config=BertConfig(vocab_size=32,hidden_size=16,num_hidden_layers=1,num_attention_heads=2,intermediate_size=32,hidden_dropout_prob=.1,attention_probs_dropout_prob=.1,num_labels=2)
    model=BertForSequenceClassification(config);model.train()
    optimizer=torch.optim.AdamW(model.parameters(),lr=2e-5,foreach=False)
    scheduler=get_linear_schedule_with_warmup(optimizer,0,2)
    gen=torch.Generator().manual_seed(42);order=torch.randperm(25,generator=gen).tolist()
    batches=[order[i:i+4] for i in range(0,len(order),4)]
    def collate(ids):
        return torch.tensor([[i%30+1,2,3,4,5,6,7,8] for i in ids]),torch.tensor([i%2 for i in ids]),ids
    seen=[];losses=[];next_batch=0;resumed=False;optimizer.zero_grad(set_to_none=True)
    while next_batch<len(batches):
        loader=DataLoader(list(range(25)),batch_sampler=batches[next_batch:],generator=torch.Generator().manual_seed(43),num_workers=0,collate_fn=collate)
        for bi,(x,y,ids) in enumerate(loader,start=next_batch):
            seen+=ids
            logits=model(input_ids=x,attention_mask=torch.ones_like(x)).logits
            loss=torch.nn.functional.cross_entropy(logits,y,reduction='sum')/min(16,25-(bi//4)*16)
            losses.append(float(loss.detach()));loss.backward()
            if (bi+1)%4==0 or bi+1==len(batches):
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step();scheduler.step();optimizer.zero_grad(set_to_none=True)
                if cut and not resumed and bi+1==4:
                    # State payload exactly matches the RNG/optimizer boundary policy.
                    state=copy.deepcopy({'model':model.state_dict(),'optimizer':optimizer.state_dict(),'scheduler':scheduler.state_dict(),'rng':torch.get_rng_state(),'python':random.getstate(),'numpy':np.random.get_state(),'shuffle':gen.get_state()})
                    model=BertForSequenceClassification(config);optimizer=torch.optim.AdamW(model.parameters(),lr=2e-5,foreach=False);scheduler=get_linear_schedule_with_warmup(optimizer,0,2)
                    model.load_state_dict(state['model']);optimizer.load_state_dict(state['optimizer']);scheduler.load_state_dict(state['scheduler']);torch.set_rng_state(state['rng']);random.setstate(state['python']);np.random.set_state(state['numpy']);gen.set_state(state['shuffle'])
                    model.train();next_batch=bi+1;resumed=True;break
        else:break
    return {k:v.clone() for k,v in model.state_dict().items()},seen,losses


def main():
    a,ai,al=trial(False);b,bi,bl=trial(True)
    assert ai==bi and sorted(ai)==list(range(25));assert al==bl
    assert all(torch.equal(a[k],b[k]) for k in a)
    result={'passed':True,'scope':'synthetic tiny BERT CPU FP32; validates resume control flow, tail normalization, sample order and dropout RNG; actual FP16 checkpoints verified separately','samples':25,'tail_group_size':9,'all_losses_and_weights_bitwise_equal':True,'samples_exactly_once':True}
    dump(ROOT/'modules/needs/experiments/setup_logs_five_brand_bert/chunk_resume_synthetic_verification.json',result)
    print(json.dumps(result))

if __name__=='__main__':main()
