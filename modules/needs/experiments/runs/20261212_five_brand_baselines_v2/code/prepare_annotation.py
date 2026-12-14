"""Prepare needs annotation packets without inventing labels or training models.
Run from project root: python -X utf8 modules/needs/experiments/prepare_annotation.py
"""
import argparse
import collections
import csv
import hashlib
import json
import random
import re
from datetime import date
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[3]
BRANDS = ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']
SUPPLEMENT_BRANDS = [b for b in BRANDS if b != '霸王茶姬']
VERSION = 'needs_sentence_v1'
BOUNDARY = re.compile(r'[。！？!?；;\r\n]+[”’」』）】]*')
SOURCE_FIELDS = ['sentence_id','doc_id','note_id','group_id','brand_primary','sentence_text','start_char','end_char']
LABEL_FIELDS = ['has_need_gold','need_type_gold','uncertainty_reason','annotator','review_date','notes']
ALL_FIELDS = SOURCE_FIELDS + LABEL_FIELDS
BOUNDARY_CUES = re.compile(r'不.{0,3}(?:失眠|太甜|太贵|难喝)|没有.{0,3}(?:失眠|不适)|想喝|好想|请问|怎么|多少|几分糖|好喝|不苦|不甜|不是|能不能')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with Path(path).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        w.writeheader(); w.writerows(rows)


def normalize(text):
    text=re.sub(r'\[[^\[\]\n]{1,25}R\]', '', str(text))
    return re.sub(r'[\W_]+','',text).casefold()


def sentence_spans(text):
    """Return literal offsets. Keep punctuation; never split on commas or decimal dots."""
    spans=[]; start=0
    for match in BOUNDARY.finditer(text):
        spans.append((start,match.end())); start=match.end()
    spans.append((start,len(text)))
    for lo,hi in spans:
        while lo<hi and text[lo].isspace():lo+=1
        while hi>lo and text[hi-1].isspace():hi-=1
        if lo<hi and len(normalize(text[lo:hi]))>=2:
            yield lo,hi,text[lo:hi]


class Groups:
    def __init__(self):self.p={}
    def find(self,k):
        self.p.setdefault(k,k)
        if self.p[k]!=k:self.p[k]=self.find(self.p[k])
        return self.p[k]
    def union(self,a,b):
        a,b=self.find(a),self.find(b)
        if a!=b:self.p[max(a,b)]=min(a,b)


class NearIndex:
    """Auditable conservative trigram screening, not semantic similarity certification."""
    def __init__(self):self.texts=[];self.postings=collections.defaultdict(set)
    @staticmethod
    def shingles(text):return {text[i:i+3] for i in range(len(text)-2)}
    def add(self,text):
        t=normalize(text)
        if len(t)<12:return
        ss=self.shingles(t);idx=len(self.texts);self.texts.append(ss)
        for sh in ss:self.postings[sh].add(idx)
    def similar(self,text,threshold=.8):
        t=normalize(text)
        if len(t)<12:return False
        ss=self.shingles(t);counts=collections.Counter()
        for sh in ss:counts.update(self.postings.get(sh,()))
        for idx,shared in counts.items():
            other=self.texts[idx]
            if shared/(len(ss)+len(other)-shared)>=threshold:return True
        return False


