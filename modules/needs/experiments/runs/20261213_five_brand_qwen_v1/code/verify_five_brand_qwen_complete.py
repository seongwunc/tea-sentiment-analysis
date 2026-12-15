"""Independent all-method/all-brand metric and strict parsing verification."""
import ast,collections,json,subprocess,sys,time
from pathlib import Path
from run_five_brand_qwen import ROOT,RUN,SOURCE,OLD,TF,BERT,LEGACY,guarded_json,messages,dump,check_manifest
from prepare_annotation import read_csv,sha,write_csv
from verify_five_brand_qwen import fraction_scores
from evaluate_rules import metrics


def checked(rows,reference=None):
    manual,cm=fraction_scores(rows);actual=metrics([r['has_need_gold'] for r in rows],[r['prediction'] for r in rows])
    for k,v in manual.items():assert abs(float(v)-actual[k])<1e-12
    assert cm==actual['confusion_matrix']['matrix']
    if reference:
        for k,v in manual.items():assert abs(float(v)-float(reference[k]))<1e-12
        if 'confusion_matrix' in reference:assert cm==reference['confusion_matrix']['matrix']
        else:assert cm==[[int(reference['TN']),int(reference['FP'])],[int(reference['FN']),int(reference['TP'])]]
    # Independently recompute the negative class too.
    swapped=[{'has_need_gold':str(1-int(r['has_need_gold'])),'prediction':str(1-int(r['prediction']))} for r in rows]
    neg,_=fraction_scores(swapped)
    for c,vals in [('1',manual),('0',neg)]:
        for k in ['precision','recall','f1']:assert abs(float(vals[k])-actual['per_class'][c][k])<1e-12
    return actual,{k:str(v) for k,v in manual.items()}


