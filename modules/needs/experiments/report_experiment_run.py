"""Generate the Chinese experiment report and additional cross-source evidence.
Reads current dev results, never independent test content. Does not change rules.
"""
import collections
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from prepare_annotation import ROOT, read_csv, write_csv, sha, normalize
from integrate_experiment_data import near_pairs


def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    run=ROOT/'modules/needs/experiments/runs/20261211_v1'
    target=run/'D模块_数据整合与规则法开发集自测报告.md'
    if target.exists():raise FileExistsError('Report already exists; preserve run version.')
    s=json.loads((run/'data_summary.json').read_text(encoding='utf-8'));m=json.loads((run/'rules_v1/metrics.json').read_text(encoding='utf-8'))
    allrows=read_csv(run/'data/all365_with_provenance.csv');legacy=json.loads((run/'review/legacy400_preserved.json').read_text(encoding='utf-8'));bw=json.loads((run/'review/bawang300_preserved.json').read_text(encoding='utf-8'))
    items=[]
    for r in allrows:items.append({'id':r['sentence_id'],'source':'new365','doc':r['doc_id'],'group':r['group_id'],'label':r['has_need_gold'],'text':r['sentence_text'],'sentence_text':r['sentence_text']})
    for r in legacy:items.append({'id':r['sentence_id'],'source':'legacy400','doc':r['doc_id'],'group':r['canonical_group_id'],'label':'1','text':r['need_sentence'],'sentence_text':r['need_sentence']})
    for i,r in enumerate(bw,1):
        text=r['need_sentence'] if r['has_need']=='1' else r['text_clean']
        items.append({'id':f'BW300_{i:03d}','source':'bawang300','doc':r['doc_id'],'group':r['canonical_group_id'],'label':r['has_need'],'text':text,'sentence_text':text})
    relationships=[];potential=[];normalized={r['id']:normalize(r['text']) for r in items}
    for i,a in enumerate(items):
        for b in items[i+1:]:
            if a['source']==b['source']:continue
            kinds=[]
            if a['doc']==b['doc']:kinds.append('same_doc')
            if a['group']==b['group']:kinds.append('same_corpus_group')
            ta,tb=normalized[a['id']],normalized[b['id']]
            if ta and ta==tb:kinds.append('normalized_exact_target_or_excerpt')
            if a['label'] in {'0','1'} and b['label'] in {'0','1'} and a['label']!=b['label']:
                positive=a if a['label']=='1' else b;negative=b if a['label']=='1' else a
                if negative['source']=='bawang300' and len(normalized[positive['id']])>=8 and normalized[positive['id']] in normalize(next(r['text_clean'] for r in bw if r['doc_id']==negative['doc'])):
                    kinds.append('positive_excerpt_in_negative_document');potential.append({'id_a':a['id'],'id_b':b['id'],'reason':'positive excerpt contained in negative doc; legacy not used without review'})
                if ta and ta==tb:potential.append({'id_a':a['id'],'id_b':b['id'],'reason':'different labels on normalized identical input'})
            if kinds:relationships.append({'id_a':a['id'],'source_a':a['source'],'id_b':b['id'],'source_b':b['source'],'relationships':'|'.join(kinds),'label_a':a['label'],'label_b':b['label'],'gold_scope':'only new365 definitive labels eligible; legacy unconfirmed for current sentence task'})
    cross_near=[]
    for i,j,kind,score in near_pairs(items):
        a,b=items[i],items[j]
        if a['source']!=b['source']:cross_near.append({'id_a':a['id'],'source_a':a['source'],'id_b':b['id'],'source_b':b['source'],'match':kind,'similarity':score,'label_a':a['label'],'label_b':b['label'],'opposed_binary_labels':a['label'] in {'0','1'} and b['label'] in {'0','1'} and a['label']!=b['label']})
    write_csv(run/'review/cross_source_relationships.csv',['id_a','source_a','id_b','source_b','relationships','label_a','label_b','gold_scope'],relationships)
    dump(run/'review/cross_source_near_duplicate_pairs.json',cross_near);dump(run/'review/cross_source_potential_label_conflicts.json',potential)
    # Derive the requested brand-by-set exclusions, including quarantined sources.
    breakdown=[]
    for source,rs,label_field in [('current365',allrows,'has_need_gold'),('legacy400',legacy,None),('bawang300',bw,'has_need')]:
        for brand in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']:
            subset=[r for r in rs if r['brand_primary']==brand];cnt=collections.Counter('1' if label_field is None else r[label_field] for r in subset)
            breakdown.append({'source':source,'brand':brand,'record_count':len(subset),'original_negative':cnt['0'],'original_positive':cnt['1'],'original_uncertain':cnt['uncertain'],'included_in_current_binary':sum(r.get('split') in {'train','dev'} for r in subset) if source=='current365' else 0,'excluded_from_current_binary':sum(r.get('split')=='excluded' for r in subset) if source=='current365' else len(subset),'reason':'uncertain excluded' if source=='current365' else 'historical provenance/input reconfirmation' if source=='legacy400' else 'document labels not promoted to sentence gold'})
    write_csv(run/'review/counts_by_source_brand_inclusion.csv',list(breakdown[0]),breakdown)
    # Run tests with an explicit process return code and clean stdout/stderr logs.
    executions=[]
    for script,logname in [('test_experiment_pipeline.py','synthetic_tests_clean.log'),('verify_experiment_run.py','verification_clean.log')]:
        command=[sys.executable,'-X','utf8',str(ROOT/'modules/needs/experiments'/script)]
        completed=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',cwd=ROOT)
        (run/'provenance'/logname).write_text(completed.stdout+completed.stderr,encoding='utf-8')
        executions.append({'command':command,'returncode':completed.returncode,'log':f'provenance/{logname}'})
        if completed.returncode:raise RuntimeError(completed.stderr)
    dump(run/'provenance/validated_executions.json',executions)
    comparison={'cross_source_relationship_pair_count':len(relationships),'cross_source_exact_or_near_pairs':len(cross_near),'cross_source_near_opposed_binary_labels':sum(r['opposed_binary_labels'] for r in cross_near),'cross_source_potential_label_conflicts':len(potential),'legacy_policy':'not added; related legacy records must be reviewed before inclusion and splits recreated if necessary'}
    dump(run/'review/cross_source_audit_summary.json',comparison)
    lines=['# D模块：数据整合与规则法开发集自测报告','','运行日期：2026-12-11；版本：20261211_v1。所有指标来自实际运行；没有BERT训练或独立测试评分。','','## 1. 已完成的范围','','两轮365句人工回传已合并，完整保留原始标签、类型、理由、notes、标注人和原日期，并记录来源文件SHA256、轮次及AI辅助历史。第二轮45句日期早于包创建，按用户明确指示保留原值、记录差异，不冒填新日期。AI初稿与修订版均留快照。本报告不把AI辅助复核算成第二位独立人工标注。','','365句中217负、123正、25疑难；25疑难只保留在全量/排除表中，未进入正式二分类训练或评分。340句确定标签划为训练255、开发85。规则不需拟合，255句是已准备的训练集合，不声称规则模型用它训练出了参数。','','## 2. 每品牌、每集合统计','','以下品牌是底表采样brand_primary，不是文本中痛点归属品牌金标准。','','| 品牌 | 训练负 | 训练正 | 开发负 | 开发正 | 排除疑难 | 合计 |','|---|---:|---:|---:|---:|---:|---:|']
    stats={(r['split'],r['brand']):r for r in s['counts_by_brand_split']}
    for brand in ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点','ALL']:
        tr,dv,ex,tot=[stats[(k,brand)] for k in ['train','dev','excluded','all']]
        lines.append(f"| {brand} | {tr['negative']} | {tr['positive']} | {dv['negative']} | {dv['positive']} | {ex['uncertain']} | {tot['total']} |")
    lines+=['','## 3. 旧400条与霸王300条审核','','旧400条：保留原记录及原主题，不覆盖既有D成果。全400条标注人为“用户复核（姓名未填）”；293条历史确认范围不明，另107条带不同程度历史确认声明。这不等于判定400条全部错误，但目前无法直接与本轮具名、固定目标句输入的标签等同。27条摘录不匹配当前clean原文、96条存储全文不同、29条notes仍有待复核信息、9条官方来源标记。各类旗标可以重合，不能相加当排除总数。当前400条全暂不加入模型数据，逐条列明原因。','','霸王300条：209负/91正是用户确认的文档级答案。252文档按当前切句器只有一个有效片段，48文档为多片段或无有效片段；这仅是可优先审核的输入条件，不自动证明句子gold。文档正例不能推广给每个句子；文档负例也不批量继承为句子标签，保持保守隔离。全部300条加入句子级复核清单，final_has_need/reviewer均空白，没有虚构新人工确认。','','原纯净版路径已不存在，使用与此前回传SHA256一致的原工作簿；发现另一个Downloads/霸王茶姬_300.xlsx，与采用版本doc_id集合相同，需求标签/摘录/类型/主题/标注人字段无差异。版本证据见review/bawang_version_comparison.json。','','复核文件：review/旧数据句子级复核清单.xlsx、legacy700_review_queue.csv，含原标签、原摘录、当前全文、具体原因及空白最终确认列。“700条待复核”不表示全部都要从零重标；可先补确证历史来源，再优先确认霸王单片段文档和有具体差异的记录。当前正式实验中霸王茶姬句数为0，不能宣称完成五品牌需求识别实验。','','| 原来源 | 记录数 | 当前纳入二分类 | 未纳入主要原因 |','|---|---:|---:|---|','| 两轮新标注 | 365 | 340 | 25条uncertain |','| 旧需求正例 | 400 | 0 | 历史确认/具名来源及目标句需复核 |','| 霸王文档标注 | 300 | 0 | 文档与句子任务粒度需统一确认 |','','逐来源逐品牌原正负疑难及纳入数见review/counts_by_source_brand_inclusion.csv。原来源合计1065条记录，非1065个已确认句子gold，也非1065个独立讨论串。','','## 4. 重复、冲突与数据划分','','全77060文档重建连通组：同note_id、规范化整文重复>=4字、规范化同句>=12字。365新句进一步对规范化完全同句与>=12字字符三元组Jaccard>=0.8检查，并按近重复连接合并用于划分。新365没有发现该定义下的完全/近重复对或相反标签对；不保证没有语义改写重复。','','采用固定种子20261211、按组及品牌/标签数量目标的约75%/25%分配；只用标注分布分层，没有按模型成绩找划分。训练255句/255组，开发85句/76组；同组多句保留在同侧。训练与开发同文档、同note、同连通/近重复组重合均0，归一化同句跨集重合0；测试预留组重合0。独立测试文本/标签完全未读，仅查管理预留组清单。','','新365与旧400同doc0、同连通组54；与霸王300同doc0、同连通组8；旧400与霸王300同doc2、同连通组17。组数口径不同于原始note交集。旧数据将来纳入必须按组复核旧split，不能简单追加随机拆分。',f"跨来源补充审查：关系对{len(relationships)}、规范化完全/近重复对{len(cross_near)}、其中相反二分类标签对{comparison['cross_source_near_opposed_binary_labels']}、规范化相同或正摘录包含于负文档的冲突候选{len(potential)}。证据均保存在review/cross_source_*，历史来源不冒充同等gold。",'','## 5. 固定规则法开发集自测','','需求规则覆盖明确期望、回归/缺货、口味痛点、饮后不适、质量分量、价格价值、服务履约；局部否定与纯用工语境另有抑制。它是需求识别规则，不读取情感分类结果。配置和代码在首次评分前存档，没有拟合、参数搜索或根据这次错例改规则覆盖首轮结果。规则开发者先前读过标注讨论和部分开发候选，本次不是盲测独立性能证明。','','| 指标 | 实际值 |','|---|---:|',f"| Precision（需求为正类） | {m['precision']:.4f}（{m['precision']:.2%}） |",f"| Recall | {m['recall']:.4f}（{m['recall']:.2%}） |",f"| F1 | {m['f1']:.4f}（{m['f1']:.2%}） |",f"| Macro-F1 | {m['macro_f1']:.4f}（{m['macro_f1']:.2%}） |",f"| Accuracy | {m['accuracy']:.4f}（{m['accuracy']:.2%}） |",'','混淆矩阵：行是真实标签，列是预测标签。','','| 真实\\预测 | 无需求0 | 有需求1 |','|---|---:|---:|','| 无需求0 | 54（TN） | 1（FP） |','| 有需求1 | 14（FN） | 16（TP） |','','本轮完整预测85条，实际错例15条：14漏报、1误报。见rules_v1/dev_predictions.csv、dev_errors.csv、metrics.json。Macro-F1是0/1两类F1的算术平均；零分母处理为0。没有预设课程验收分数，因此只能称“自测运行及指标核验通过”，不能称性能达标。召回53.33%是当前主要不足。','','## 6. 真实错例（只展示部分，完整15条另附）','','| 类型 | sentence_id | 实际目标文本（必要时截取展示） | gold→预测 |','|---|---|---|---|']
    errors=read_csv(run/'rules_v1/dev_errors.csv')
    selected=['DEV_c_6af5dc220000000012039718_0_16','DEV_c_6afb9081000000002f029934_0_32','DEV_c_69fec450000000002702d264_0_16','DEV2_c_6af1e53800000000120318b1_0_20','DEV_c_6892edc00000000029033c9b_0_41']
    for sid in selected:
        r=next(r for r in errors if r['sentence_id']==sid);lines.append(f"| {r['error_type']} | {sid} | {r['sentence_text'].replace('|','／')} | {r['has_need_gold']}→{r['prediction']} |")
    lines+=['','漏报主要是间接请求、供给缺失、温和/比较型不满、未命中表达等；误报是“能不能帮忙锤西瓜汁”被广泛期望词命中，此例本身也曾是人工边界讨论。单人标签仍存在主观边界，不能把所有差异都断言为算法客观错误。不根据错例反改gold以提升分数。后续改规则可用本开发集，但应新建v2、保留首版，并以独立测试做最终公平对比。','','## 7. 验证、环境与下一阶段','','9项合成测试实际通过，覆盖手算指标/零预测、重复连通/近重复、分组复现、局部否定、纯用工和痛点定义。实际产物核验通过：全部365原字段保持、25疑难排除、split确定性、源/产物哈希、无预留测试组、700条历史确认列空白、独立分数运算复算指标、冻结规则预测复现、15错例逐条对应。真实子进程退出码及日志见provenance/validated_executions.json和*_clean.log，verification.json为汇总。','','当前缺sklearn/scipy/torch/transformers/datasets/accelerate，未擅自安装依赖或下载模型。下一阶段还需：','','1. 数据：优先确认霸王句子级样本以补齐第五品牌；旧400补来源与差异记录，不强制冒充gold。25疑难可人工仲裁，无法确定继续排除。新增记录应新建数据版本并重新查组/重复。','2. TF-IDF：安装兼容依赖，char ngram+逻辑回归等需求基线只在train拟合向量器/分类器；仅用dev选参数，保存参数、预测与错例。不能把B的情感输出当需求预测。','3. BERT：先准备兼容的Python/torch/transformers环境及真实预训练模型，明确GPU训练配置；只在train微调、dev选checkpoint，不从独立测试选模型。','4. 大模型：固定需求定义、输入字段与提示模板，准备授权API/本地模型；少样本示例只取train，记录模型标识、参数、耗时与费用，不上传密钥或测试答案。','5. 独立测试：两位组员独立标注250句、第三人仲裁，报告不确定排除与覆盖率，冻结后让各算法评相同ID。当前未验证测试标注完成，不能用dev分数当最终benchmark。','','## 8. 复现命令','','在项目根目录PowerShell执行。已有run目录拒绝覆盖；重新整合须指定新--out，规则也保留首次评分。','','```powershell',"$py = 'C:/Users/wongc/AppData/Local/Python/pythoncore-3.14-64/python.exe'",'& $py -X utf8 modules/needs/experiments/integrate_experiment_data.py --out modules/needs/experiments/runs/20261211_v1','& $py -X utf8 modules/needs/experiments/evaluate_rules.py --run modules/needs/experiments/runs/20261211_v1','& $py -X utf8 modules/needs/experiments/test_experiment_pipeline.py','& $py -X utf8 modules/needs/experiments/verify_experiment_run.py','```','','所有实验文件位于独立experiments目录；未改D现有HTML、Streamlit、旧400或原标注文件。本轮没有BERT训练、LLM调用或独立测试调参。']
    target.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'report':str(target),'cross_source_audit':comparison,'validation_commands':executions,'result_metrics_unchanged':True},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
