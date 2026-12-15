"""Validate human needs annotations; assemble gold only after independent review.
No model training, prediction or test-set tuning. See packet 开始标注.md.
"""
import argparse
import collections
import csv
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from prepare_annotation import SOURCE_FIELDS, LABEL_FIELDS, read_csv, write_csv, sha

FINAL_FIELDS = ['final_label','final_type','adjudicator','adjudication_date','adjudication_reason']
JUDGE_FIELDS = SOURCE_FIELDS + ['label_A','label_B','type_A','type_B','annotator_A','annotator_B','date_A','date_B'] + FINAL_FIELDS
TYPES = {'','痛点','期望','未满足','建议'}


def value(v):
    if v is None:return ''
    if isinstance(v,(datetime,date)):return v.date().isoformat() if isinstance(v,datetime) else v.isoformat()
    return str(v)


def table(path, sheet='标注'):
    w=load_workbook(path,data_only=False)
    if sheet not in w.sheetnames:raise ValueError(f'{Path(path).name}: 缺少工作表 {sheet}')
    s=w[sheet]; rows=list(s.iter_rows())
    header=[value(c.value) for c in rows[0]]
    if len(header)!=len(set(header)):raise ValueError('重复列名')
    result=[]
    for cells in rows[1:]:
        if not any(c.value is not None for c in cells):continue
        if any(c.data_type=='f' for c in cells):raise ValueError(f'{Path(path).name}: 第{cells[0].row}行存在公式')
        result.append(dict(zip(header,[value(c.value) for c in cells])))
    w.close()
    return header,result


def identity(name):
    return bool(name.strip()) and name==name.strip() and not any(k in name.lower() for k in ['待填','未填','unknown','chatgpt','claude','人工确认待','ai预'])


def valid_date(v):
    try:return date.fromisoformat(v).isoformat()==v and date.fromisoformat(v)<=date.today()
    except ValueError:return False


def validate(rows,master,fields=LABEL_FIELDS):
    """Fail closed: neither partial nor changed-source data can become gold."""
    errors=[]; by={}
    for row in rows:
        sid=row.get('sentence_id','')
        if sid in by:errors.append(f'{sid}: 重复ID')
        by[sid]=row
        if sid not in master:errors.append(f'{sid}: 非本批次ID');continue
        for key in SOURCE_FIELDS:
            if row.get(key,'')!=value(master[sid][key]):errors.append(f'{sid}: 原始字段 {key} 被改动')
        for key in fields:
            if key not in row:errors.append(f'{sid}: 缺少列 {key}')
        label=row.get('has_need_gold','')
        if label not in {'0','1','uncertain'}:errors.append(f'{sid}: 标签缺失或非法')
        if row.get('need_type_gold','') not in TYPES:errors.append(f'{sid}: 类型非法')
        if label!='1' and row.get('need_type_gold',''):errors.append(f'{sid}: 非正例应清空类型')
        if label=='uncertain' and not row.get('uncertainty_reason','').strip():errors.append(f'{sid}: uncertain缺少理由')
        if not identity(row.get('annotator','')):errors.append(f'{sid}: 需填写人工姓名')
        if not valid_date(row.get('review_date','')):errors.append(f'{sid}: 日期需为有效YYYY-MM-DD且不在未来')
    if set(by)!=set(master):errors.append(f'ID集合不一致: 缺少{len(set(master)-set(by))}，额外{len(set(by)-set(master))}')
    if errors:raise ValueError('\n'.join(errors[:30])+f'\n共{len(errors)}项错误；未导出gold。')
    return by


def agreement(a,b):
    ids=list(a)
    decisive=[sid for sid in ids if a[sid]['has_need_gold'] in {'0','1'} and b[sid]['has_need_gold'] in {'0','1'}]
    n=len(decisive);same=sum(a[s]['has_need_gold']==b[s]['has_need_gold'] for s in decisive)
    pa=sum(a[s]['has_need_gold']=='1' for s in decisive)/n if n else None
    pb=sum(b[s]['has_need_gold']=='1' for s in decisive)/n if n else None
    po=same/n if n else None;pe=pa*pb+(1-pa)*(1-pb) if n else None
    return {'all_count':len(ids),'both_decisive_count':n,'both_decisive_coverage':n/len(ids) if ids else 0,'binary_agreement_on_both_decisive':po,'cohen_kappa_on_both_decisive':(po-pe)/(1-pe) if n and pe<1 else None,'uncertain_either_count':len(ids)-n,'binary_disagreement_count':n-same,'interpretation':'人工标注一致性，不是需求模型准确率/F1；kappa在样本为空或期望一致率=1时未定义'}


