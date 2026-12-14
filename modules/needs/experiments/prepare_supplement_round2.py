"""Second-round train/dev annotation only; never open blind-test text/labels."""
import collections
import json
import random
import shutil
from datetime import date
from pathlib import Path
from prepare_annotation import ROOT, SOURCE_FIELDS, LABEL_FIELDS, Groups, NearIndex, normalize, sentence_spans, read_csv, write_csv, sha, packet
from collect_annotations import checked_master, table


def main():
    previous=ROOT/'annotation/needs_experiment_20261209'
    out=ROOT/'annotation/needs_supplement_round2_20261211'
    if out.exists():raise FileExistsError('Second-round packet exists; never overwrite annotation work.')
    original=json.loads((previous/'management/manifest.json').read_text(encoding='utf-8'))
    source=ROOT/original['source'];assert sha(source)==original['source_sha256']
    old=checked_master(previous,'train_dev_master.csv')
    reservations=read_csv(previous/'management/group_reservations.csv')
    exposed={r['group_id'] for r in reservations if r['reservation']=='exposed_train_dev'}
    held_out={r['group_id'] for r in reservations if r['reservation']=='blind_test'}
    reviewed_path=previous/'collected/train_dev_20261211_v1/train_dev_reviewed.csv'
    reviewed=read_csv(reviewed_path)
    docs=read_csv(source);groups=Groups();whole={};sentences={};spans={}
    for d in docs:
        key=d['note_id'] or d['doc_id'];groups.find(key);t=normalize(d['text_clean'])
        if len(t)>=4:
            if t in whole:groups.union(key,whole[t])
            else:whole[t]=key
        spans[d['doc_id']]=list(sentence_spans(d['text_clean']))
        for lo,hi,text in spans[d['doc_id']]:
            n=normalize(text)
            if len(n)>=12:
                if n in sentences:groups.union(key,sentences[n])
                else:sentences[n]=key
    group_of={d['doc_id']:groups.find(d['note_id'] or d['doc_id']) for d in docs}
    assert all(group_of[r['doc_id']]==r['group_id'] for r in old.values())
    positives=read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv')
    excluded_docs={r['doc_id'] for r in old.values()}|{r['doc_id'] for r in positives}|{r['doc_id'] for r in read_csv(ROOT/'annotation/annotated/霸王茶姬_300.csv')}
    used_text={normalize(r['sentence_text']) for r in old.values()}|{normalize(r['need_sentence']) for r in positives}
    near=NearIndex()
    for text in used_text:near.add(text)
    previous_groups={r['group_id'] for r in old.values()}
    rng=random.Random(20261211);rows=[];new_groups=set();sampling={}
    targets={'蜜雪冰城':30,'一点点':15}
    for brand,target in targets.items():
        candidates=[d for d in docs if d['brand_primary']==brand and d['doc_id'] not in excluded_docs and group_of[d['doc_id']] in exposed and group_of[d['doc_id']] not in held_out and all(d.get(k)=='0' for k in ['is_low_info','is_dup_text','is_ad','is_official']) and len(d['text_clean'])>=10]
        rng.shuffle(candidates);candidates.sort(key=lambda d:group_of[d['doc_id']] in previous_groups)
        chosen=[]
        for d in candidates:
            gid=group_of[d['doc_id']]
            if gid in new_groups:continue
            choices=[s for s in spans[d['doc_id']] if 4<=len(normalize(s[2])) and len(s[2])<=180 and normalize(s[2]) not in used_text]
            if not choices:continue
            lo,hi,text=rng.choice(choices)
            if near.similar(text):continue
            row=dict(zip(SOURCE_FIELDS,[f'DEV2_{d["doc_id"]}_{lo}_{hi}',d['doc_id'],d['note_id'],gid,brand,text,lo,hi]))
            chosen.append(row);rows.append(row);used_text.add(normalize(text));near.add(text);new_groups.add(gid)
            if len(chosen)==target:break
        if len(chosen)!=target:raise ValueError(f'Insufficient eligible candidates for {brand}: {len(chosen)}/{target}')
        sampling[brand]={'count':target,'shares_group_with_round1':sum(r['group_id'] in previous_groups for r in chosen)}
    assert len(rows)==45 and len(new_groups)==45 and not new_groups & held_out
    assert not {r['doc_id'] for r in rows}&excluded_docs
    by={d['doc_id']:d for d in docs}
    assert all(by[r['doc_id']]['text_clean'][r['start_char']:r['end_char']]==r['sentence_text'] for r in rows)
    (out/'train_dev').mkdir(parents=True);(out/'management').mkdir()
    instructions=[('用途','第二轮训练/开发补标；不能用于独立测试。候选不是已确认负例。'),('怎么判','has_need_gold填0/1/uncertain。实际痛点、期望、建议、未满足算1；普通夸赞/购买欲/信息询问算0；无上下文无法判断填uncertain。'),('范围','只看目标句；不因问题属于其他品牌而判0。明确难喝可算痛点；中性清淡/苦味不自动算痛点。'),('类型','need_type_gold可选，仅1时可填痛点/期望/建议/未满足；其余留空。无需topic_label_gold。'),('签名','每行填写实际审核姓名和日期YYYY-MM-DD；uncertain必须写原因。'),('完整性','不要修改来源ID、原句或字符偏移，不删除难例。没有AI答案，不要为了凑负例改标签。'),('当前缺额','第一轮蜜雪39负、还差11；一点点46负、还差4。第二轮真实负例数需人工标注后统计。')]
    for brand,n in targets.items():packet(out/'train_dev'/f'{brand}_{n}句_第二轮需求补标.xlsx',[r for r in rows if r['brand_primary']==brand],'第二轮训练开发补标',instructions)
    write_csv(out/'management/train_dev_master.csv',SOURCE_FIELDS,rows)
    shutil.copy2(previous/'management/group_reservations.csv',out/'management/group_reservations.csv')
    for path in (out/'train_dev').glob('*.xlsx'):
        _,saved=table(path)
        assert all(not r.get(k,'') for r in saved for k in LABEL_FIELDS)
    baseline={brand:dict(collections.Counter(r['has_need_gold'] for r in reviewed if r['brand_primary']==brand)) for brand in targets}
    manifest={'created_date':date.today().isoformat(),'seed':20261211,'source':str(source.relative_to(ROOT)),'source_sha256':sha(source),'prior_reviewed_source':str(reviewed_path.relative_to(ROOT)),'prior_reviewed_sha256':sha(reviewed_path),'counts':targets,'prior_counts':baseline,'sampling':sampling,'selection_policy':'random documents within already-exposed train/dev connected groups; prefer groups not in first320; new doc IDs, one new sentence/group in round2, target normalized length>=4 and raw length<=180; no class prediction or cue-based selection','duplicate_policy':'exclude old320/doc IDs, oldD400 and original霸王300 docs; reject normalized exact and >=12-character trigram Jaccard>=0.8 matches to old320/oldD400 and earlier round2 sentences; not semantic duplicate guarantee','same_group_rule':'Any shared connected group across round1/round2 must receive same future train/dev split; no row-wise random split','blind_test_group_overlap':0,'test_text_or_labels_opened':False,'labels_prefilled':False,'human_confirmed_new_negatives':0,'negative_count_not_guaranteed':True,'artifact_sha256':{p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()}}
    (out/'management/manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    checked_master(out,'train_dev_master.csv')
    print(json.dumps({'packet':str(out),'counts':targets,'sampling':sampling,'new_doc_count':45,'new_group_count':45,'blind_test_group_overlap':0,'all_labels_blank':True,'literal_offsets_checked':True,'new_human_confirmed_negatives':0},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
