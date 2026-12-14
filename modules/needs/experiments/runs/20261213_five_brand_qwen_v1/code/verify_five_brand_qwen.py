"""Independent LLM run readback, Fraction metrics, token counts and sampled replay."""
import collections,json,sys,time
from fractions import Fraction
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer,GenerationConfig
from run_five_brand_qwen import ROOT,RUN,SOURCE,OLD,TF,BERT,LEGACY,guarded_json,messages,check_manifest,dump
from prepare_annotation import read_csv,sha


def fraction_scores(rows):
    counts=collections.Counter((r['has_need_gold'],r['prediction']) for r in rows)
    tn,fp,fn,tp=[counts[k] for k in [('0','0'),('0','1'),('1','0'),('1','1')]]
    safe=lambda a,b:Fraction(a,b) if b else Fraction(0)
    pos=safe(2*tp,2*tp+fp+fn);neg=safe(2*tn,2*tn+fp+fn)
    return {'precision':safe(tp,tp+fp),'recall':safe(tp,tp+fn),'f1':pos,'macro_f1':(pos+neg)/2,'accuracy':safe(tn+tp,len(rows))},[[tn,fp],[fn,tp]]


def main():
    check_manifest(RUN,'artifact_sha256.json')
    frozen=json.loads((RUN/'baseline_manifests_before.json').read_text(encoding='utf-8'))
    for name,folder in [('rules_and_data',OLD),('tfidf',TF),('bert',BERT),('legacy_qwen',LEGACY)]:assert check_manifest(folder)==frozen[name]
    protected=json.loads((RUN/'protected_files_before.json').read_text(encoding='utf-8'))
    for rel,digest in protected.items():assert sha(ROOT/rel)==digest
    protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'));saved=json.loads((RUN/'metrics.json').read_text(encoding='utf-8'))
    assert not protocol['do_sample'] and protocol['temperature']==0 and protocol['training_examples_used']==0
    assert not protocol['paid_api_calls_authorized'] and protocol['paid_api_calls']==0
    prompt=json.loads((RUN/'prompt.json').read_text(encoding='utf-8'));assert prompt['examples']==[]
    dev=read_csv(OLD/'data/dev.csv');rows=read_csv(RUN/'dev_predictions.csv');assert len(rows)==len(dev)==204
    assert [(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in rows]==[(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in dev]
    assert read_csv(RUN/'dev_errors.csv')==[r for r in rows if r['error_type']]
    assert read_csv(RUN/'dev_failures.csv')==[r for r in rows if r['parse_status']!='ok']
    manual,cm=fraction_scores(rows)
    for key,v in manual.items():assert abs(float(v)-saved['dev'][key])<1e-12
    assert cm==saved['dev']['confusion_matrix']['matrix']
    tok=AutoTokenizer.from_pretrained(SOURCE,local_files_only=True)
    total_in=0;total_out=0;latency=0;raws=[]
    for r in rows:
        raw=json.loads((RUN/'raw'/f'{r["sentence_id"]}.json').read_text(encoding='utf-8'));raws.append(raw)
        assert raw['messages']==messages(r['sentence_text']);assert raw['sentence_text']==r['sentence_text']
        assert raw['input_token_ids']==tok.apply_chat_template(raw['messages'],tokenize=True,add_generation_prompt=True)
        assert raw['input_tokens']==len(raw['input_token_ids']);assert raw['input_tokens']+32<=32768
        assert raw['prompt_sha256']==sha(RUN/'prompt.json')
        prediction,status,reason=guarded_json(raw['raw_return'])
        if raw['parse_status']=='ok':assert prediction==r['prediction'] and status=='ok' and not raw['failure_fallback_used']
        else:assert raw['prediction']=='0' and raw['failure_fallback_used']
        if raw['output_tokens'] is not None:
            assert len(raw['output_token_ids'])==raw['output_tokens']
            assert tok.decode(raw['output_token_ids'],skip_special_tokens=True)==raw['raw_return']
            total_out+=raw['output_tokens']
        assert raw['attempt']==1 and raw['external_api_calls']==0 and raw['api_charge_cny']==0
        total_in+=raw['input_tokens'];latency+=raw['latency_seconds']
    cost=json.loads((RUN/'cost_and_tokens.json').read_text(encoding='utf-8'))
    assert total_in==cost['local_input_tokens'] and total_out==cost['local_generated_tokens_including_eos']
    assert abs(latency-cost['inference_seconds_excluding_loads'])<1e-7
    assert cost['api_fee_cny']==0 and cost['paid_api_calls']==0
    # Deterministic sample fixed by positions, independent of labels/correctness.
    replay_indices=[0,50,101,152,203]
    torch.set_num_threads(4);torch.manual_seed(42);torch.cuda.manual_seed_all(42)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.backends.cudnn.benchmark=False;torch.use_deterministic_algorithms(True)
    model=AutoModelForCausalLM.from_pretrained(SOURCE,local_files_only=True,torch_dtype=torch.bfloat16,attn_implementation='sdpa').to('cuda').eval()
    config=GenerationConfig.from_dict(json.loads((RUN/'actual_generation_config.json').read_text(encoding='utf-8')))
    replay=[];replay_in=0;replay_out=0;start=time.perf_counter()
    for i in replay_indices:
        raw=raws[i];ids=torch.tensor([raw['input_token_ids']],dtype=torch.long,device='cuda')
        with torch.inference_mode():out=model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),generation_config=config)
        generated=out[0,ids.shape[1]:].cpu().tolist()
        assert generated==raw['output_token_ids'],raw['sentence_id']
        replay.append(raw['sentence_id']);replay_in+=ids.shape[1];replay_out+=len(generated)
    # Replay is a separate verification computation; not a new chosen prediction.
    evidence={'passed':True,'fraction_metrics':{k:str(v) for k,v in manual.items()},'confusion_matrix':cm,
        'same_204_ids_text_gold':True,'all_204_prompt_and_token_ids_recomputed':True,
        'raw_responses_strict_parser_recomputed':True,'token_and_cost_sums_verified':True,
        'deterministic_replay_count':len(replay),'replayed_sentence_ids':replay,'replay_generated_token_ids_exactly_equal':True,
        'replay_extra_local_input_tokens':replay_in,'replay_extra_local_output_tokens':replay_out,'replay_generation_seconds':time.perf_counter()-start,
        'replay_api_fee_cny':0,'baseline_files_unchanged':{k:len(v) for k,v in frozen.items()},
        'UI_and_candidate_workbook_unchanged':True,'test_inputs_or_gold_opened':False,'candidate_gold_used':False}
    dump(RUN/'readback_verification.json',evidence)
    print(json.dumps(evidence,ensure_ascii=False,indent=2))
if __name__=='__main__':main()