def compare(a,b,master):
    validate(list(a.values()),master);validate(list(b.values()),master)
    if {r['annotator'] for r in a.values()} & {r['annotator'] for r in b.values()}:
        raise ValueError('A/B标注员姓名集合重合，需要两位不同的人独立标注。')
    agreed=[];pending=[]
    for sid,source in master.items():
        x,y=a[sid],b[sid]; lx,ly=x['has_need_gold'],y['has_need_gold']
        base={k:value(source[k]) for k in SOURCE_FIELDS}
        base.update(label_A=lx,label_B=ly,type_A=x['need_type_gold'],type_B=y['need_type_gold'],annotator_A=x['annotator'],annotator_B=y['annotator'],date_A=x['review_date'],date_B=y['review_date'])
        if lx==ly and lx in {'0','1'}:
            base.update(final_label=lx,final_type=x['need_type_gold'] if lx=='1' and x['need_type_gold']==y['need_type_gold'] else '',resolution='independent_agreement',adjudicator='',adjudication_date='',adjudication_reason='')
            agreed.append(base)
        else:pending.append(base)
    return agreed,pending,agreement(a,b)


def adjudication_packet(path,rows):
    w=Workbook();s=w.active;s.title='仲裁';s.append(JUDGE_FIELDS)
    for r in rows:
        s.append([r.get(k,'') for k in JUDGE_FIELDS])
        for c in s[s.max_row]:
            if isinstance(c.value,str):c.data_type='s'
            c.alignment=Alignment(wrap_text=True,vertical='top')
        s.row_dimensions[s.max_row].height=80
    for i,k in enumerate(JUDGE_FIELDS,1):
        from openpyxl.utils import get_column_letter
        s.column_dimensions[get_column_letter(i)].width=65 if k=='sentence_text' else 24
    s.freeze_panes='G2'
    v=DataValidation(type='list',formula1='"0,1,uncertain"');s.add_data_validation(v)
    col=JUDGE_FIELDS.index('final_label')+1
    if rows:v.add(f'{get_column_letter(col)}2:{get_column_letter(col)}{len(rows)+1}')
    w.save(path)


def resolve(agreed,pending,judgments):
    expected={r['sentence_id']:r for r in pending};seen=set();result=list(agreed)
    if len(judgments)!=len(expected):raise ValueError('仲裁行数不匹配')
    for r in judgments:
        sid=r.get('sentence_id','')
        if sid not in expected or sid in seen:raise ValueError('仲裁ID缺少/重复/额外')
        seen.add(sid);original=expected[sid]
        for k in JUDGE_FIELDS:
            if k not in FINAL_FIELDS and r.get(k,'')!=value(original[k]):raise ValueError(f'{sid}: 仲裁源字段 {k} 被更改')
        if r.get('final_label') not in {'0','1','uncertain'}:raise ValueError(f'{sid}: 仲裁标签缺失')
        if r.get('final_type','') not in TYPES or (r['final_label']!='1' and r.get('final_type','')):raise ValueError('仲裁类型错误')
        judge=r.get('adjudicator','')
        if not identity(judge) or judge in {r['annotator_A'],r['annotator_B']}:raise ValueError('分歧需第三位人工仲裁者填写姓名')
        if not valid_date(r.get('adjudication_date','')) or not r.get('adjudication_reason','').strip():raise ValueError('仲裁需有效日期及理由')
        result.append(dict(r,resolution='human_adjudication'))
    return result


def checked_master(packet,name):
    m=json.loads((packet/'management/manifest.json').read_text(encoding='utf-8'))
    path=packet/'management'/name
    if sha(path)!=m['artifact_sha256'][f'management/{name}']:raise ValueError('master哈希与抽样时不符，停止')
    if sha(packet/'management/group_reservations.csv')!=m['artifact_sha256']['management/group_reservations.csv']:raise ValueError('预留组清单被改动')
    rows=read_csv(path)
    return {r['sentence_id']:r for r in rows}


