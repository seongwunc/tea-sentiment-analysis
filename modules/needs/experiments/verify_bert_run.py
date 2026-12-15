"""Readback verification of actual BERT checkpoints, predictions and metrics."""
import os
os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8';os.environ['HF_HUB_OFFLINE']='1'
import collections,json,sys
from fractions import Fraction
from pathlib import Path
import numpy as np
import torch
from transformers import AutoTokenizer,BertForSequenceClassification
from safetensors import safe_open
from train_bert import ROOT,dump,verify_manifest,Encoded,evaluate,setup_seed
from prepare_annotation import read_csv,sha


def manual_scores(rows):
    count=collections.Counter((r['has_need_gold'],r['prediction']) for r in rows)
    tn,fp,fn,tp=[count[k] for k in [('0','0'),('0','1'),('1','0'),('1','1')]]
    def fraction(n,d):return Fraction(n,d) if d else Fraction(0)
    pos=fraction(2*tp,2*tp+fp+fn);neg=fraction(2*tn,2*tn+fp+fn)
    return {'precision':fraction(tp,tp+fp),'recall':fraction(tp,tp+fn),'f1':pos,'macro_f1':(pos+neg)/2,'accuracy':fraction(tn+tp,len(rows))},[[tn,fp],[fn,tp]]


def main():
    run=ROOT/'modules/needs/experiments/runs/20261212_bert_v2';old=ROOT/'modules/needs/experiments/runs/20261211_v1';tf=ROOT/'modules/needs/experiments/runs/20261212_tfidf_v1'
    verify_manifest(run,'artifact_sha256.json')
    frozen=json.loads((run/'frozen_inputs_before.json').read_text(encoding='utf-8'))
    assert verify_manifest(old)==frozen['rules_and_data'];assert verify_manifest(tf)==frozen['tfidf']
    protocol=json.loads((run/'protocol.json').read_text(encoding='utf-8'));result=json.loads((run/'metrics.json').read_text(encoding='utf-8'))
    assert protocol['seeds']==[42,2026,20261212] and protocol['primary_seed']==42
    assert protocol['train_sha256']==sha(old/'data/train.csv') and protocol['dev_sha256']==sha(old/'data/dev.csv')
    assert not protocol['candidate501_used'] and not protocol['independent_test_used']
    train=read_csv(old/'data/train.csv');dev=read_csv(old/'data/dev.csv');basepred=read_csv(tf/'dev_predictions.csv')
    expected=[(r['sentence_id'],r['has_need_gold'],r['sentence_text']) for r in basepred]
    checkpoint_checks=[]
    torch.set_num_threads(4);setup_seed(42)
    for seed in protocol['seeds']:
        folder=run/f'seed_{seed}';history=json.loads((folder/'history.json').read_text(encoding='utf-8'))
        assert [r['epoch'] for r in history]==[1,2,3,4,5]
        for epoch in history:
            for split in ['train','dev']:
                rows=read_csv(folder/'epochs'/f'epoch_{epoch["epoch"]}_{split}_predictions.csv')
                manual,cm=manual_scores(rows)
                for k,v in manual.items():assert abs(float(v)-epoch[split][k])<1e-12
                assert cm==epoch[split]['confusion_matrix']['matrix']
        winner=max(history,key=lambda r:(r['dev']['macro_f1'],r['dev']['f1'],r['dev']['accuracy'],-r['epoch']))
        saved=json.loads((folder/'metrics.json').read_text(encoding='utf-8'));assert saved['selected_epoch']==winner['epoch']
        rows=read_csv(folder/'dev_predictions.csv');assert [(r['sentence_id'],r['has_need_gold'],r['sentence_text']) for r in rows]==expected
        manual,cm=manual_scores(rows)
        for k,v in manual.items():assert abs(float(v)-saved['dev'][k])<1e-12
        assert read_csv(folder/'dev_errors.csv')==[r for r in rows if r['error_type']]
        tok=AutoTokenizer.from_pretrained(folder/'best_checkpoint',local_files_only=True)
        model=BertForSequenceClassification.from_pretrained(folder/'best_checkpoint',local_files_only=True,attn_implementation='eager').to('cuda')
        dm,replayed=evaluate(model,Encoded(dev,tok,512),tok,torch.device('cuda'))
        assert [r['prediction'] for r in replayed]==[r['prediction'] for r in rows]
        np.testing.assert_allclose([r['probability_need'] for r in replayed],[float(r['probability_need']) for r in rows],atol=1e-7,rtol=0)
        source=ROOT/'modules/needs/experiments/pretrained/bert-base-chinese/model.safetensors'
        # Confirm encoder weights genuinely changed, not merely a random classifier head.
        with safe_open(source,framework='pt',device='cpu') as f:
            changed={}
            for name in ['bert.embeddings.word_embeddings.weight','bert.encoder.layer.0.attention.self.query.weight','bert.encoder.layer.11.output.dense.weight']:
                ref=f.get_tensor(name);trained=model.state_dict()[name].detach().cpu()
                assert not torch.equal(ref,trained),name
                changed[name]=float((trained-ref).abs().max())
        steps=[json.loads(line) for line in (folder/'training_steps.jsonl').read_text(encoding='utf-8').splitlines()]
        assert len(steps)==80
        checkpoint_checks.append({'seed':seed,'selected_epoch':saved['selected_epoch'],'manual_fraction_metrics':{k:str(v) for k,v in manual.items()},'full_checkpoint_replay_verified':True,
            'training_step_attempts':len(steps),'skipped_amp_steps':sum(s['optimizer_step_skipped'] for s in steps),'encoder_weight_max_changes':changed,
            'last_training_state_bytes':(folder/'last_training_state.pt').stat().st_size})
        del model;torch.cuda.empty_cache()
    assert read_csv(run/'dev_predictions.csv')==read_csv(run/'seed_42/dev_predictions.csv')
    interrupted=ROOT/'modules/needs/experiments/runs/20261212_bert_v1'
    first=json.loads((interrupted/'seed_42/history.json').read_text(encoding='utf-8'))
    resumed=json.loads((run/'seed_42/history.json').read_text(encoding='utf-8'))
    assert len(first)==4
    for a,b in zip(first,resumed):
        for key in ['online_training_loss','train','dev','optimizer_steps']:
            assert a[key]==b[key],key
    for epoch in range(1,5):
        for split in ['train','dev']:
            assert read_csv(interrupted/'seed_42/epochs'/f'epoch_{epoch}_{split}_predictions.csv')==read_csv(run/'seed_42/epochs'/f'epoch_{epoch}_{split}_predictions.csv')
    evidence={'passed':True,'baseline_frozen_files':{k:len(v) for k,v in frozen.items()},'primary_seed_fixed_before_training':True,'verified_seeds':checkpoint_checks,
        'all_15_epoch_metrics_recomputed':True,'resumed_vs_original_first_four_epochs_exact_same_predictions_and_scores':True,'same_85_ids_text_gold':True,'independent_test_opened':False,'candidate501_used':False,
        'loss_and_gradients_scope':'training loop only loads Encoded(train); dev evaluated under torch.inference_mode; protocol and snapshotted code retained'}
    dump(run/'readback_verification.json',evidence)
    print(json.dumps(evidence,ensure_ascii=False,indent=2))


if __name__=='__main__':main()