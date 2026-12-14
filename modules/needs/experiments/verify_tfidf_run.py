"""Independent readback of persisted TF-IDF results and blank candidate packet."""
import collections,importlib.util,json,math,platform,subprocess,sys
from fractions import Fraction
from pathlib import Path
import joblib,numpy as np
from openpyxl import load_workbook,Workbook
from prepare_annotation import ROOT,read_csv,sha,SOURCE_FIELDS,LABEL_FIELDS,normalize,write_csv
from integrate_experiment_data import read_bawang
from train_tfidf import dump,frozen_check


def main():
    run=ROOT/'modules/needs/experiments/runs/20261212_tfidf_v1'
    old=ROOT/'modules/needs/experiments/runs/20261211_v1'
    pack=ROOT/'annotation/needs_bawang_sentence_review_20261212_v1'
    evidence={}
    for folder in [run,pack]:
        manifest=json.loads((folder/'artifact_sha256.json').read_text(encoding='utf-8'))
        for rel,digest in manifest.items():assert sha(folder/rel)==digest,rel
    evidence['initial_manifests_valid']=True
    before=json.loads((run/'frozen_v1_before.json').read_text(encoding='utf-8'));assert frozen_check(old)==before
    evidence['frozen_old_artifacts_verified']=len(before)
    source_checks=[]
    for source in json.loads((old/'provenance/sources.json').read_text(encoding='utf-8')):
        if source['role'] in {'canonical corpus','legacy400','human-confirmed doc-level300','alternate renamed doc300'}:
            p=Path(source['path']);assert sha(p)==source['sha256'];source_checks.append(source)
    legacy=read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv')
    legacy_saved=json.loads((old/'review/legacy400_preserved.json').read_text(encoding='utf-8'))
    assert len(legacy)==len(legacy_saved)==400
    for original,saved in zip(legacy,legacy_saved):
        assert all(original[k]==saved[k] for k in original)
    path=next(Path(r['path']) for r in source_checks if r['role']=='human-confirmed doc-level300')
    original=read_bawang(path);saved=json.loads((old/'review/bawang300_preserved.json').read_text(encoding='utf-8'))
    assert len(original)==len(saved)==300
    for a,b in zip(original,saved):assert all(a[k]==b[k] for k in a)
    evidence['current_raw_sources_match_frozen_hashes_and_original_fields']=source_checks
    dev=read_csv(old/'data/dev.csv');saved_predictions=read_csv(run/'dev_predictions.csv');errors=read_csv(run/'dev_errors.csv')
    assert [(r['sentence_id'],r['has_need_gold']) for r in dev]==[(r['sentence_id'],r['has_need_gold']) for r in saved_predictions]
    model=joblib.load(run/'model.joblib');prob=model.predict_proba([r['sentence_text'] for r in dev])[:,list(model.classes_).index('1')]
    np.testing.assert_allclose(prob,[float(r['probability_need']) for r in saved_predictions],rtol=0,atol=1e-15)
    assert ['1' if p>=.5 else '0' for p in prob]==[r['prediction'] for r in saved_predictions]
    counts=collections.Counter((r['has_need_gold'],r['prediction']) for r in saved_predictions)
    tn,fp,fn,tp=[counts[k] for k in [('0','0'),('0','1'),('1','0'),('1','1')]]
    manual={'precision':Fraction(tp,tp+fp),'recall':Fraction(tp,tp+fn),'f1':Fraction(2*tp,2*tp+fp+fn),'accuracy':Fraction(tn+tp,len(dev)),
        'macro_f1':(Fraction(2*tp,2*tp+fp+fn)+Fraction(2*tn,2*tn+fp+fn))/2}
    metrics=json.loads((run/'metrics.json').read_text(encoding='utf-8'))
    for k,v in manual.items():assert abs(float(v)-metrics['dev'][k])<1e-12
    assert errors==[r for r in saved_predictions if r['error_type']]
    evidence['manual_fraction_metrics']={k:str(v) for k,v in manual.items()}
    evidence['model_replay_verified']=True;evidence['persisted_errors_verified']={'FP':fp,'FN':fn}
    master=read_csv(pack/'management/candidate_master.csv');claims=json.loads((pack/'management/source_claims_preserved.json').read_text(encoding='utf-8'))
    by={r['sentence_id']:r for r in master};assert len(by)==len(master)==501
    assert len({normalize(r['sentence_text']) for r in master})==501
    known=read_csv(old/'data/all365_with_provenance.csv')
    assert not {normalize(r['sentence_text']) for r in master}&{normalize(r['sentence_text']) for r in known}
    reserved={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
    assert not reserved & {r['group_id'] for r in master}
    for c in claims:
        assert c['canonical_text'][int(c['start_char']):int(c['end_char'])]==c['target_sentence_text']
        assert normalize(by[c['candidate_sentence_id']]['sentence_text'])==normalize(c['target_sentence_text'])
        assert not c['legacy_claim_is_sentence_gold']
    w=load_workbook(pack/'霸王茶姬_句子级需求_待人工确认.xlsx',read_only=True,data_only=False)
    cells=list(w['标注'].iter_rows());header=[c.value for c in cells[0]]
    assert len(cells)==502
    for cs,r in zip(cells[1:],master):
        assert not any(c.data_type=='f' for c in cs)
        row={k:'' if c.value is None else str(c.value) for k,c in zip(header,cs)}
        assert row==r
        assert all(not row[k] for k in LABEL_FIELDS)
    w.close();evidence['candidate_501_blank_no_gold_inferred']=True;evidence['literal_source_occurrences_verified']=len(claims)
    evidence['candidate_reserved_group_overlap']=0;evidence['candidate_current365_exact_overlap']=0
    # Mapping is deliberately not an allocation: future v2 must group before a fresh split.
    groupmap=collections.defaultdict(set)
    for r in known:groupmap[r['group_id']].add(r['split'])
    relation=collections.Counter('|'.join(sorted(groupmap[r['group_id']])) or 'no_current_365_group_overlap' for r in master)
    evidence['candidate_existing_group_relation']=dict(relation)
    assert all('|' not in k for k in relation)
    evidence['independent_test_annotation_or_gold_opened']=False
    gpu=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader'],capture_output=True,text=True)
    base=subprocess.run([str(Path(sys.base_prefix)/'python.exe'),'-X','utf8','-c',"import importlib.util,json; print(json.dumps({m:importlib.util.find_spec(m) is not None for m in ['torch','transformers','datasets','accelerate','sklearn','scipy']}))"],capture_output=True,text=True,check=True)
    evidence['bert_environment']={'experiment_env_modules':{m:importlib.util.find_spec(m) is not None for m in ['torch','transformers','datasets','accelerate']},'base_env_modules':json.loads(base.stdout),'gpu_query_returncode':gpu.returncode,'gpu':gpu.stdout.strip(),'cached_huggingface_hub_exists':(Path.home()/'.cache/huggingface/hub').exists(),'bert_model_trained':False}
    dump(run/'readback_verification.json',evidence)
    print(json.dumps(evidence,ensure_ascii=False,indent=2))


if __name__=='__main__':main()