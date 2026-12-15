"""Evaluate fixed rule baseline on frozen dev split, never on independent test."""
import argparse
import collections
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from prepare_annotation import ROOT, read_csv, write_csv, sha
from needs_rule_baseline import predict, configuration


def metrics(gold,pred):
    if len(gold)!=len(pred) or not gold:raise ValueError('Nonempty equal length gold/pred required')
    if any(x not in {'0','1'} for x in gold+pred):raise ValueError('Binary labels required')
    tn=sum(a=='0' and b=='0' for a,b in zip(gold,pred));fp=sum(a=='0' and b=='1' for a,b in zip(gold,pred))
    fn=sum(a=='1' and b=='0' for a,b in zip(gold,pred));tp=sum(a=='1' and b=='1' for a,b in zip(gold,pred))
    def score(correct,predicted,actual):
        p=correct/predicted if predicted else 0.;r=correct/actual if actual else 0.
        return {'precision':p,'recall':r,'f1':2*p*r/(p+r) if p+r else 0.,'support':actual}
    pos=score(tp,tp+fp,tp+fn);neg=score(tn,tn+fn,tn+fp)
    return {'n':len(gold),'positive_class':'1=has_need','precision':pos['precision'],'recall':pos['recall'],'f1':pos['f1'],'macro_f1':(pos['f1']+neg['f1'])/2,'accuracy':(tn+tp)/len(gold),'per_class':{'0':neg,'1':pos},'confusion_matrix':{'labels':['0','1'],'row':'gold','column':'prediction','matrix':[[tn,fp],[fn,tp]],'TN':tn,'FP':fp,'FN':fn,'TP':tp},'zero_division_policy':0}


def dump(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',default='modules/needs/experiments/runs/20261211_v1');a=p.parse_args();run=(ROOT/a.run).resolve();out=run/'rules_v1'
    if out.exists():raise FileExistsError('First evaluation is immutable; use explicit new run/version for future changes.')
    summary=json.loads((run/'data_summary.json').read_text(encoding='utf-8'));assert summary['data_audit_passed_for_current_scope']
    stored=json.loads((run/'provenance/artifacts_sha256.json').read_text(encoding='utf-8'))
    for rel in ['data/train.csv','data/dev.csv','data/excluded.csv','data_summary.json']:assert sha(run/rel)==stored[rel],rel
    # Freeze configuration and code before scoring dev. No fitting/search/retry loop.
    out.mkdir();dump(out/'rule_config.json',configuration());shutil.copy2(Path(__file__).with_name('needs_rule_baseline.py'),out/'needs_rule_baseline.py');shutil.copy2(Path(__file__),out/'evaluate_rules.py')
    config_hash=sha(out/'rule_config.json');code_hash=sha(out/'needs_rule_baseline.py')
    dev=read_csv(run/'data/dev.csv');predictions=[]
    for row in dev:
        r=dict(row);r.update(predict(row['sentence_text']));r['error_type']='FP' if r['has_need_gold']=='0' and r['prediction']=='1' else 'FN' if r['has_need_gold']=='1' and r['prediction']=='0' else '';predictions.append(r)
    result=metrics([r['has_need_gold'] for r in predictions],[r['prediction'] for r in predictions])
    result.update(evaluated_at=datetime.now().isoformat(),split='dev',rule_config_sha256=config_hash,rule_code_sha256=code_hash,train_sha256=sha(run/'data/train.csv'),dev_sha256=sha(run/'data/dev.csv'),fit_performed=False,hyperparameter_search_performed=False,independent_test_used=False,first_version_no_post_dev_tuning=True,scope='preliminary four-source-brand dev evaluation against single-human AI-assisted labels; not final independent test',quality_pass_threshold_predefined=False)
    perbrand={}
    for b in sorted({r['brand_primary'] for r in predictions}):
        rs=[r for r in predictions if r['brand_primary']==b];perbrand[b]=metrics([r['has_need_gold'] for r in rs],[r['prediction'] for r in rs])
    result['by_source_brand']=perbrand
    fields=list(predictions[0]);write_csv(out/'dev_predictions.csv',fields,predictions);errors=[r for r in predictions if r['error_type']];write_csv(out/'dev_errors.csv',fields,errors)
    dump(out/'metrics.json',result)
    write_csv(out/'confusion_matrix.csv',['gold_label','pred0','pred1'],[{'gold_label':'0','pred0':result['confusion_matrix']['TN'],'pred1':result['confusion_matrix']['FP']},{'gold_label':'1','pred0':result['confusion_matrix']['FN'],'pred1':result['confusion_matrix']['TP']}])
    dump(out/'execution.json',{'command':sys.argv,'python':sys.version,'dev_rows':len(dev),'predictions':len(predictions),'errors':len(errors),'rule_config_frozen_before_prediction':True,'independent_test_inputs_or_gold_read':False,'rules_trained':False,'input_data_mutated':False})
    dump(out/'artifact_sha256.json',{p.name:sha(p) for p in out.iterdir() if p.is_file()})
    print(json.dumps({k:result[k] for k in ['n','precision','recall','f1','macro_f1','accuracy','confusion_matrix','independent_test_used','quality_pass_threshold_predefined']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
