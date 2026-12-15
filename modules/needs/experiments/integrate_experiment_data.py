"""Integrate human-reviewed needs data, quarantine legacy uncertainty, group split.
Never reads held-out test text/labels. Run from root; refuses output overwrite.
"""
import argparse
import collections
import json
import random
import re
import shutil
import sys
import platform
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook, load_workbook
from prepare_annotation import ROOT, SOURCE_FIELDS, LABEL_FIELDS, Groups, NearIndex, normalize, sentence_spans, read_csv, write_csv, sha
from collect_annotations import table, checked_master, validate, value

FIELDS=SOURCE_FIELDS+LABEL_FIELDS+['source_round','source_file','source_sha256','original_label','label_provenance','date_issue','experiment_group_id','split','exclusion_reason']
REVIEW_FIELDS=['review_id','source_dataset','doc_id','note_id','corpus_group_id','brand_primary','original_label','original_excerpt','canonical_text','original_annotator','original_review_status','review_reasons','proposed_target_only_not_gold','final_sentence_text','final_has_need','reviewer','review_date','review_notes']


def save_json(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def build_groups(docs):
    g=Groups();whole={};sent={}
    for d in docs:
        k=d['note_id'] or d['doc_id'];g.find(k);t=normalize(d['text_clean'])
        if len(t)>=4:
            if t in whole:g.union(k,whole[t])
            else:whole[t]=k
        for _,_,text in sentence_spans(d['text_clean']):
            t=normalize(text)
            if len(t)>=12:
                if t in sent:g.union(k,sent[t])
                else:sent[t]=k
    return {d['doc_id']:g.find(d['note_id'] or d['doc_id']) for d in docs}


def near_pairs(rows):
    index=NearIndex();mapping=[];pairs=[];exact={}
    for i,r in enumerate(rows):
        t=normalize(r['sentence_text'])
        if t in exact:pairs.append((exact[t],i,'normalized_exact',1.0))
        else:exact[t]=i
        if len(t)<12:continue
        ss=index.shingles(t);counts=collections.Counter()
        for sh in ss:counts.update(index.postings.get(sh,()))
        for idx,shared in counts.items():
            other=index.texts[idx];score=shared/(len(ss)+len(other)-shared)
            if score>=.8:pairs.append((mapping[idx],i,'char_trigram_jaccard',score))
        index.add(t);mapping.append(i)
    return pairs


def allocate_groups(rows,seed=20261211,dev_fraction=.25):
    """One deterministic seeded group allocation, balances counts without predictions."""
    groups=collections.defaultdict(list)
    for r in rows:groups[r['experiment_group_id']].append(r)
    total=collections.Counter((r['brand_primary'],r['has_need_gold']) for r in rows)
    target={k:v*dev_fraction for k,v in total.items()};dev=collections.Counter()
    ordered=list(groups);random.Random(seed).shuffle(ordered)
    # Larger groups first; seed resolves ties. No model labels/predictions used.
    ordered.sort(key=lambda k:-len(groups[k]));assignment={}
    def loss(c):return sum((c[k]-v)**2/max(1,v) for k,v in target.items())
    for gid in ordered:
        c=collections.Counter((r['brand_primary'],r['has_need_gold']) for r in groups[gid])
        if loss(dev+c)<loss(dev):assignment[gid]='dev';dev.update(c)
        else:assignment[gid]='train'
    for r in rows:r['split']=assignment[r['experiment_group_id']]
    return assignment


def counts(rows):
    result=[]
    for split in ['train','dev','excluded','all']:
        subset=rows if split=='all' else [r for r in rows if r['split']==split]
        for brand in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点','ALL']:
            rs=subset if brand=='ALL' else [r for r in subset if r['brand_primary']==brand]
            c=collections.Counter(r['has_need_gold'] for r in rs)
            result.append({'split':split,'brand':brand,'negative':c['0'],'positive':c['1'],'uncertain':c['uncertain'],'total':len(rs),'groups':len({r['experiment_group_id'] for r in rs})})
    return result


def read_bawang(path):
    w=load_workbook(path,read_only=True,data_only=False);s=w['300条标注'];cells=list(s.iter_rows());header=[value(c.value) for c in cells[0]]
    assert not any(c.data_type=='f' for row in cells for c in row)
    result=[dict(zip(header,[value(c.value) for c in row])) for row in cells[1:] if any(c.value is not None for c in row)];w.close()
    return result


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='modules/needs/experiments/runs/20261211_v1');args=ap.parse_args()
    out=(ROOT/args.out).resolve();assert out.is_relative_to(ROOT)
    if out.exists():raise FileExistsError('Run exists; preserve prior data and results.')
    sources=[];rows=[];snapshots=[]
    def track(path,role):
        path=Path(path);entry={'path':str(path),'sha256':sha(path),'role':role};sources.append(entry);return entry
    pack1=ROOT/'annotation/needs_experiment_20261209';pack2=ROOT/'annotation/needs_supplement_round2_20261211'
    first=pack1/'collected/train_dev_20261211_v1/train_dev_reviewed.csv';firstreport=json.loads((first.parent/'report.json').read_text(encoding='utf-8'))
    # Verify stored first-round snapshot, avoid silently using later spreadsheet edits.
    frozen_hash=json.loads((first.parent/'artifact_sha256.json').read_text(encoding='utf-8'))
    assert sha(first)==frozen_hash['train_dev_reviewed.csv'];old=read_csv(first);validate(old,checked_master(pack1,'train_dev_master.csv'));track(first,'round1 reviewed snapshot')
    for name in ['management/manifest.json','management/group_reservations.csv','management/train_dev_master.csv']:track(pack1/name,'round1 management')
    for path,digest in firstreport['input_hashes'].items():
        snapshot=first.parent/'原始回传备份'/Path(path).name;assert sha(snapshot)==digest;track(snapshot,'round1 original annotation snapshot');snapshots.append(snapshot)
    for r in old:
        sourcefile=next((f for f in firstreport['input_hashes'] if Path(f).name.startswith(r['brand_primary'])),None)
        assert sourcefile
        r.update(source_round='round1',source_file=sourcefile,source_sha256=firstreport['input_hashes'][sourcefile],original_label=r['has_need_gold'],label_provenance='human_reviewed_with_AI_assistance; single_annotator',date_issue='',experiment_group_id='',split='',exclusion_reason='');rows.append(r)
    second_master=checked_master(pack2,'train_dev_master.csv')
    for name in ['management/manifest.json','management/group_reservations.csv','management/train_dev_master.csv']:track(pack2/name,'round2 management')
    for brand,n in [('蜜雪冰城',30),('一点点',15)]:
        p=Path.home()/'Downloads'/f'{brand}_{n}句_第二轮需求补标.xlsx';_,rs=table(p);sub={k:v for k,v in second_master.items() if v['brand_primary']==brand};validate(rs,sub);entry=track(p,'round2 human-reviewed input');snapshots.append(p)
        for r in rs:r.update(source_round='round2',source_file=str(p),source_sha256=entry['sha256'],original_label=r['has_need_gold'],label_provenance='AI_prelabel_then_user_revised_and_confirmed; single_annotator',date_issue='review_date precedes packet creation; original retained by explicit user instruction',experiment_group_id='',split='',exclusion_reason='');rows.append(r)
    # Preserve original AI-prelabel records as provenance, never as extra gold rows.
    for b,n in [('蜜雪冰城',30),('一点点',15)]:
        p=ROOT/'annotation/review/第二轮45句_20261211_首次回传/原始回传备份'/f'{b}_{n}句_第二轮需求补标.xlsx';track(p,'round2 AI pending initial version');snapshots.append(p)
    assert len(rows)==365 and len({r['sentence_id'] for r in rows})==365
    documents=ROOT/'dataset/processed/documents.csv';track(documents,'canonical corpus');docs=read_csv(documents);by={d['doc_id']:d for d in docs};doc_groups=build_groups(docs)
    reservations=read_csv(pack1/'management/group_reservations.csv');testgroups={r['group_id'] for r in reservations if r['reservation']=='blind_test'}
    assert testgroups=={r['group_id'] for r in read_csv(pack2/'management/group_reservations.csv') if r['reservation']=='blind_test'}
    for r in rows:
        d=by[r['doc_id']];assert d['text_clean'][int(r['start_char']):int(r['end_char'])]==r['sentence_text'];assert doc_groups[r['doc_id']]==r['group_id'];assert r['group_id'] not in testgroups
    pairs=near_pairs(rows);clusters=Groups()
    for r in rows:clusters.find(r['group_id'])
    for i,j,_,_ in pairs:clusters.union(rows[i]['group_id'],rows[j]['group_id'])
    for r in rows:r['experiment_group_id']=clusters.find(r['group_id'])
    # Direct exact/near pair disagreement is quarantined conservatively for this run.
    conflict_ids=set();conflicts=[]
    for i,j,kind,score in pairs:
        a,b=rows[i],rows[j]
        if a['has_need_gold'] in {'0','1'} and b['has_need_gold'] in {'0','1'} and a['has_need_gold']!=b['has_need_gold']:
            conflict_ids.update([a['sentence_id'],b['sentence_id']]);conflicts.append({'id_a':a['sentence_id'],'id_b':b['sentence_id'],'label_a':a['has_need_gold'],'label_b':b['has_need_gold'],'match':kind,'similarity':score,'resolution':'quarantine both; no automatic label rewrite'})
    seen={}
    for r in rows:
        reasons=[]
        if r['has_need_gold']=='uncertain':reasons.append('uncertain_not_binary_gold')
        if r['sentence_id'] in conflict_ids:reasons.append('duplicate_pair_label_conflict_pending_review')
        t=normalize(r['sentence_text'])
        if r['has_need_gold'] in {'0','1'} and r['sentence_id'] not in conflict_ids:
            if t in seen:reasons.append('normalized_exact_duplicate_keep_first')
            else:seen[t]=r['sentence_id']
        r['exclusion_reason']='|'.join(reasons)
        if reasons:r['split']='excluded'
    usable=[r for r in rows if not r['exclusion_reason']];allocate_groups(usable)
    assert {r['experiment_group_id'] for r in usable if r['split']=='train'}.isdisjoint(r['experiment_group_id'] for r in usable if r['split']=='dev')
    for i,j,_,_ in pairs:
        if rows[i]['split'] in {'train','dev'} and rows[j]['split'] in {'train','dev'}:assert rows[i]['split']==rows[j]['split']
    train=[r for r in usable if r['split']=='train'];dev=[r for r in usable if r['split']=='dev']
    assert {r['has_need_gold'] for r in train}=={'0','1'} and {r['has_need_gold'] for r in dev}=={'0','1'}
    # Legacy audits: old source claims are preserved; never infer new human approval.
    legacy_path=ROOT/'annotation/need_sentences_400_confirmed.csv';track(legacy_path,'legacy400');legacy=read_csv(legacy_path);review=[]
    old_counts=collections.Counter();legacy_data=[]
    for r in legacy:
        d=by.get(r['doc_id']);reasons=['legacy_sentence_confirmation_and_target_input_need_named_recheck'];text=d['text_clean'] if d else '';quote=r['need_sentence']
        if not d:reasons.append('missing_canonical_doc')
        if quote not in text:reasons.append('excerpt_not_literal_in_current_text_clean')
        if r['text']!=text:reasons.append('stored_full_text_differs_from_current_text_clean')
        if '姓名未填' in r['annotator'] or not r['annotator']:reasons.append('reviewer_identity_not_recorded')
        if '原表标签' in r['review_status']:reasons.append('historical_confirmation_scope_unspecified')
        if re.search('待人工|待本人|待复核',r['notes']):reasons.append('original_notes_contain_pending_review')
        if d and d.get('is_official')=='1':reasons.append('official_source_not_current_consumer_sampling_policy')
        gid=doc_groups.get(r['doc_id'],'')
        if gid in testgroups:reasons.append('reserved_test_group_excluded')
        for reason in reasons:old_counts[reason]+=1
        item=dict(zip(REVIEW_FIELDS,[r['sentence_id'],'legacy400',r['doc_id'],d['note_id'] if d else '',gid,r['brand_primary'],'1',quote,text,r['annotator'],r['review_status'],'|'.join(reasons),quote if quote in text else '','','','','','']))
        review.append(item);legacy_data.append(dict(r,exclusion_reasons=reasons,canonical_group_id=gid))
    preferred=Path.home()/'Downloads/霸王茶姬_300_黄俊乐_纯净版.xlsx'
    fallback=Path.home()/'Downloads/霸王茶姬_300_第158至300条_AI补全复核_待人工确认.xlsx'
    bwpath=preferred if preferred.exists() else fallback;bw=read_bawang(bwpath);track(bwpath,'human-confirmed doc-level300');snapshots.append(bwpath);assert len(bw)==300
    # Compare any renamed copy, report differences without silently replacing source.
    renamed=Path.home()/'Downloads/霸王茶姬_300.xlsx';version_comparison={'preferred_missing':not preferred.exists(),'used':str(bwpath),'prior_user_return_hash_match':sha(bwpath)=='fb475607d6a067d4ab1937667d3b101141fd6fd472d6254cac04d6d55b6f6e7e'}
    if renamed.exists():
        track(renamed,'alternate renamed doc300');other=read_bawang(renamed);a={r['doc_id']:r for r in bw};b={r['doc_id']:r for r in other};version_comparison.update(alternate_sha256=sha(renamed),same_id_set=set(a)==set(b),changed_need_fields=[{'doc_id':k,'fields':[f for f in ['has_need','need_sentence','need_type_gold','topic_label_gold','annotator'] if a[k].get(f)!=b[k].get(f)]} for k in a.keys()&b.keys() if any(a[k].get(f)!=b[k].get(f) for f in ['has_need','need_sentence','need_type_gold','topic_label_gold','annotator'])])
    bwflags=collections.Counter();bw_detail=[]
    for i,r in enumerate(bw,1):
        d=by.get(r['doc_id']);text=d['text_clean'] if d else '';quote=r['need_sentence'];gid=doc_groups.get(r['doc_id'],'');spans=list(sentence_spans(text))
        reasons=['document_gold_not_confirmed_for_target_sentence_input']
        if r['has_need']=='0':reasons.append('negative_document_not_automatically_sentence_gold')
        else:reasons.append('positive_excerpt_requires_sentence_boundary_and_context_review')
        if not d:reasons.append('missing_canonical_doc')
        if r['text_clean']!=text:reasons.append('stored_text_differs_from_current_text_clean')
        if quote and quote not in text:reasons.append('excerpt_not_literal_in_current_text_clean')
        if len(spans)!=1:reasons.append('document_has_multiple_or_no_eligible_sentences')
        if gid in testgroups:reasons.append('reserved_test_group_excluded')
        for reason in reasons:bwflags[reason]+=1
        proposed=quote if quote and quote in text else (spans[0][2] if len(spans)==1 else '')
        review.append(dict(zip(REVIEW_FIELDS,[f'BW300_{i:03d}','bawang300',r['doc_id'],d['note_id'] if d else '',gid,r['brand_primary'],r['has_need'],quote,text,r['annotator'],'user-confirmed document labels; AI-assisted','|'.join(reasons),proposed,'','','','',''])))
        bw_detail.append(dict(r,eligible_target_span_count=len(spans),exclusion_reasons=reasons,canonical_group_id=gid))
    # Source conflicts/overlaps include retained uncertain and quarantined legacy.
    def overlap(a,b):
        ai={r['doc_id'] for r in a};bi={r['doc_id'] for r in b};ag={doc_groups.get(k,k) for k in ai};bg={doc_groups.get(k,k) for k in bi}
        return {'same_doc_count':len(ai&bi),'same_corpus_group_count':len(ag&bg)}
    overlaps={'new365_vs_legacy400':overlap(rows,legacy),'new365_vs_bawang300':overlap(rows,bw),'legacy400_vs_bawang300':overlap(legacy,bw)}
    cross_conflicts=[]
    for a in rows:
        for b in legacy:
            if normalize(a['sentence_text'])==normalize(b['need_sentence']) and a['has_need_gold']=='0':cross_conflicts.append({'kind':'new_negative_equals_legacy_positive','new_id':a['sentence_id'],'legacy_id':b['sentence_id']})
        for b in bw:
            if a['doc_id']==b['doc_id'] and a['has_need_gold']=='1' and b['has_need']=='0':cross_conflicts.append({'kind':'new_positive_in_negative_document','new_id':a['sentence_id'],'legacy_doc_id':b['doc_id']})
    out.mkdir(parents=True);(out/'data').mkdir();(out/'review').mkdir();(out/'provenance').mkdir();(out/'snapshots').mkdir()
    write_csv(out/'data/all365_with_provenance.csv',FIELDS,rows)
    for name,rs in [('train',train),('dev',dev),('excluded',[r for r in rows if r['split']=='excluded'])]:write_csv(out/f'data/{name}.csv',FIELDS,rs)
    write_csv(out/'review/legacy700_review_queue.csv',REVIEW_FIELDS,review)
    save_json(out/'review/legacy400_preserved.json',legacy_data);save_json(out/'review/bawang300_preserved.json',bw_detail)
    save_json(out/'review/duplicate_label_conflicts.json',conflicts);save_json(out/'review/source_conflicts.json',cross_conflicts)
    save_json(out/'review/bawang_version_comparison.json',version_comparison)
    write_csv(out/'data/counts_by_brand_split.csv',['split','brand','negative','positive','uncertain','total','groups'],counts(rows))
    write_csv(out/'data/group_assignments.csv',['experiment_group_id','split','member_count'],[{'experiment_group_id':g,'split':v,'member_count':sum(r['experiment_group_id']==g for r in usable)} for g,v in sorted({r['experiment_group_id']:r['split'] for r in usable}.items())])
    save_json(out/'data/near_duplicate_pairs.json',[{'id_a':rows[i]['sentence_id'],'id_b':rows[j]['sentence_id'],'match':k,'similarity':score} for i,j,k,score in pairs])
    # Compact Excel review sheets, original labels explicitly not promoted to gold.
    w=Workbook();w.remove(w.active)
    for name,dataset in [('旧400待复核','legacy400'),('霸王300待句级确认','bawang300')]:
        s=w.create_sheet(name);s.append(REVIEW_FIELDS)
        for r in review:
            if r['source_dataset']==dataset:
                s.append([r.get(k,'') for k in REVIEW_FIELDS])
                for c in s[s.max_row]:
                    if isinstance(c.value,str):c.data_type='s'
        s.freeze_panes='H2';s.auto_filter.ref=s.dimensions
        for col,width in [('A',20),('B',18),('C',35),('F',16),('H',70),('I',80),('L',90),('M',70),('N',70)]:s.column_dimensions[col].width=width
    w.save(out/'review/旧数据句子级复核清单.xlsx');w.close()
    for i,p in enumerate(snapshots):shutil.copy2(p,out/'snapshots'/f'{i:02d}_{p.name}')
    shutil.copy2(Path(__file__),out/'provenance/integrate_experiment_data.py')
    save_json(out/'provenance/sources.json',sources)
    summary={'created_at':datetime.now().isoformat(),'task':'sentence_text only binary need presence across brands; pain/expectation/advice/unmet; source brand not target-owner gold','seed':20261211,'split_policy':'deterministic grouped approx75/25 stratified brand/label objective, no predictions; whole note/fulltext/exact-sentence connected groups plus new365 near>=.8 merged; future additions require new split version','input_counts':dict(collections.Counter(r['has_need_gold'] for r in rows)),'train_count':len(train),'dev_count':len(dev),'excluded_count':365-len(usable),'exclusion_reasons':dict(collections.Counter(reason for r in rows for reason in r['exclusion_reason'].split('|') if reason)),'counts_by_brand_split':counts(rows),'legacy400_excluded':len(legacy),'legacy400_flags':dict(old_counts),'bawang300_excluded':len(bw),'bawang_doc_labels':dict(collections.Counter(r['has_need'] for r in bw)),'bawang300_flags':dict(bwflags),'legacy_review_count':len(review),'legacy_review_by_brand':dict(collections.Counter(r['brand_primary'] for r in review)),'bawang_source_versions':version_comparison,'overlaps':overlaps,'exact_or_near_pair_count':len(pairs),'new_label_conflict_count':len(conflicts),'cross_source_conflict_count':len(cross_conflicts),'train_dev_doc_overlap':len({r['doc_id'] for r in train}&{r['doc_id'] for r in dev}),'train_dev_note_overlap':len({r['note_id'] for r in train if r['note_id']}&{r['note_id'] for r in dev if r['note_id']}),'train_dev_experiment_group_overlap':len({r['experiment_group_id'] for r in train}&{r['experiment_group_id'] for r in dev}),'blind_test_group_overlap':len({r['group_id'] for r in rows}&testgroups),'blind_test_text_or_labels_read':False,'date_issue_policy':'round2 original2026-12-10 preserved, user explicitly instructed not to block; no dates forged','data_audit_passed_for_current_scope':True,'not_claimed':['no five-brand sentence coverage: 霸王 absent until legacy review','no independent human double annotation or adjudication','no representative population estimate from enrichment pools','no independent test score','no semantic decontamination guarantee'],'environment':{'python':sys.version,'platform':platform.platform()}}
    save_json(out/'data_summary.json',summary)
    for s in sources:assert sha(s['path'])==s['sha256'],'source mutated during run'
    save_json(out/'provenance/artifacts_sha256.json',{p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()})
    print(json.dumps({k:summary[k] for k in ['input_counts','train_count','dev_count','excluded_count','exclusion_reasons','legacy400_flags','bawang_doc_labels','bawang300_flags','overlaps','exact_or_near_pair_count','new_label_conflict_count','cross_source_conflict_count','train_dev_experiment_group_overlap','blind_test_group_overlap','data_audit_passed_for_current_scope']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