def json_write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--packet',type=Path,default=Path('annotation/needs_experiment_20261209'))
    sub=p.add_subparsers(dest='command',required=True)
    s=sub.add_parser('supplement');s.add_argument('--files',nargs='+',type=Path,required=True);s.add_argument('--out',type=Path,required=True)
    s=sub.add_parser('compare');s.add_argument('--a',type=Path,required=True);s.add_argument('--b',type=Path,required=True);s.add_argument('--out',type=Path,required=True)
    s=sub.add_parser('finalize');s.add_argument('--review',type=Path,required=True);s.add_argument('--adjudicated',type=Path,required=True);s.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    if args.out.exists():raise FileExistsError('输出目录已存在，拒绝覆盖；请使用新的回收目录。')
    if args.command=='supplement':
        master=checked_master(args.packet,'train_dev_master.csv');rows=[]
        for path in args.files:rows.extend(table(path)[1])
        valid=validate(rows,master)
        counts={b:collections.Counter(r['has_need_gold'] for r in rows if r['brand_primary']==b) for b in sorted({r['brand_primary'] for r in rows})}
        report={'annotation_only':True,'counts_by_brand':{b:dict(c) for b,c in counts.items()},'negative_deficit_to_50_each':{b:max(0,50-c['0']) for b,c in counts.items()},'uncertain_excluded':sum(r['has_need_gold']=='uncertain' for r in rows),'input_hashes':{str(f):sha(f) for f in args.files},'status':'human_entered_labels; signatures not independently identity-verified; train/dev split still required'}
        args.out.mkdir(parents=True)
        write_csv(args.out/'train_dev_reviewed.csv',SOURCE_FIELDS+LABEL_FIELDS,list(valid.values()))
        write_csv(args.out/'train_dev_binary_labels.csv',SOURCE_FIELDS+LABEL_FIELDS,[r for r in valid.values() if r['has_need_gold'] in {'0','1'}])
        json_write(args.out/'report.json',report)
    elif args.command=='compare':
        master=checked_master(args.packet,'test_master.csv');a=validate(table(args.a)[1],master);b=validate(table(args.b)[1],master)
        agreed,pending,stats=compare(a,b,master)
        ledger={'agreed':agreed,'pending':pending,'agreement':stats,'master_sha256':sha(args.packet/'management/test_master.csv'),'input_hashes':{str(args.a):sha(args.a),str(args.b):sha(args.b)},'annotations_A':list(a.values()),'annotations_B':list(b.values())}
        args.out.mkdir(parents=True)
        adjudication_packet(args.out/'分歧仲裁.xlsx',pending)
        json_write(args.out/'review_ledger.json',ledger)
        json_write(args.out/'review_summary.json',dict(stats,agreed_count=len(agreed),pending_count=len(pending),test_gold_available=False))
        json_write(args.out/'integrity.json',{'review_ledger_sha256':sha(args.out/'review_ledger.json')})
        report={'agreed':len(agreed),'pending':len(pending),'test_gold_available':False}
    else:
        master=checked_master(args.packet,'test_master.csv')
        integrity=json.loads((args.review/'integrity.json').read_text(encoding='utf-8'));lp=args.review/'review_ledger.json'
        if sha(lp)!=integrity['review_ledger_sha256']:raise ValueError('回收记录哈希不一致')
        ledger=json.loads(lp.read_text(encoding='utf-8'))
        if sha(args.packet/'management/test_master.csv')!=ledger['master_sha256']:raise ValueError('测试批次不一致')
        a=validate(ledger['annotations_A'],master);b=validate(ledger['annotations_B'],master)
        agreed,pending,_=compare(a,b,master)
        if agreed!=ledger['agreed'] or pending!=ledger['pending']:raise ValueError('回收记录重算不一致')
        rows=resolve(agreed,pending,table(args.adjudicated,'仲裁')[1]);decisive=[r for r in rows if r['final_label'] in {'0','1'}]
        fields=JUDGE_FIELDS+['resolution']
        report={'reserved_count':len(master),'gold_count':len(decisive),'excluded_uncertain':len(rows)-len(decisive),'coverage':len(decisive)/len(master),'class_counts':dict(collections.Counter(r['final_label'] for r in decisive)),'by_brand':{brand:dict(collections.Counter(r['final_label'] for r in rows if r['brand_primary']==brand)) for brand in sorted({r['brand_primary'] for r in rows})},'adjudicated_sha256':sha(args.adjudicated),'review_ledger_sha256':sha(lp),'gold_status':'frozen_human_annotations; no model evaluation performed','limits':'File hashes prevent accidental changes, not access control; independence depends on real human procedure. Any future sample exclusion must be reported, not silently replaced.'}
        args.out.mkdir(parents=True)
        write_csv(args.out/'test_all_resolutions.csv',fields,rows)
        write_csv(args.out/'test_gold.csv',fields,decisive)
        write_csv(args.out/'test_inputs.csv',SOURCE_FIELDS,decisive)
        json_write(args.out/'freeze_report.json',report)
        json_write(args.out/'freeze_hashes.json',{f.name:sha(f) for f in args.out.iterdir() if f.is_file()})
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
