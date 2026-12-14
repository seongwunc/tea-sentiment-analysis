"""Generate the report only from completed, verified five-brand BERT outputs."""
import collections,json,shutil
from pathlib import Path
from prepare_annotation import ROOT,read_csv,write_csv,sha
from train_five_brand_bert_chunked import dump


def table(headers,rows):
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(str(v).replace('|','/').replace('\n',' ') for v in row)+'|' for row in rows])


def main():
    out=ROOT/'modules/needs/experiments/runs/20261212_five_brand_bert_v4'
    checks=json.loads((out/'readback_verification.json').read_text(encoding='utf-8'));assert checks['passed']
    s=json.loads((out/'metrics.json').read_text(encoding='utf-8'));p=s['primary'];d=p['dev'];t=p['train']
    primary=[r for r in read_csv(out/'three_algorithm_comparison.csv') if r['model'] in ['rules_v1','tfidf_lr','bert_seed_42']]
    write_csv(out/'primary_three_method_comparison.csv',list(primary[0]),primary)
    mt=table(['方法（同204句）','Precision','Recall','F1','Macro-F1','Accuracy','TN/FP/FN/TP'],[[r['model']]+[f"{float(r[k]):.6f}" for k in ['precision','recall','f1','macro_f1','accuracy']]+['/'.join(r[k] for k in ['TN','FP','FN','TP'])] for r in primary])
    history=table(['seed','epoch','train F1','dev F1','dev Macro-F1','train loss','dev loss','入选'],[[v['seed'],e['epoch']]+[f'{x:.6f}' for x in [e['train']['f1'],e['dev']['f1'],e['dev']['macro_f1'],e['train']['loss'],e['dev']['loss']]]+['是' if e['epoch']==v['selected_epoch'] else ''] for v in s['seeds'] for e in v['epochs']])
    brands=table(['来源品牌','N','正例','Precision','Recall','F1','TN/FP/FN/TP'],[[b,m['n'],m['per_class']['1']['support']]+[f'{m[k]:.6f}' for k in ['precision','recall','f1']]+['/'.join(str(m['confusion_matrix'][k]) for k in ['TN','FP','FN','TP'])] for b,m in p['by_source_brand'].items()])
    rows=read_csv(out/'dev_errors.csv');errors=table(['ID','gold','pred','错误','原文'],[[r['sentence_id'],r['has_need_gold'],r['prediction'],r['error_type'],r['sentence_text']] for r in rows[:12]])
    trunc=collections.Counter(r['split'] for r in read_csv(out/'tokenization_audit.csv') if r['truncated']=='True')
    stepstats=table(['seed','选中轮','成功更新','AMP跳步','所选train F1','所选dev F1','差距'],[[v['seed'],v['selected_epoch'],c['training_step_attempts']-c['skipped_amp_steps'],c['skipped_amp_steps'],f"{v['train']['f1']:.6f}",f"{v['dev']['f1']:.6f}",f"{v['train_dev_f1_gap']:.6f}"] for v,c in zip(s['seeds'],checks['verified_seeds'])])
    report=f'''# D模块：五品牌BERT训练与同204句开发集三方法比较

实际完成3个种子、每种子5轮；主结果预先指定seed42，按固定规则选择epoch {p['selected_epoch']}。这是五品牌开发实验，不是独立测试成绩。正类has_need=1，包括真实痛点。

## 数据与隔离

数据v2：601 train（214正/387负）、204 dev（71正/133负），目录../20261212_five_brand_data_v2/。源866句=四品牌两轮365句+霸王茶姬修订501句，排除60 uncertain及1长片段，正式805句。霸王茶姬465句满足当前单人复核纳入口径；35 uncertain及1长片段不作gold。旧400正例、300文档级标签没有直接转成句子gold。

用户提交及修订作为人工确认来源，但仍有AI辅助、单人复核和候选预筛选局限，不是双人独立金标准。按讨论串与重复连通组隔离，259句大组整体train。54条旧train进入新dev，故此次从通用预训练源重新训练，未使用旧任务checkpoint；开发集已经暴露，不能称盲测。独立250内容及标签均未读取，仅用预留group清单排除。

## 预先固定的模型与参数

google-bert/bert-base-chinese，revision 8f23c25b06e129b6c986331a13d8d025a92cf0ea，本地预训练源SHA256已核对。随机初始化二分类head，encoder全部微调。独立.venv-bert、本地RTX4050 GPU，未升级Streamlit依赖，无付费API。

种子42/2026/20261212，各5轮，主42预先固定，不选最高种子。各自用dev Macro-F1、正类F1、Accuracy、最早epoch依序选checkpoint。LR2e-5、AdamW、weight decay0.01（bias/LayerNorm除外），micro batch4×累计4=有效16，尾组9按实际样本数归一化；每轮38次优化尝试、共190次，warmup19次再线性衰减。clip1、无类别权重、交叉熵、阈值0.5，FP16+GradScaler训练、FP32评估、gradient checkpointing及确定性设置。dev仅在无梯度推理中评估/选轮，不参与训练loss。

输入保持冻结sentence_text，tokenizer右截断512含特殊token、动态padding。实际截断train={trunc['train']}、dev={trunc['dev']}，逐条见tokenization_audit.csv。TF-IDF/规则无此长度上限；同原句不代表看到相同token范围，未根据错例重新切句。

## 同204句结果

{mt}

主模型混淆矩阵（行gold、列prediction，0/1）：{d['confusion_matrix']['matrix']}。比规则F1高{(d['f1']-float(primary[0]['f1']))*100:.4f}个百分点，比TF-IDF高{(d['f1']-float(primary[1]['f1']))*100:.4f}个百分点，仅代表开发集差异，不证明独立泛化或显著性。

## 稳定性、过拟合及类别偏差

{stepstats}

三种子F1均值{s['seed_selected_dev_summary']['f1']['mean']:.6f}、样本标准差{s['seed_selected_dev_summary']['f1']['sample_std']:.6f}、范围[{s['seed_selected_dev_summary']['f1']['min']:.6f},{s['seed_selected_dev_summary']['f1']['max']:.6f}]。这是固定dev上的种子波动，不是独立抽样置信区间。

{history}

主checkpoint train F1={t['f1']:.6f}、dev F1={d['f1']:.6f}、差{p['train_dev_f1_gap']:.6f}。第五轮主种子train F1={p['epochs'][-1]['train']['f1']:.6f}、dev F1={p['epochs'][-1]['dev']['f1']:.6f}。训练持续提高但开发损失上升/成绩波动，存在过拟合迹象。AMP溢出跳步逐条记录，scheduler只随成功更新推进，190次尝试不能说成190次成功更新。

开发实际正例71，主模型预测正例{p['dev_prediction_counts'].get('1',0)}，FP={d['confusion_matrix']['FP']}、FN={d['confusion_matrix']['FN']}，正类Recall={d['recall']:.6f}，负类Recall={d['per_class']['0']['recall']:.6f}；应结合漏报、Macro-F1评价，不能只看Accuracy。

{brands}

brand_primary为采样来源，小品牌dev仅19–25句，不能视为真实市场差异；霸王样本占比较高，整体分数可能更受其影响。

## 实际错例

主模型全部错例{len(rows)}条见dev_errors.csv，以下列前12条，未用于修改gold或覆盖规则v1。

{errors}

## 执行和验收

初始v2被命令时限中断于首轮完成前，partial steps及INTERRUPTED.json保留，没有完成模型。v3后台启动未进入训练。完成版v4拆分训练/评估/汇总；不改变固定样本、学习率、轮次、种子或选择规则。每轮由seed generator产生排列并存储，梯度累计组结束、梯度清空后原子保存模型、optimizer/scheduler/GradScaler、下一batch、排列、累计loss、Python/NumPy/Torch/CUDA RNG；恢复不重放batch。DataLoader使用独立generator避免恢复消耗全局dropout RNG。v4明确储存排列的采样执行，未宣称与中断v2逐步随机路径相同。

首恢复因快照列表遗漏chunked源文件失败，补存原样执行代码后恢复，未改变代码/协议/训练状态；source_snapshot_repair.json及失败调用保留。报告生成脚本初次构建有字符串嵌套语法错误，训练产物不受影响，修正后才生成报告。

小型BERT CPU FP32合成验证中，连续训练与轮内保存恢复的全部loss、最终参数和样本顺序逐位相同（含9样本尾组），证据chunk_resume_synthetic_verification.json。此项只验证控制流，不冒称实际GPU训练跨环境逐位一致。

verify_five_brand_bert.py通过Fraction独立复算15轮train/dev指标、矩阵、选轮及错例；实际重载3个checkpoint，204句逐条预测和概率复现（绝对误差≤1e-7），确认encoder权重改变、各种子190条尝试epoch/batch坐标完整且无重放；输入与基线哈希保持一致。证据readback_verification.json。每次执行命令、日志、返回码和耗时归档execution_logs/，协议、环境、源码、权重和最终文件哈希均保留。pt状态只供可信本地恢复，验收模型使用safetensors。

## 下一步

LLM须新run在同204句固定版本/Prompt/生成参数/解析规则，few-shot只能取601 train，保存原始返回、解析失败、token、耗时及费用。旧85句LLM分数不填入新204表。最终250仍需独立盲标、仲裁及冻结；模型和Prompt固定后再测，不能用独立测试错例调参。D展示页本次未修改。
'''
    (out/'D模块_五品牌BERT开发集实验与三方法对比报告.md').write_text(report,encoding='utf-8')
    logs=ROOT/'modules/needs/experiments/setup_logs_five_brand_bert';dest=out/'execution_logs'
    shutil.copytree(logs/'v4',dest/'segments',dirs_exist_ok=True)
    for name in ['v3.launch.json','v3.stdout.txt','v3.stderr.txt']:
        if (logs/name).exists():shutil.copy2(logs/name,dest/name)
    for name in ['advance_five_brand_bert_chunked.py','verify_five_brand_bert.py',Path(__file__).name]:shutil.copy2(Path(__file__).with_name(name),out/'code'/name)
    shutil.copy2(logs/'chunk_resume_synthetic_verification.json',out/'chunk_resume_synthetic_verification.json')
    shutil.copy2(Path(__file__).with_name('verify_bert_chunk_resume.py'),out/'code/verify_bert_chunk_resume.py')
    dump(out/'final_artifact_sha256.json',{str(f.relative_to(out)):sha(f) for f in sorted(out.rglob('*')) if f.is_file() and f.name!='final_artifact_sha256.json'})
    print(json.dumps({'primary_dev':d,'report':str(out/'D模块_五品牌BERT开发集实验与三方法对比报告.md')},ensure_ascii=False))

if __name__=='__main__':main()
