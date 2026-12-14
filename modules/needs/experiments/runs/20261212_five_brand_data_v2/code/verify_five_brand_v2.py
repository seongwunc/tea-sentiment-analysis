"""Independent all-pairs leakage/readback check; no model scoring or test contents."""
import collections
import json
from pathlib import Path
from prepare_annotation import ROOT,SOURCE_FIELDS,LABEL_FIELDS,read_csv,normalize,sha


def main():
    run=ROOT/"modules/needs/experiments/runs/20261212_five_brand_data_v2"
    train=read_csv(run/"data/train.csv");dev=read_csv(run/"data/dev.csv");excluded=read_csv(run/"data/excluded.csv")
    old=read_csv(ROOT/"modules/needs/experiments/runs/20261211_v1/data/all365_with_provenance.csv")
    new=read_csv(ROOT/"annotation/review/霸王茶姬501句_20261212_直接修订回收_v2/all501_revised_with_provenance.csv")
    original={r["sentence_id"]:r for r in old+new}
    allrows=train+dev+excluded
    assert len(allrows)==len({r['sentence_id'] for r in allrows})==866
    assert set(original)=={r['sentence_id'] for r in allrows}
    for r in allrows:
        for key in SOURCE_FIELDS+LABEL_FIELDS:assert r[key]==original[r['sentence_id']][key],(r['sentence_id'],key)
    for key in ['sentence_id','doc_id','note_id','group_id','experiment_group_id']:
        assert {r[key] for r in train if r[key]}.isdisjoint(r[key] for r in dev if r[key]),key
    def shingles(text):return {text[i:i+3] for i in range(len(text)-2)}
    inputs=[(r,normalize(r['sentence_text'])) for r in train+dev]
    sets=[shingles(text) for _,text in inputs]
    comparisons=0
    # Deliberately independent of index-based near_pairs implementation.
    for i,(a,ta) in enumerate(inputs):
        for j in range(i+1,len(inputs)):
            b,tb=inputs[j];comparisons+=1
            assert ta!=tb,(a['sentence_id'],b['sentence_id'])
            if min(len(ta),len(tb))<12:continue
            sa,sb=sets[i],sets[j]
            if min(len(sa),len(sb)) < .8*max(len(sa),len(sb)):continue
            n=len(sa&sb);score=n/(len(sa)+len(sb)-n)
            if score>=.8:
                assert a['split']==b['split']
                assert a['has_need_gold']==b['has_need_gold']
    reserved={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
    assert not reserved & {r['group_id'] for r in train+dev}
    assert collections.Counter(r['has_need_gold'] for r in train)=={'0':387,'1':214}
    assert collections.Counter(r['has_need_gold'] for r in dev)=={'0':133,'1':71}
    assert len(excluded)==61
    for r in excluded:assert r['has_need_gold']=='uncertain' or r['sentence_id']=='BW_SENT_V1_0442'
    for rel,digest in json.loads((run/'provenance/artifacts_sha256.json').read_text(encoding='utf-8')).items():assert sha(run/rel)==digest,rel
    result={'passed':True,'source_fields_and_labels_verified':866,'usable_pairs_independently_checked':comparisons,'train':601,'dev':204,'excluded':61,'test_group_overlap':0,'test_target_text_or_labels_opened':False,'original_artifact_manifest_valid':True}
    out=run/'independent_verification.json'
    if out.exists():raise FileExistsError(out)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