def packet(path, rows, title, instructions):
    w=Workbook();guide=w.active;guide.title='填写说明'
    guide.append(['项目','说明'])
    for key,value in instructions:guide.append([key,value])
    guide.column_dimensions['A'].width=20;guide.column_dimensions['B'].width=105
    for cells in guide.iter_rows():
        for c in cells:c.alignment=Alignment(wrap_text=True,vertical='top')
        guide.row_dimensions[cells[0].row].height=48
    s=w.create_sheet('标注');s.append(ALL_FIELDS)
    for row in rows:
        s.append([row.get(k,'') for k in ALL_FIELDS])
        for c in s[s.max_row]:
            if isinstance(c.value,str):c.data_type='s'
            c.alignment=Alignment(wrap_text=True,vertical='top')
        s.row_dimensions[s.max_row].height=72
    for k in SOURCE_FIELDS:
        idx=ALL_FIELDS.index(k)+1
        s.column_dimensions[get_column_letter(idx)].width=70 if k=='sentence_text' else 26
        if k in ['doc_id','note_id','group_id','start_char','end_char']:s.column_dimensions[get_column_letter(idx)].hidden=True
    for k in LABEL_FIELDS:s.column_dimensions[get_column_letter(ALL_FIELDS.index(k)+1)].width=22 if k not in ['uncertainty_reason','notes'] else 45
    for sh in w:
        for c in sh[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='275D52')
        sh.row_dimensions[1].height=30
    s.freeze_panes='G2';s.auto_filter.ref=s.dimensions
    for field,values in [('has_need_gold','0,1,uncertain'),('need_type_gold','痛点,期望,建议,未满足')]:
        dv=DataValidation(type='list',formula1='"'+values+'"',allow_blank=True)
        dv.showErrorMessage=True;dv.errorStyle='stop';dv.error='请使用下拉选项。'
        s.add_data_validation(dv);col=get_column_letter(ALL_FIELDS.index(field)+1);dv.add(f'{col}2:{col}{len(rows)+1}')
    w.properties.title=title
    w.save(path)
    check_book=load_workbook(path,read_only=True);check=check_book['标注']
    assert check.max_row==len(rows)+1
    for saved, original in zip(check.iter_rows(min_row=2,values_only=True),rows):
        for key,value in zip(ALL_FIELDS,saved):assert ('' if value is None else str(value))==str(original.get(key,''))
    check_book.close();w.close()


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',default='annotation/needs_experiment_20261209')
    ap.add_argument('--seed',type=int,default=2026)
    args=ap.parse_args();out=(ROOT/args.out).resolve()
    if not out.is_relative_to(ROOT):raise ValueError('Output must stay inside project.')
    if out.exists():raise FileExistsError('Packet already exists. Never overwrite annotation work.')
    docs_path=ROOT/'dataset/processed/documents.csv';docs=read_csv(docs_path);by={d['doc_id']:d for d in docs}
    groups=Groups();spans={};duplicates={};sentence_duplicates={}
    for d in docs:
        key=d['note_id'] or d['doc_id'];groups.find(key)
        t=normalize(d['text_clean'])
        if len(t)>=4:
            if t in duplicates:groups.union(key,duplicates[t])
            else:duplicates[t]=key
        ss=list(sentence_spans(d['text_clean']));spans[d['doc_id']]=ss
        for lo,hi,text in ss:
            t=normalize(text)
            if len(t)>=12:
                if t in sentence_duplicates:groups.union(key,sentence_duplicates[t])
                else:sentence_duplicates[t]=key
    doc_group={d['doc_id']:groups.find(d['note_id'] or d['doc_id']) for d in docs}
    # Conservatively exclude every existing annotation source, even blank pools, from blind test.
    exposed_ids=set();exposure_sources=[]
    files=sorted((ROOT/'annotation').rglob('*.csv'))+[ROOT/'modules/voice/experiment/labels_v2.csv',ROOT/'dataset/eval/recognition_sample_300.csv']
    for path in files:
        if path.exists():
            rows=read_csv(path);ids={r.get('doc_id','') for r in rows}&by.keys()
            if ids:
                exposed_ids.update(ids);exposure_sources.append({'path':str(path.relative_to(ROOT)),'sha256':sha(path),'known_doc_ids':len(ids)})
    assert {'D0001-01'} <= {r['sentence_id'] for r in read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv')}
    exposed_groups={doc_group[k] for k in exposed_ids}
    # Old positive excerpts are also indexed, including those from different cleaning versions.
    near=NearIndex();exposed_text=set()
    for d in docs:
        if doc_group[d['doc_id']] in exposed_groups:
            for lo,hi,text in spans[d['doc_id']]:
                near.add(text);exposed_text.add(normalize(text))
    for r in read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv'):
        near.add(r['need_sentence']);exposed_text.add(normalize(r['need_sentence']))
    eligible=lambda d:d['brand_primary'] in BRANDS and all(d.get(k)=='0' for k in ['is_low_info','is_dup_text','is_ad','is_official']) and len(d['text_clean'])>=10 and bool(spans[d['doc_id']])
    rng=random.Random(args.seed)
    supp=[];supp_info={};used_groups=set();used_text=set()
    pool=read_csv(ROOT/'annotation/sentiment_pool_1000.csv')+read_csv(ROOT/'annotation/comparison_pool_500.csv')+read_csv(ROOT/'annotation/need_pool_600.csv')
    pool_ids={r['doc_id'] for r in pool}
    old_ids={r['doc_id'] for r in read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv')}|{r['doc_id'] for r in read_csv(ROOT/'annotation/annotated/霸王茶姬_300.csv')}
    def record(d,span,prefix):
        lo,hi,text=span
        return dict(zip(SOURCE_FIELDS,[f'{prefix}_{d["doc_id"]}_{lo}_{hi}',d['doc_id'],d['note_id'],doc_group[d['doc_id']],d['brand_primary'],text,lo,hi]))
    for brand in SUPPLEMENT_BRANDS:
        candidates=[d for d in docs if d['doc_id'] in pool_ids and d['doc_id'] not in old_ids and d['brand_primary']==brand and eligible(d)]
        rng.shuffle(candidates)
        fallback=[d for d in docs if d['doc_id'] not in pool_ids|old_ids and doc_group[d['doc_id']] in exposed_groups and d['brand_primary']==brand and eligible(d)]
        rng.shuffle(fallback);candidates+=fallback;selected=[]
        for stratum in ['boundary','random']:
            target=40 if stratum=='boundary' else 80-len(selected)
            for d in candidates:
                if len([v for v in selected if v[1]==stratum])>=target:break
                gid=doc_group[d['doc_id']]
                if gid in used_groups:continue
                choices=[s for s in spans[d['doc_id']] if normalize(s[2]) not in used_text and (stratum!='boundary' or BOUNDARY_CUES.search(s[2]))]
                if not choices:continue
                chosen=rng.choice(choices);r=record(d,chosen,'DEV')
                selected.append((r,stratum));used_groups.add(gid);used_text.add(normalize(chosen[2]));near.add(chosen[2])
            if len(selected)<80 and stratum=='random':raise ValueError(f'Insufficient groups for {brand}: {len(selected)} / 80')
        for row,stratum in selected:supp.append(row);supp_info[row['sentence_id']]={'sampling_stratum':stratum,'sampling_source':'existing_pool' if row['doc_id'] in pool_ids else 'other_doc_in_exposed_group','human_label':'unconfirmed','intended_use':'train_dev_only'}
    tests=[];test_groups=set();rejections=collections.Counter()
    for brand in BRANDS:
        candidates=[d for d in docs if d['brand_primary']==brand and eligible(d) and doc_group[d['doc_id']] not in exposed_groups|used_groups]
        rng.shuffle(candidates);chosen_count=0
        for d in candidates:
            gid=doc_group[d['doc_id']]
            if gid in test_groups:continue
            span=rng.choice(spans[d['doc_id']])  # One random sentence per sampled document, no needs cues.
            if normalize(span[2]) in used_text|exposed_text:rejections['exact_text']+=1;continue
            if near.similar(span[2]):rejections['trigram_jaccard_ge_0_8']+=1;continue
            row=record(d,span,'TEST');tests.append(row);test_groups.add(gid);used_text.add(normalize(span[2]));near.add(span[2]);chosen_count+=1
            if chosen_count==50:break
        if chosen_count!=50:raise ValueError(f'Insufficient unexposed groups for {brand}')
    assert len(supp)==320 and len(tests)==250
    assert not test_groups&exposed_groups and not test_groups&used_groups
    assert len({x['sentence_id'] for x in tests+supp})==570
    assert len(test_groups)==250 and len(used_groups)==320
    for row in supp+tests:assert by[row['doc_id']]['text_clean'][row['start_char']:row['end_char']]==row['sentence_text']
    out.mkdir(parents=True);(out/'train_dev').mkdir();(out/'blind_test').mkdir();(out/'management').mkdir()
    common=[('任务','逐句判断消费者需求，1=痛点/期望/建议/未满足；0=无需求；uncertain=句子自身不足以判断。'),('输入范围','只按目标句判断，不查标题、父评论或其他文件替本句补诉求。缺必要上下文填uncertain并说明。'),('字段','只填has_need_gold、need_type_gold、uncertainty_reason、annotator、review_date、notes；其他列不改。'),('需求类型','主实验只评二分类。has_need=1时类型可选；多类写notes，不强行只选一种。'),('规则','太甜/太贵/失眠等已发生痛点算1；纯想喝/纯夸赞/普通提问不自动算1；否定不等于痛点。'),('疑难','uncertain必须写uncertainty_reason；不要为了凑负例把真实需求标0。'),('签名','每行填写真实姓名与YYYY-MM-DD日期，不能由AI替人签名。')]
    for brand in SUPPLEMENT_BRANDS:
        packet(out/'train_dev'/f'{brand}_80句_需求补标.xlsx',[r for r in supp if r['brand_primary']==brand],'训练开发补标',common+[('样本性质','普通及边界候选，不保证是负例；所有标签空白，人工判0后才计入补齐负例。'),('用途','仅训练/开发，不可并入独立测试；每品牌希望获得至少50条确认负例，不足时再补标。')])
    first=list(tests);second=list(tests);random.Random(args.seed+1).shuffle(first);random.Random(args.seed+2).shuffle(second)
    blind_instructions=common+[('独立标注','A/B分别由两位不同的人标，不交流答案，不看预测，不使用AI代填；完成后交统筹。'),('测试保管','这是预留测试输入。标注时可以阅读，但开发规则/提示词/模型的人应避免查看和利用这些内容；建议交两位未参与D调参的组员。'),('不改样本','不可删除难例/换样；分歧由仲裁者依同版规范确认。仍无法判断标uncertain并保留覆盖率。'),('正式性','空白预留测试包尚非gold；双人回收和仲裁完成后才冻结可评测gold。')]
    packet(out/'blind_test/独立测试_标注员A.xlsx',first,'独立盲测A',blind_instructions)
    packet(out/'blind_test/独立测试_标注员B.xlsx',second,'独立盲测B',blind_instructions)
    write_csv(out/'management/train_dev_master.csv',SOURCE_FIELDS,supp)
    write_csv(out/'management/test_master.csv',SOURCE_FIELDS,tests)
    group_rows=[{'group_id':g,'reservation':'exposed_train_dev','source_doc_count':sum(doc_group[k]==g for k in exposed_ids)} for g in sorted(exposed_groups)]
    group_rows += [{'group_id':g,'reservation':'blind_test','source_doc_count':1} for g in sorted(test_groups)]
    write_csv(out/'management/group_reservations.csv',['group_id','reservation','source_doc_count'],group_rows)
    manifest={'packet_version':VERSION,'created_date':date.today().isoformat(),'seed':args.seed,'source':str(docs_path.relative_to(ROOT)),'source_sha256':sha(docs_path),'source_snapshot_docs':len(docs),'exposure_sources':exposure_sources,'exposed_doc_count':len(exposed_ids),'exposed_group_count':len(exposed_groups),'group_policy':'note_id union normalized full-document duplicates >=4 chars and exact sentences >=12 chars, across entire base','exact_duplicate_policy':'all normalized test sentences rejected if identical to any exposed-group sentence, old D400 excerpt, supplement sentence or earlier test sentence; any eligible length','near_duplicate_policy':'test sentences vs all sentences in exposed groups, old D400 excerpts, supplement sentences and earlier selected tests: normalized char trigram Jaccard >=0.8 rejected for >=12 chars; not semantic decontamination guarantee','eligibility':'brand among five; is_low_info/is_dup_text/is_ad/is_official=0; doc text>=10; target normalized>=2','supplement_count':len(supp),'supplement_by_brand':dict(collections.Counter(r['brand_primary'] for r in supp)),'supplement_strata':supp_info,'test_count':len(tests),'test_by_brand':dict(collections.Counter(r['brand_primary'] for r in tests)),'test_sampling':'brand-balanced 50 documents per brand, distinct connected discussion groups; one uniformly random eligible sentence per document; no need-cue/model-based class selection; finite sample not uniform across all platform sentences','test_group_overlap_with_exposed':0,'test_group_overlap_with_supplement':0,'test_near_duplicate_rejections':dict(rejections),'labels_prefilled':False,'human_confirmed_new_negatives':0,'test_gold_available':False,'future_split_rule':'all blind_test groups permanently excluded from future train/dev and prompt example selection; later merges must recheck grouping/duplicates','context_policy':'target sentence only; context-required => uncertain; no hidden context from developers','schema':ALL_FIELDS,'scope_limits':['brand attribution inherited from base may need auditing; do not alter source brand to invent gold','no semantic duplicate guarantee','not prospectively independent of undocumented external files or another member private dataset','no training, predictions, benchmark metrics, or test gold created']}
    manifest['artifact_sha256']={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file()}
    (out/'management/manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    summary={k:manifest[k] for k in ['supplement_count','supplement_by_brand','test_count','test_by_brand','exposed_doc_count','exposed_group_count','test_group_overlap_with_exposed','test_group_overlap_with_supplement','labels_prefilled','human_confirmed_new_negatives','test_gold_available']}
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
