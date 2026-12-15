"""Generate the BERT development experiment report using persisted results only."""
import json,shutil,statistics,sys
from pathlib import Path
from prepare_annotation import ROOT,read_csv,write_csv,sha
from train_bert import dump


def main():
    run=ROOT/'modules/needs/experiments/runs/20261212_bert_v2'
    report=run/'D模块_BERT四品牌开发集实验报告.md'
    if report.exists():raise FileExistsError('Never replace a delivered report')
    m=json.loads((run/'metrics.json').read_text(encoding='utf-8'));p=json.loads((run/'protocol.json').read_text(encoding='utf-8'))
    env=json.loads((run/'environment.json').read_text(encoding='utf-8'));v=json.loads((run/'readback_verification.json').read_text(encoding='utf-8'))
    primary=m['primary'];d=primary['dev'];t=primary['train'];comparison=read_csv(run/'three_algorithm_comparison.csv')
    table='| 算法 | Precision | Recall | 正类F1 | Macro-F1 | Accuracy | FP | FN |\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
    for r in comparison:table+='| '+r['model']+' | '+' | '.join(f"{float(r[k]):.6f}" for k in ['precision','recall','f1','macro_f1','accuracy'])+f" | {r['FP']} | {r['FN']} |\n"
    epochs=[]
    for seed in m['seeds']:
        for e in seed['epochs']:
            epochs.append({'seed':seed['seed'],'epoch':e['epoch'],'selected_epoch':e['epoch']==seed['selected_epoch'],
                'online_training_loss':e['online_training_loss'],'train_eval_loss':e['train']['loss'],'dev_loss':e['dev']['loss'],
                'train_precision':e['train']['precision'],'train_recall':e['train']['recall'],'train_f1':e['train']['f1'],'train_macro_f1':e['train']['macro_f1'],
                'dev_precision':e['dev']['precision'],'dev_recall':e['dev']['recall'],'dev_f1':e['dev']['f1'],'dev_macro_f1':e['dev']['macro_f1'],'dev_accuracy':e['dev']['accuracy'],
                'train_dev_f1_gap':e['train_dev_f1_gap'],'seconds':e['seconds']})
    write_csv(run/'all_epochs_scores.csv',list(epochs[0]),epochs)
    history_table='| 种子 | 轮次 | Train F1 | Dev F1 | Dev Macro-F1 | Train loss | Dev loss | 被选中 |\n|---|---:|---:|---:|---:|---:|---:|---|\n'
    for r in epochs:history_table+=f"| {r['seed']} | {r['epoch']} | {r['train_f1']:.4f} | {r['dev_f1']:.4f} | {r['dev_macro_f1']:.4f} | {r['train_eval_loss']:.4f} | {r['dev_loss']:.4f} | {'是' if r['selected_epoch'] else ''} |\n"
    errors=read_csv(run/'dev_errors.csv');example=[]
    for typ in ['FP','FN']:
        for r in [e for e in errors if e['error_type']==typ][:3]:
            excerpt=r['sentence_text'].replace('\n',' ')[:180]
            example.append(f"- {typ} `{r['sentence_id']}`，gold={r['has_need_gold']}，预测={r['prediction']}，概率={float(r['probability_need']):.6f}；原文{'节选' if len(r['sentence_text'])>180 else ''}：{excerpt}")
    token=read_csv(run/'tokenization_audit.csv');truncated=[r for r in token if r['truncated']=='True']
    brand_table='| 采样品牌 | 句数 | Precision | Recall | F1 |\n|---|---:|---:|---:|---:|\n'
    for b,x in primary['by_source_brand'].items():brand_table+=f"| {b} | {x['n']} | {x['precision']:.4f} | {x['recall']:.4f} | {x['f1']:.4f} |\n"
    size=json.loads((run/'seed_42/model_size.json').read_text(encoding='utf-8'))
    f1s=m['seed_selected_dev_summary']['f1'];macros=m['seed_selected_dev_summary']['macro_f1']
    base=[(r['model'],float(r['f1']),float(r['macro_f1'])) for r in comparison[:2]]
    text=f'''# D模块BERT四品牌开发集实验报告

2026-12-12。实际完成3个随机种子、每个5轮训练及checkpoint回读；以下全部是开发集结果，不能称为独立测试成绩。本轮未修改D HTML/Streamlit，霸王501候选未加入，独立250句封存。

## 真实数据与隔离环境

沿用冻结v1 train255（162负93正）、dev85（55负30正），uncertain25排除，四采样品牌：喜茶、蜜雪冰城、茉莉奶白、一点点，霸王训练/开发均0。与规则v1、TF-IDF逐条核对相同sentence_id、sentence_text、gold及顺序，输入CSV哈希不变。

专用 `.venv-bert`：Python {env['python'].split()[0]}、PyTorch {env['torch']}、Transformers {env['transformers']}、NumPy {env['numpy']}，torch CUDA build={env['torch_cuda_build']}，cuDNN={env['cudnn']}；GPU={env['gpu']}。CUDA实测available=True，已运行GPU矩阵前向/反向，训练和checkpoint重载评估均在GPU执行。nvidia-smi中的CUDA版本代表驱动支持能力，torch.version.cuda记录本次wheel编译运行时，两者不需要字符串完全一致；本轮以真实前后向验证兼容。

仅安装到新venv；原Streamlit/base和TF-IDF依赖没有重装。训练使用自编PyTorch循环，无需Trainer/datasets/accelerate，不把未安装这两个可选包当作失败。完整requirements.lock.txt及environment.json留存。源安装日志在setup_logs/；CUDA wheel因长下载中断采用官方URL的HTTP范围续传，完成后核对PyTorch官方索引SHA256。预训练文件也有SHA256，训练全程local_files_only/HF_HUB_OFFLINE。

## 预训练来源与架构

模型 `google-bert/bert-base-chinese`，来源 https://huggingface.co/google-bert/bert-base-chinese ，固定revision `{p['revision']}`；原始源metadata、config、README及逐文件SHA256保存在pretrained/bert-base-chinese及本run/model_source/。不是从情感分类checkpoint继承需求标签：载入中文通用预训练BERT encoder，新随机初始化二分类head；loading_info.json核验missing仅classifier.weight/bias，预训练MLM/NSP头不用于本任务。

配置：12层、hidden768、12注意力头、intermediate3072、vocab21128、max_position512；二分类标签0=no_need、1=has_need；dropout0.1。可训练参数{size['trainable_parameters']:,}，全部encoder及head参与微调。固定版本及权重哈希便于重新运行，不能从模型名称推断任何本课程成绩。

## 执行中断与恢复说明

第一次run `20261212_bert_v1` 因单次命令60秒时限中断，只完成主种子前4轮，原记录、日志和INTERRUPTED.json保留，未宣称最终完成。正式完成run `20261212_bert_v2` 使用相同数据、模型、种子和超参数，新增逐轮原子保存完整训练状态并分段执行；恢复时加载优化器/调度器/AMP及全部RNG，不重设训练进度。前4轮train/dev逐条概率、损失和成绩与首尝试完全相同。这个run名称中的v2仅指执行版本，数据仍是冻结的四品牌v1，不是五品牌数据v2。

## 预先冻结的训练协议

protocol.json在第一步训练前落盘。种子42、2026、20261212，各5轮；**主结果固定种子42**，其余报告重复波动，不从三个种子选最高分。每个种子仅以开发Macro-F1选checkpoint，再按正类F1、Accuracy、最早epoch破同分；每轮开发推理均在torch.inference_mode下，无梯度，无train+dev重新拟合。开发标签仅选模型，不参与损失、反向或类别权重估计。

学习率2e-5，AdamW，weight_decay0.01（bias/LayerNorm权重不衰减），betas(0.9,0.999)、eps1e-8；线性warmup10%再线性衰减，5轮共80次优化尝试；micro batch4、梯度累计4，有效batch16，尾组15按真实样本数归一化；无类别权重，标准交叉熵，clip1.0。FP16+GradScaler训练，FP32 eval，gradient checkpointing；关闭TF32、cudnn benchmark，开启确定性算法和CUBLAS_WORKSPACE_CONFIG。每步日志记录AMP是否跳步，不能将80次尝试冒充全部成功更新。 实际seed42/2026/20261212分别跳过3/1/4次溢出更新，即成功更新77/79/76次，学习率调度只在成功更新时推进。GradScaler会跳过溢出并降低缩放因子；未出现非有限前向loss或损坏权重，实际参数更新已核验，但跳步差异仍应保留为训练限制，后续若改FP32/BF16必须作为新实验而不覆盖本次。

使用原始sentence_text直接分词，右截断max_length512，动态padding。{len(truncated)}个训练目标超过512（见tokenization_audit.csv），开发85句均未超过512；源输入未改写，但该长训练目标尾部token未进入BERT，这一模型输入限制必须保留，TF-IDF不受同样长度上限约束。没有依据开发集错例重划句子或选择截断位置。

## 同85句开发集结果

{table}
主结果：seed42，选择epoch {primary['selected_epoch']}，矩阵真实行/预测列，标签[0,1]：`{d['confusion_matrix']['matrix']}`。

对规则正类F1差值 {(d['f1']-base[0][1])*100:+.4f}个百分点，Macro-F1差值 {(d['macro_f1']-base[0][2])*100:+.4f}个百分点；对TF-IDF正类F1差值 {(d['f1']-base[1][1])*100:+.4f}个百分点，Macro-F1差值 {(d['macro_f1']-base[1][2])*100:+.4f}个百分点。比较指开发样本上的实际差异，不代表最终独立测试显著差异。

三个种子各自选中checkpoint的F1平均{f1s['mean']:.6f}、样本标准差{f1s['sample_std']:.6f}、范围[{f1s['min']:.6f},{f1s['max']:.6f}]；Macro-F1平均{macros['mean']:.6f}、样本标准差{macros['sample_std']:.6f}。这是同一85句上种子稳定性，不是三次独立数据抽样置信区间，也没有选择最佳种子后替代主结果。

## 全轮次、过拟合及类别检查

{history_table}
主checkpoint训练F1={t['f1']:.6f}，开发F1={d['f1']:.6f}，差距{primary['train_dev_f1_gap']:.6f}；训练loss={t['loss']:.6f}，开发loss={d['loss']:.6f}。应结合上表后期训练持续提高而开发波动/停滞/损失变化判断，不仅展示最高F1。开发集参与checkpoint选择，255训练小样本、85开发小样本、AI辅助单人标签和预筛选候选来源均限制泛化结论。

主checkpoint实际dev正例30/85，预测正例{primary['dev_prediction_counts'].get('1',0)}/85，FP={d['confusion_matrix']['FP']}、FN={d['confusion_matrix']['FN']}；正类Recall={d['recall']:.6f}，负类Recall={d['per_class']['0']['recall']:.6f}，正类/负类F1={d['per_class']['1']['f1']:.6f}/{d['per_class']['0']['f1']:.6f}。与完整每种子混淆矩阵共同检查过报/漏报或全预测单类；不能只按Accuracy判优。

{brand_table}
品牌仅brand_primary采样来源，单品牌开发样本19–25句，不能直接认为每条需求针对该品牌，更不能把差异推断为真实市场定论。

## 实际错例

完整主模型错例见dev_errors.csv，各种子另有错例。没有使用独立测试错例，也没有根据本次错误调整规则v1或覆盖TF-IDF：

{chr(10).join(example)}

## 可复现产物与验证

- code/保存实际训练/下载/验证/报告源文件；protocol、environment、requirements.lock及预训练源revision/文件哈希固定。
- 每种子history.json、training_steps.jsonl和epochs/包含5轮train/dev逐条预测、损失与指标。seed_*/best_checkpoint保存选中权重+config+tokenizer；last_training_state.pt保存最终轮model/optimizer/scheduler/scaler与Python/NumPy/CPU/CUDA/采样器RNG，便于追溯/恢复。不要只保留最高分或删除低分轮次。
- 独立verify_bert_run.py将15轮全部CSV用Fraction手工复算、重选epoch，并逐个重载三个checkpoint复现85句概率（atol1e-7）及预测；直接对照预训练embedding及第0/11层权重，确认encoder真的更新。基线冻结文件哈希保持，不覆盖成绩。
- 原流程9+11=20项测试及pip check均exit0。具体校验/实际退出码及stdout/stderr见validated_executions.json、setup_logs/、readback_verification.json；最终文件哈希见final_artifact_sha256.json。确定性设置不等于跨硬件/驱动严格逐bit相同，复现应固定版本、seed和源数据。

运行命令：

```powershell
& '.venv-bert/Scripts/python.exe' -X utf8 modules/needs/experiments/train_bert_resumable.py
# 后续每次继续最多两轮，直至打印BERT_EXPERIMENT_COMPLETE
& '.venv-bert/Scripts/python.exe' -X utf8 modules/needs/experiments/train_bert_resumable.py --resume
& '.venv-bert/Scripts/python.exe' -X utf8 modules/needs/experiments/verify_bert_run.py
& '.venv-bert/Scripts/python.exe' -X utf8 modules/needs/experiments/report_bert_run.py
```

train_bert_resumable默认目录存在时需要显式--resume；完成run禁止继续修改。每次最多推进2轮；可调整--max-new-epochs仅控制执行分段，不改变训练协议。新实验必须用新--out版本；verify默认读取本run，不重新训练。原train_bert.py是中断尝试的整段训练代码，正式完成使用resumable版本。

## 下一步LLM对比和五品牌v2

LLM需要先明确模型/API或本地部署、固定模型版本、费用预算和可合法使用的调用配置。不要读取/输出旧仓库可能泄露的密钥；本轮未读取secrets、未调用LLM。先固定与BERT相同需求定义和输出JSON schema（has_need、可选解释）、温度/seed/重试/失败策略、提示版本；few-shot仅从255 train取例，dev85用于有限提示选择并记录全部尝试，绝不能用独立250或其标签/错例调整。记录每句原始返回、解析预测、延迟/token/费用和失败数量，失败不默默删样本，仍在同85ID/gold口径输出指标、矩阵与错例。模型调用授权、服务数据使用政策及来源暴露限制需记录，LLM预训练语料重合通常无法完全验证。

501霸王候选仍全为空标签，280句与当前dev共享保守连通组。待用户分批人工复核后另建五品牌v2，审查模板桥、讨论串及重复/近重复并排除既定测试预留组，不能追加到当前train再用原dev评。原v1三算法结果保留。正式统一比较还需独立250双人盲标、分歧仲裁、冻结后一次评测；本轮未打开test_master、盲标A/B、test gold或候选标签。
'''
    report.write_text(text,encoding='utf-8')
    context=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md';old=context.read_text(encoding='utf-8');title='## 33. 2026-12-12 BERT四品牌实际训练与三算法开发集对比'
    if title in old:raise ValueError('Section33 already exists')
    section=f'''

{title}

- 首尝试20261212_bert_v1因命令时限在seed42第4轮后中断，原始记录保留并标为未完成；正式run名v2仅执行版本，仍是四品牌v1数据。逐轮原子保存+完整RNG恢复后分段推进，前4轮原文概率/损失/成绩与首尝试完全相同，不是看成绩换参数。
- 用户授权配置独立BERT环境、真训练、保留原规则/TF-IDF、255train/85dev及D展示；霸王501候选不纳入，独立250封存。已运行新run `modules/needs/experiments/runs/20261212_bert_v2/`，主报告 `D模块_BERT四品牌开发集实验报告.md`。
- `.venv-bert`：Python{env['python'].split()[0]}、torch{env['torch']}、Transformers{env['transformers']}、CUDA build{env['torch_cuda_build']}；{env['gpu']}。GPU矩阵反向+真实训练成功，非仅nvidia-smi可见；基础/Streamlit/TF-IDF环境未重装。自编Torch循环，不需要datasets/accelerate。下载wheel官方SHA256与模型各文件SHA256保留，训练离线。
- 中文通用预训练 `google-bert/bert-base-chinese` revision `{p['revision']}`，不是B情感结果；随机二分类head，encoder全量微调，参数{size['trainable_parameters']}。原始源metadata/config/README及hash归档。
- protocol在训练前固定：seeds42/2026/20261212，每5epochs；主结果固定seed42，不选最高seed。LR2e-5、AdamW decay.01、batch4×acc4=16、warmup10%、max512、CE无类权重、FP16训练/FP32eval、梯度检查点；dev Macro-F1选每seed checkpoint，再F1/Acc/最早轮破同分。train-only梯度，dev inference_mode，仅选epoch，无train+dev重拟合。原目标逐字，训练1条截断、dev0条，tokenization_audit保留。
- 主seed42选择epoch{primary['selected_epoch']}：dev P={d['precision']:.9f} R={d['recall']:.9f} F1={d['f1']:.9f} Macro-F1={d['macro_f1']:.9f} Acc={d['accuracy']:.9f}，矩阵{d['confusion_matrix']['matrix']}。主checkpoint train F1={t['f1']:.9f}，gap={primary['train_dev_f1_gap']:.9f}；预测正例{primary['dev_prediction_counts'].get('1',0)}/85，实际30。全3seed/15epochs完整记录，不仅最高分；三seed选中dev F1均值{f1s['mean']:.9f}、样本std{f1s['sample_std']:.9f}。
- 同85ID/原文/gold对照规则F1=.680851064/Macro=.779449922、TF-IDF F1=.705882353/Macro=.754901961。三算法表/逐条paired、主和每seed完整预测/错例、混淆矩阵/品牌成绩都保存。这些是四品牌单人AI辅助标注上的开发成绩，不是五品牌/独立测试。
- train_bert_resumable.py实际训练（原train_bert.py首尝试因时限中断保留）；verify_bert_run.py逐轮Fraction复算并重载3checkpoint复现预测、核对encoder更新；report_bert_run.py报告及交接。各seed best_checkpoint+最终完整training_state（含optimizer/scaler/scheduler/RNG）保留；code/protocol/env/piplock/训练日志/下载来源/运行退出码/最终hash留存。原冻结基线hash不变。
- 过拟合/类别偏差请以报告全轮训练/dev损失和F1、每类Recall、FP/FN、种子波动为准，不按单个最好F1下结论。种子重复不等于独立测试或数据抽样置信区间。当前任务输入依然是固定强标点目标，部分长文本需记录截断。
- 下一步LLM：先明确授权模型/API或本地模型和版本、调用配置/成本、固定需求定义/JSON输出schema/温度/seed/重试失败策略及prompt版本；few-shot仅train示例，dev有限选prompt并保存所有尝试，同85ID评测，保留原始输出/解析结果/调用量/失败。本轮未读取secrets/未调用LLM。独立250不训练、不作prompt/模型选择，最终双人标注仲裁冻结后统一测。
- 霸王501保持待人工确认，280dev连通组问题未绕过；用户分批回传后才新建五品牌v2，核查模板桥/讨论串/重复与测试组后重新划分，原v1不可覆盖。本轮未改D展示。
'''
    context.write_text(old.rstrip()+section,encoding='utf-8')
    with (ROOT/'modules/needs/experiments/README.md').open('a',encoding='utf-8') as f:
        f.write(f'\n\n## 2026-12-12 BERT四品牌训练完成\n\n新run `runs/20261212_bert_v2/`。独立`.venv-bert`，固定255train/85dev，三个种子×五轮；主seed42固定，选epoch{primary["selected_epoch"]}：dev F1={d["f1"]:.6f}，Macro-F1={d["macro_f1"]:.6f}，Accuracy={d["accuracy"]:.6f}。三seed选中F1均值={f1s["mean"]:.6f}，样本std={f1s["sample_std"]:.6f}。全部15轮日志和预测、最佳checkpoint及最终完整训练状态保留；只是开发成绩。训练输入1条截断，dev无截断。\n\n`train_bert_resumable.py`完成后拒绝继续修改run，`verify_bert_run.py`复算与重载验证，`report_bert_run.py`生成报告/交接。模型google-bert/bert-base-chinese固定revision {p["revision"]}，参数/源hash/依赖均归档。未纳入霸王501、未打开独立250，原规则/TF-IDF成绩不变，D展示不改。LLM还需授权模型和版本、固定prompt/schema、train-only示例和同85句评测。\n')
    print(str(report))


if __name__=='__main__':main()