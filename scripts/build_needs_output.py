"""Regenerate the needs module from 400 reviewed sentence-level annotations.

Run from the project root: python -I scripts/build_needs_output.py
Source: annotation/need_sentences_400_confirmed.csv
"""
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'annotation'/'need_sentences_400_confirmed.csv'
OUT=ROOT/'modules'/'needs'/'output'
OUT.mkdir(parents=True,exist_ok=True)

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def write_csv(filename,fields,rows):
    with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

rows=read_csv(SOURCE)
assert len(rows)==400 and len({r['sentence_id'] for r in rows})==400, 'Expected 400 distinct sentences'
assert all(r['need_sentence'] in r['text'] for r in rows), 'Sentence not contained in its source text'
assert all(r['need_type_gold'] in ('痛点','期望','建议','未满足') for r in rows)
map_file=OUT/'topic_ids.json'
map_ids=json.loads(map_file.read_text(encoding='utf-8'))
labels={r['topic_label_gold'] for r in rows}
assert labels==set(map_ids),f'Topic mapping needs updating: {labels ^ set(map_ids)}'
assert len(set(map_ids.values()))==len(map_ids)

# The project contract requires one doc_id / topic_id / type tuple per row.
# Join two excerpts only in this dashboard table; preserve all 400 source rows.
groups=defaultdict(list)
for row in rows:
    k=(row['doc_id'],row['need_type_gold'],map_ids[row['topic_label_gold']])
    groups[k].append(row['need_sentence'])
records=[{'doc_id':doc,'need_type':kind,'topic_id':topic,
          'sentence':' || '.join(dict.fromkeys(sents)),'intensity':'','sentiment':''}
         for (doc,kind,topic),sents in groups.items()]
write_csv('doc_needs.csv',['doc_id','need_type','topic_id','sentence','intensity','sentiment'],records)

topic_docs=defaultdict(set);kinds=defaultdict(list)
for row in records:
    topic_docs[row['topic_id']].add(row['doc_id']);kinds[row['topic_id']].append(row['need_type'])
doc_count=len({r['doc_id'] for r in records})
labels_by_id={v:k for k,v in map_ids.items()}
ranked=sorted(topic_docs,key=lambda tid:(-len(topic_docs[tid]),tid))
# Keywords are descriptive labels. They are not used to infer additional evidence.
topics=[{'topic_id':tid,'topic_label':labels_by_id[tid],
         'keywords':labels_by_id[tid],'doc_count':len(topic_docs[tid]),
         'share_pct':round(len(topic_docs[tid])/doc_count*100,2)} for tid in ranked]
write_csv('need_topics.csv',['topic_id','topic_label','keywords','doc_count','share_pct'],topics)
max_count=max(len(x) for x in topic_docs.values())
opps=[]
for tid in ranked:
    freq=round(len(topic_docs[tid])/max_count,4)
    dissatisfaction=round(sum(t in ('痛点','未满足') for t in kinds[tid])/len(kinds[tid]),4)
    opps.append({'topic_id':tid,'frequency':freq,'dissatisfaction':dissatisfaction,
                 'opportunity_score':round(freq*(1+dissatisfaction),4),
                 'suggestion':f'关注「{labels_by_id[tid]}」相关需求，优化产品或服务'})
write_csv('opportunity.csv',['topic_id','frequency','dissatisfaction','opportunity_score','suggestion'],opps)

# Proposed directions are exploratory. Each points to reviewed topics and real source IDs.
idea_specs=[
    ('I01','提供更灵活的低甜度选项，标清各档甜感',['减少甜度','甜度可选']),
    ('I02','依据下架产品反馈，试行旧款限时回归',['回归旧品']),
    ('I03','针对口味和制作差异改进配方及门店一致性',['口味改进','品控稳定']),
]
ideas=[]
for code,idea,labels in idea_specs:
    active=[label for label in labels if label in map_ids]
    evidence=[r for r in rows if r['topic_label_gold'] in active]
    docs=list(dict.fromkeys(r['doc_id'] for r in evidence))[:4]
    if not evidence:continue
    ideas.append({'idea_id':code,'idea':idea,'target_topic_ids':'|'.join(map_ids[label] for label in active),
                  'evidence_doc_ids':'|'.join(docs),
                  'rationale':f'本批已确认需求句中有 {len(evidence)} 条涉及'+ '、'.join(active)+'；作为进一步调研的方向。'})
write_csv('new_product_ideas.csv',['idea_id','idea','target_topic_ids','evidence_doc_ids','rationale'],ideas)

manifest=json.loads((ROOT/'dataset'/'MANIFEST.json').read_text(encoding='utf-8'))
summary={'module':'needs','owner':'D','status':'ready',
         'updated_at':datetime.now().isoformat(timespec='seconds'),
         'data_version':manifest.get('build_version','1.0.0'),
         'rows':{'doc_needs':len(records),'need_topics':len(topics),'opportunity':len(opps),'new_product_ideas':len(ideas)},
         'coverage':{'annotated_pool':len(rows),'need_docs':doc_count,
                     'ratio':round(doc_count/len(rows),4)},
         'metrics':{},
         'notes':'基于400条已确认需求句。同文档同主题同类型的句子在标准表中合并。主题占比只描述本次标注样本。'}
benchmark={'task':'need_detection','sample_size':len(rows),'metrics':{},
           'notes':'没有独立的正负例评测集，未计算需求识别准确率、召回率或F1。'}
(OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'benchmark.json').write_text(json.dumps(benchmark,ensure_ascii=False,indent=2),encoding='utf-8')
by_type=Counter(r['need_type_gold'] for r in rows)
by_brand=Counter(r['brand_primary'] for r in rows)
lines=['# 需求洞察：数据口径与结果','','## 数据概况','',
       '- 数据来源：`dataset/processed/documents.csv`。标注来源：`annotation/need_sentences_400_confirmed.csv`。',
       f'- 共 {len(rows)} 条需求句、{doc_count} 篇来源文档。',
       '- 295 条继承句、9 条同文档拆句、96 条新增文档句。',
       '- 需求类型：'+'；'.join(f'{k} {v} 条' for k,v in by_type.items())+'。',
       '- 品牌分布：'+'；'.join(f'{k} {v} 条' for k,v in by_brand.items())+'。',
       '','## 主题统计','', '| 主题 | 文档数 | 样本文档占比 |','|---|---:|---:|']
lines += [f"| {x['topic_label']} | {x['doc_count']} | {x['share_pct']}% |" for x in topics]
lines += ['','## 统计口径','',
          '- 同一文档相同主题和类型的多句在标准表合并；原始标注仍保留 400 条。',
          '- 主题占比 = 该主题命中文档数 ÷ 本批标注所涉及的不同文档数。文档可以命中多个主题。',
          '- 机会分 = 该主题文档数 / 主题最大文档数 ×（1 + 该主题痛点或未满足句占比）。',
          '- 本批是按需求候选线索选出的正例；不能外推到全部评论，也不能据此报告分类准确率或 F1。',
          '- 有些评论未直接写出品牌，品牌关联采用原始文档的 brand_primary，并在标注说明中保留语境提醒。']
assets=OUT/'assets';assets.mkdir(exist_ok=True)
(assets/'数据口径与结果.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(f'needs: {len(rows)} sentences, {len(records)} dashboard rows, {doc_count} documents, {len(topics)} topics')

# Keep the standalone report consistent whenever the standard tables are rebuilt.
import runpy
runpy.run_path(str(ROOT/'scripts'/'build_needs_report.py'), run_name='__main__')
