"""Prepare literal Bawang target sentences with entirely blank human labels.
Uses frozen legacy audit, never reads held-out target text/labels, no gold promotion.
"""
import collections,json,shutil,sys
from openpyxl import Workbook
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from pathlib import Path
from datetime import datetime
from prepare_annotation import ROOT,SOURCE_FIELDS,LABEL_FIELDS,read_csv,write_csv,sha,normalize,sentence_spans,packet
from integrate_experiment_data import near_pairs
from train_tfidf import dump,frozen_check


def main():
    old=ROOT/'modules/needs/experiments/runs/20261211_v1'
    out=ROOT/'annotation/needs_bawang_sentence_review_20261212_v1'
    if out.exists():raise FileExistsError('Annotation packets must not be overwritten')
    frozen=frozen_check(old)
    queue=read_csv(old/'review/legacy700_review_queue.csv')
    legacy=json.loads((old/'review/legacy400_preserved.json').read_text(encoding='utf-8'))
    bw=json.loads((old/'review/bawang300_preserved.json').read_text(encoding='utf-8'))
    reviewed=read_csv(old/'data/all365_with_provenance.csv')
    reserved={r['group_id'] for r in read_csv(ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv') if r['reservation']=='blind_test'}
    known=collections.defaultdict(list)
    for r in reviewed:known[normalize(r['sentence_text'])].append(r['sentence_id'])
    oldlookup={r['sentence_id']:r for r in legacy}
    candidates={};claims=[];decisions=[];issues=[]
    for source in queue:
        if source['brand_primary']!='霸王茶姬':continue
        text=source['canonical_text'];spans=list(sentence_spans(text));reason='';chosen=[]
        if source['corpus_group_id'] in reserved:reason='reserved_test_group_excluded'
        elif source['source_dataset']=='bawang300':
            chosen=spans
            if not chosen:reason='no_eligible_literal_sentence'
        else:
            excerpt=source['original_excerpt']
            if not excerpt or excerpt not in text:reason='legacy_excerpt_not_literal_in_canonical_text_manual_source_reconciliation'
            else:
                # Review whole canonical sentence(s) overlapping a literal historical excerpt.
                start=0;occurrences=[]
                while True:
                    lo=text.find(excerpt,start)
                    if lo<0:break
                    occurrences.append((lo,lo+len(excerpt)));start=lo+1
                chosen=[s for s in spans if any(s[0]<hi and lo<s[1] for lo,hi in occurrences)]
                if not chosen:reason='literal_excerpt_has_no_eligible_span'
        if reason:
            issues.append(dict(source,preparation_reason=reason))
        decisions.append({'review_id':source['review_id'],'source_dataset':source['source_dataset'],'doc_id':source['doc_id'],'eligible_canonical_spans':len(spans),'selected_occurrences':len(chosen),'preparation_reason':reason or 'candidate_only_not_gold'})
        for lo,hi,sentence in chosen:
            assert text[lo:hi]==sentence
            normalized=normalize(sentence)
            if normalized in known:
                issues.append(dict(source,preparation_reason='target_already_in_365_do_not_relabel',existing_sentence_ids='|'.join(known[normalized])))
                continue
            priority=1 if source['source_dataset']=='bawang300' and len(spans)==1 else 2 if source['original_excerpt'] and source['original_excerpt'] in sentence else 3
            key=normalized
            # Keep all source claims separately; none becomes has_need_gold.
            claim={**source,'target_sentence_text':sentence,'start_char':lo,'end_char':hi,'priority':priority,'legacy_claim_is_sentence_gold':False}
            if source['source_dataset']=='legacy400':
                match=next((x for x in legacy if x['doc_id']==source['doc_id'] and x['need_sentence']==source['original_excerpt']),None)
                claim['original_legacy_record']=match
            claims.append(claim)
            if key not in candidates:
                candidates[key]={'doc_id':source['doc_id'],'note_id':source['note_id'],'group_id':source['corpus_group_id'],'brand_primary':'霸王茶姬','sentence_text':sentence,'start_char':lo,'end_char':hi,'priority':priority,'sources':[]}
            candidates[key]['priority']=min(priority,candidates[key]['priority']);candidates[key]['sources'].append(len(claims)-1)
    ordered=sorted(candidates.items(),key=lambda pair:(pair[1]['priority'],pair[1]['doc_id'],pair[1]['start_char']))
    rows=[];management=[]
    current_group_splits=collections.defaultdict(set)
    for r in reviewed:
        current_group_splits[r['group_id']].add(r['split'])
    for i,(key,c) in enumerate(ordered,1):
        sid=f'BW_SENT_V1_{i:04d}'
        row={'sentence_id':sid,**{k:c[k] for k in SOURCE_FIELDS if k!='sentence_id'},**{k:'' for k in LABEL_FIELDS}}
        rows.append(row)
        for idx in c['sources']:claims[idx]['candidate_sentence_id']=sid
        management.append({'sentence_id':sid,'priority':c['priority'],'source_occurrences':len(c['sources']),'source_claim_indices':'|'.join(map(str,c['sources'])),'current_group_split_relation':'|'.join(sorted(current_group_splits[c['group_id']])) or 'no_current_365_group_overlap','normalised_text_sha256':__import__('hashlib').sha256(key.encode()).hexdigest(),'status':'unreviewed_candidate_only'})
    pairs=near_pairs(rows+reviewed);pairrows=[]
    for i,j,kind,similarity in pairs:
        if i>=len(rows) and j>=len(rows):continue
        a=(rows+reviewed)[i];b=(rows+reviewed)[j]
        pairrows.append({'sentence_id_a':a['sentence_id'],'sentence_id_b':b['sentence_id'],'kind':kind,'similarity':similarity,'scope':'candidate_vs_existing365' if j>=len(rows) else 'candidate_vs_candidate','resolution':'pending new-version grouping; never added to current v1'})
    assert all(r['group_id'] not in reserved for r in rows)
    assert all(not r[k] for r in rows for k in LABEL_FIELDS)
    out.mkdir();(out/'management').mkdir();(out/'code').mkdir()
    for name in ['prepare_bawang_review.py','prepare_annotation.py','integrate_experiment_data.py','train_tfidf.py','evaluate_rules.py','needs_rule_baseline.py','collect_annotations.py']:
        shutil.copy2(Path(__file__).with_name(name),out/'code'/name)
    instructions=[('任务','只判断 sentence_text 这一整句的消费者需求。不是文档整体标签，也不是情感分类。'),
        ('必须填写','has_need_gold：0/1/uncertain；正例补 need_type_gold；填写真实 annotator 和 review_date。'),
        ('需求范围','实际痛点（太甜、排队久等）也算1；期望、建议、未满足算需求；普通好评、玩笑、无具体诉求不自动算需求。'),
        ('疑难','填 uncertain 并写 uncertainty_reason；不要强行猜测。负例 need_type_gold 留空。'),
        ('分类值','need_type_gold 使用 痛点/期望/建议/未满足。多种并存选主类型并在 notes 记录。'),
        ('不填主题','本轮是需求二分类确认，不要求 topic_label_gold，也不继承旧主题充当模型结果。'),
        ('填写顺序','已将原300条中的单句文档优先排列；随后为多句文档及旧400中霸王茶姬品牌的逐字匹配摘录所覆盖的整句。'),
        ('资料限制','旧300条已有文档级人工确认和AI辅助历史，本表最终标签全部留空；旧标签不作为句子答案。'),
        ('上下文','只标目标句；缺上下文不能判断时填 uncertain。不要修改句子、ID及偏移。来源追溯留在 management。'),
        ('数据版本','候选未纳入任何训练/开发集；回收后另建v2，重查讨论串、重复文本和近重复，原v1不改。'),
        ('测试隔离','本表不含预留独立测试讨论组；不要打开测试标注表用于本轮实验。')]
    packet(out/'霸王茶姬_句子级需求_待人工确认.xlsx',rows,'霸王茶姬句子级复核候选（未确认）',instructions)
    write_csv(out/'management/candidate_master.csv',SOURCE_FIELDS+LABEL_FIELDS,rows)
    write_csv(out/'management/candidate_provenance.csv',list(management[0]),management)
    write_csv(out/'management/source_decisions.csv',list(decisions[0]),decisions)
    dump(out/'management/source_claims_preserved.json',claims);dump(out/'management/source_reconciliation_issues.json',issues)
    write_csv(out/'management/near_duplicate_pairs.csv',['sentence_id_a','sentence_id_b','kind','similarity','scope','resolution'],pairrows)
    w=Workbook();s=w.active;s.title='原文差异核对'
    fields=['review_id','doc_id','original_excerpt','canonical_text','preparation_reason','human_source_resolution','reviewer','review_date']
    s.append(fields)
    for issue in issues:
        s.append([issue.get(k,'') for k in fields])
        for cell in s[s.max_row]:
            if isinstance(cell.value,str):cell.data_type='s'
            cell.alignment=Alignment(wrap_text=True,vertical='top')
        s.row_dimensions[s.max_row].height=90
    for i in range(1,len(fields)+1):s.column_dimensions[get_column_letter(i)].width=70 if i in [3,4] else 28
    s.freeze_panes='C2';s.auto_filter.ref=s.dimensions
    w.save(out/'management/旧来源差异_8条摘录及1条无有效句.xlsx');w.close()
    # Preserve original full legacy audit unchanged; none of the old400 promoted to new gold.
    for name in ['legacy400_preserved.json','bawang300_preserved.json']:
        shutil.copy2(old/'review'/name,out/'management'/name)
    legacy_audit={'total_400':len(legacy),'brand_counts':dict(collections.Counter(r['brand_primary'] for r in legacy)),
        'review_status_counts':dict(collections.Counter(r['review_status'] for r in legacy)),
        'exclusion_flag_counts_overlapping':dict(collections.Counter(reason for r in legacy for reason in r['exclusion_reasons'])),
        'new_gold_automatically_admitted':0}
    dump(out/'management/legacy400_audit.json',legacy_audit)
    summary={'prepared_at':datetime.now().isoformat(),'source_bawang_documents':len(bw),'source_bawang_doc_label_counts':dict(collections.Counter(r['has_need'] for r in bw)),
        'legacy400_bawang_records':sum(r['brand_primary']=='霸王茶姬' for r in legacy),
        'candidate_sentences_requiring_human_confirmation':len(rows),'selected_source_occurrences':len(claims),'deduplicated_occurrences':len(claims)-len(rows),
        'priority_counts':dict(collections.Counter(str(r['priority']) for r in management)),
        'source_problem_records':len(issues),'source_problem_reason_counts':dict(collections.Counter(r['preparation_reason'] for r in issues)),
        'existing_group_relation_counts':dict(collections.Counter(r['current_group_split_relation'] for r in management)),
        'near_duplicate_pair_scopes':dict(collections.Counter(r['scope'] for r in pairrows)),
        'reserved_test_group_overlap':0,'final_labels_blank':True,'new_gold_rows':0,'current_train_dev_unchanged':True,
        'source_of_canonical_text':'frozen oldrun legacy700_review_queue.csv canonical_text; no blind test targets opened',
        'data_limitations':'historically exposed single-human AI-assisted source; not independent blind test. Conservative giant corpus group retained; investigate template bridges before any v2 split.',
        'input_hashes':{str(p.relative_to(ROOT)):sha(p) for p in [old/'review/legacy700_review_queue.csv',old/'review/legacy400_preserved.json',old/'review/bawang300_preserved.json',old/'data/all365_with_provenance.csv',ROOT/'annotation/needs_experiment_20261209/management/group_reservations.csv']}}
    assert frozen_check(old)==frozen
    dump(out/'summary.json',summary)
    dump(out/'artifact_sha256.json',{str(p.relative_to(out)):sha(p) for p in sorted(out.rglob('*')) if p.is_file()})
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()