def main():
    assert not (RUN/'supplemental_verification.json').exists()
    protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'));legacy=json.loads((LEGACY/'protocol.json').read_text(encoding='utf-8'))
    for k in ['revision','temperature','do_sample','num_beams','top_p','top_k','max_new_tokens','repetition_penalty','seed','inference_dtype','attention','batch_size','use_cache','context_limit','input_policy','expected_output','parser','retry_policy','source_files_sha256','prompt_sha256']:
        assert protocol[k]==legacy[k],k
    assert protocol['failure_policy']==legacy['failure_policy'].replace('all85','all204')
    for name in ['guarded_json','messages']:
        nodes=[]
        for p in [LEGACY/'code/run_llm.py',RUN/'code/run_five_brand_qwen.py']:
            tree=ast.parse(p.read_text(encoding='utf-8'));nodes.append(ast.dump(next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==name)))
        assert nodes[0]==nodes[1]
    assert sha(RUN/'prompt.json')==sha(LEGACY/'prompt.json')
    assert sha(ROOT/'modules/needs/experiments/run_five_brand_qwen.py')==sha(RUN/'code/run_five_brand_qwen.py')
    dev=read_csv(OLD/'data/dev.csv');key=lambda rr:[(r['sentence_id'],r['sentence_text'],r['has_need_gold']) for r in rr];assert len(dev)==204 and len({r['sentence_id'] for r in dev})==204
    methods={'rules_v1':read_csv(TF/'rules_v1/dev_predictions.csv'),'tfidf_lr':read_csv(TF/'tfidf_lr/dev_predictions.csv'),'bert_seed42_primary':read_csv(BERT/'dev_predictions.csv'),'qwen_1_5b_zero_shot':read_csv(RUN/'dev_predictions.csv')}
    saved={r['model']:r for r in read_csv(RUN/'four_methods_comparison.csv')};overall={};brands=[];brand_metrics={};evidence={}
    for name,rows in methods.items():
        assert key(rows)==key(dev);m,frac=checked(rows,saved[name]);overall[name]=m;evidence[name]={'fractions':frac,'n':len(rows)};brand_metrics[name]={}
        for b in sorted({r['brand_primary'] for r in rows}):
            sub=[r for r in rows if r['brand_primary']==b];bm,_=checked(sub);brand_metrics[name][b]=bm
            brands.append(dict(model=name,brand_primary=b,**{k:bm[k] for k in ['n','precision','recall','f1','macro_f1','accuracy']},**{k:bm['confusion_matrix'][k] for k in ['TN','FP','FN','TP']}))
    q=methods['qwen_1_5b_zero_shot'];savedq=json.loads((RUN/'metrics.json').read_text(encoding='utf-8'))
    assert brand_metrics['qwen_1_5b_zero_shot']==savedq['by_source_brand']
    raws=[]
    for r in q:
        raw=json.loads((RUN/'raw'/f"{r['sentence_id']}.json").read_text(encoding='utf-8'));raws.append(raw)
        pred,status,reason=guarded_json(raw['raw_return'])
        if raw['parse_status']=='generation_limit':assert not raw['eos_terminated'] and raw['output_tokens']>=32;pred=None;status='generation_limit';reason='max_new_tokens_reached_without_eos'
        elif raw['parse_status']=='runtime_error':assert raw['output_tokens'] is None;pred=None;status='runtime_error';reason=raw['failure_reason']
        assert raw['parse_status']==status and raw['failure_reason']==reason
        assert raw['parsed_has_need']==pred and raw['prediction']==(pred if pred is not None else '0')
        assert raw['failure_fallback_used']==(pred is None)
        assert r['failure_fallback_used']==str(raw['failure_fallback_used']) and int(r['fallback_count'])==int(pred is None)
        assert r['parse_success']==str(status=='ok') and int(r['generation_attempts'])==1
        expected_error='FP' if r['has_need_gold']=='0' and r['prediction']=='1' else 'FN' if r['has_need_gold']=='1' and r['prediction']=='0' else ''
        assert r['error_type']==expected_error
    valid=[r for r in q if r['parse_status']=='ok'];checked(valid,savedq['valid_only_diagnostic'])
    failure_by_brand=[]
    for b in sorted({r['brand_primary'] for r in q}):
        rr=[r for r in q if r['brand_primary']==b];ff=[r for r in rr if r['parse_status']!='ok']
        failure_by_brand.append({'brand_primary':b,'n':len(rr),'failures':len(ff),'format_failure_rate':len(ff)/len(rr),'fallback_to_0':len(ff),'fallback_TN':sum(r['has_need_gold']=='0' for r in ff),'fallback_FN':sum(r['has_need_gold']=='1' for r in ff)})
    failures=[r for r in q if r['parse_status']!='ok'];format_fail=[r for r in q if r['parse_status'] in ['schema_error','parse_error','generation_limit']]
    stats={'n':204,'successful_parses':len(valid),'failures':len(failures),'format_failure_count':len(format_fail),'format_failure_rate':len(format_fail)/204,'total_failure_rate':len(failures)/204,'status_counts':dict(collections.Counter(r['parse_status'] for r in q)),'raw_invalid_output_counts':dict(collections.Counter(r['raw_return'] for r in failures)),'fallback_strategy':'invalid_output_to_0, unchanged from original frozen protocol','fallback_count':len(failures),'format_repair_count':0,'retry_count':0,'fallback_TN':sum(r['has_need_gold']=='0' for r in failures),'fallback_FN':sum(r['has_need_gold']=='1' for r in failures),'valid_only_is_diagnostic_not_four_method_score':True,'by_source_brand':failure_by_brand}
    write_csv(RUN/'brand_four_methods_comparison.csv',list(brands[0]),brands);write_csv(RUN/'brand_format_failures.csv',list(failure_by_brand[0]),failure_by_brand)
    write_csv(RUN/'dev_false_positives.csv',list(q[0]),[r for r in q if r['error_type']=='FP']);write_csv(RUN/'dev_false_negatives.csv',list(q[0]),[r for r in q if r['error_type']=='FN'])
    dump(RUN/'format_failure_analysis.json',stats);dump(RUN/'four_methods_recomputed_metrics.json',{'overall':overall,'by_source_brand':brand_metrics})
    inv=[json.loads(p.read_text(encoding='utf-8')) for p in sorted((RUN/'inference_invocations').glob('*.json'))]
    ids=[i for v in inv for i in v['completed_ids']];assert ids==[r['sentence_id'] for r in dev] and len(set(ids))==204
    for v in inv:
        assert v['count']==len(v['completed_ids']);assert all(r['inference_invocation_id']==v['invocation_id'] for r in raws if r['sentence_id'] in v['completed_ids'])
    cost=json.loads((RUN/'cost_and_tokens.json').read_text(encoding='utf-8'));replay=json.loads((RUN/'readback_verification.json').read_text(encoding='utf-8'))
    accounting={'primary_input_tokens':cost['local_input_tokens'],'primary_output_tokens_including_eos':cost['local_generated_tokens_including_eos'],'verification_replay_input_tokens':replay['replay_extra_local_input_tokens'],'verification_replay_output_tokens':replay['replay_extra_local_output_tokens'],'combined_local_input_tokens':cost['local_input_tokens']+replay['replay_extra_local_input_tokens'],'combined_local_output_tokens':cost['local_generated_tokens_including_eos']+replay['replay_extra_local_output_tokens'],'primary_inference_seconds_excluding_loads':cost['inference_seconds_excluding_loads'],'mean_primary_ms_per_row':cost['inference_seconds_excluding_loads']/204*1000,'primary_model_loads':len(inv),'primary_total_model_load_seconds':sum(v['model_load_seconds'] for v in inv),'primary_invocation_wall_seconds_excluding_interpreter_start':sum(v['wall_seconds'] for v in inv),'replay_generation_seconds_excluding_load':replay['replay_generation_seconds'],'peak_gpu_allocated_bytes':max(r['peak_gpu_memory_bytes'] for r in raws),'peak_gpu_reserved_bytes':max(r['peak_gpu_reserved_bytes'] for r in raws),'api_calls':0,'api_fee_cny':0,'electricity_fee_cny':None,'note':'Electricity and hardware depreciation not measured; split invocations reload model five times. Verification replay is extra compute, never selected predictions.'}
    dump(RUN/'compute_accounting_including_verification.json',accounting)
    test=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'modules/needs/experiments/test_five_brand_qwen_protocol.py')],capture_output=True,text=True,encoding='utf-8')
    (RUN/'logs/protocol_tests.stdout.txt').write_text(test.stdout,encoding='utf-8');(RUN/'logs/protocol_tests.stderr.txt').write_text(test.stderr,encoding='utf-8');assert test.returncode==0
    pip=subprocess.run([sys.executable,'-m','pip','check'],capture_output=True,text=True,check=True);freeze=subprocess.run([sys.executable,'-m','pip','freeze'],capture_output=True,text=True,check=True)
    assert freeze.stdout==(RUN/'requirements.lock.txt').read_text(encoding='utf-8')
    frozen=json.loads((RUN/'baseline_manifests_before.json').read_text(encoding='utf-8'))
    for name,folder in [('rules_and_data',OLD),('tfidf',TF),('bert',BERT),('legacy_qwen',LEGACY)]:assert check_manifest(folder)==frozen[name]
    for rel,h in json.loads((RUN/'protected_files_before.json').read_text(encoding='utf-8')).items():assert sha(ROOT/rel)==h
    result={'passed':True,'all_four_same204_ids_text_gold_order':True,'all_four_overall_and_20_brand_metrics_independently_recomputed':True,'per_class_metrics_independently_checked':True,'original_prompt_file_byte_identical':True,'original_parser_and_messages_ast_identical':True,'same_model_revision_weights_and_inference_settings':True,'original_fallback_policy_unchanged':True,'all204_strict_parse_status_reasons_and_fallbacks_verified':True,'format_counts_and_valid_only_metrics_checked':True,'one_primary_generation_attempt_each':True,'primary_invocation_completed_id_union_order_exact204':True,'synthetic_parser_prompt_tests_passed':True,'pip_check':pip.stdout.strip(),'environment_unchanged':True,'baselines_and_UI_unchanged':True,'independent_test_opened':False,'metrics_evidence':evidence}
    dump(RUN/'supplemental_verification.json',result)
    print(json.dumps({'passed':True,'format':stats,'compute':accounting},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
