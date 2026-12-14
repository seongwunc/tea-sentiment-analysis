"""Build the five-brand four-method report from verified frozen outputs."""
import json,shutil,statistics,sys
from datetime import datetime
from pathlib import Path
from prepare_annotation import ROOT,read_csv,sha
from run_five_brand_qwen import RUN,SOURCE,OLD,TF,BERT,LEGACY,dump,check_manifest

LABEL={'rules_v1':'规则法v1','tfidf_lr':'TF-IDF＋逻辑回归','bert_seed42_primary':'BERT（主seed42）','qwen_1_5b_zero_shot':'Qwen2.5-1.5B零样本'}

def table(headers,rows):
    clean=lambda x:str(x).replace('|','／').replace('\r','').replace('\n','<br>')
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(clean(x) for x in r)+'|' for r in rows])

def load(p):return json.loads(p.read_text(encoding='utf-8'))


def main():
    assert load(RUN/'readback_verification.json')['passed'] and load(RUN/'supplemental_verification.json')['passed']
    report=RUN/'D模块_五品牌v2大模型实验与四方法统一对比报告.md';assert not report.exists()
    rows=read_csv(RUN/'four_methods_comparison.csv');f=load(RUN/'format_failure_analysis.json');m=load(RUN/'metrics.json');c=load(RUN/'compute_accounting_including_verification.json');env=load(RUN/'environment_before.json');allm=load(RUN/'four_methods_recomputed_metrics.json');q=m['dev'];v=m['valid_only_diagnostic']
    overall=table(['方法（同204句）','Precision','Recall','F1','Macro-F1','Accuracy','TP','TN','FP','FN'],[[LABEL[r['model']]]+[f"{float(r[k]):.6f}" for k in ['precision','recall','f1','macro_f1','accuracy']]+[r[k] for k in ['TP','TN','FP','FN']] for r in rows])
    cm=table(['方法','矩阵 [[TN,FP],[FN,TP]]'],[[LABEL[r['model']],str([[int(r['TN']),int(r['FP'])],[int(r['FN']),int(r['TP'])]])] for r in rows])
    brandrows=read_csv(RUN/'brand_four_methods_comparison.csv')
    bt=table(['来源品牌','N','方法','Precision','Recall','F1','FP','FN'],[[r['brand_primary'],r['n'],LABEL[r['model']]]+[f"{float(r[k]):.6f}" for k in ['precision','recall','f1']]+[r['FP'],r['FN']] for b in sorted({r['brand_primary'] for r in brandrows}) for r in brandrows if r['brand_primary']==b])
    ft=table(['来源品牌','N','格式失败','失败率','回退真负例','回退漏报'],[[b['brand_primary'],b['n'],b['failures'],f"{b['format_failure_rate']:.2%}",b['fallback_TN'],b['fallback_FN']] for b in f['by_source_brand']])
    bench={k:load(RUN/f'deployment_{k}.json') for k in ['rules','tfidf','bert']}
    costrows=[[LABEL[name],bench[k]['device'],f"{bench[k]['median_seconds']:.6f}",f"{bench[k]['median_ms_per_sentence']:.4f}",f"{bench[k]['peak_gpu_allocated_bytes']/2**20:.2f}",f"{bench[k]['model_artifact_bytes']/2**20:.3f}" if k!='rules' else '无模型权重（规则源码）'] for name,k in [('rules_v1','rules'),('tfidf_lr','tfidf'),('bert_seed42_primary','bert')]]
    costrows.append([LABEL['qwen_1_5b_zero_shot'],'CUDA BF16 batch1逐token生成',f"{c['primary_inference_seconds_excluding_loads']:.6f}",f"{c['mean_primary_ms_per_row']:.4f}",f"{c['peak_gpu_allocated_bytes']/2**20:.2f}",f"{(SOURCE/'model.safetensors').stat().st_size/2**20:.3f}"])
    ct=table(['方法','设备','204句推理秒','平均每句ms','峰值GPU allocated MiB','模型文件MiB'],costrows)
    preds=read_csv(RUN/'dev_predictions.csv');fp=[r for r in preds if r['error_type']=='FP'];fn=[r for r in preds if r['error_type']=='FN'];fallbackfn=[r for r in fn if r['parse_status']!='ok'];normalfn=[r for r in fn if r['parse_status']=='ok']
    chosen=fp[:4]+normalfn[:3]+fallbackfn[:3]
    et=table(['ID','品牌','gold→pred','类型','解析','目标文本','原始返回'],[[r['sentence_id'],r['brand_primary'],r['has_need_gold']+'→'+r['prediction'],r['error_type'],r['parse_status'],r['sentence_text'],r['raw_return']] for r in chosen])
    role=table(['方法','当前优点','当前不足与建议用途'],[
        ['规则v1','Precision最高；无训练；解释直接；CPU成本最低','Recall仅0.3521，漏报46；适合作为高精度线索或可解释基线，单独使用漏检严重'],
        ['TF-IDF＋LR','CPU开销小；输出稳定；Recall 0.6761；无需GPU','F1低于BERT；26误报、23漏报；原train F1=1仍有过拟合；适合轻量部署基线'],
        ['BERT主42','同dev的F1/Macro-F1/Accuracy最高；误报10；当前综合首选','漏报25、Recall 0.6479；后期过拟合；需模型资源。最终能否胜出仍需独立测试'],
        ['Qwen固定零样本','无任务微调；Recall最高，漏报16；本地无API费用','Precision 0.4508、误报67，格式失败27.45%；生成更慢。本配置不宜直接作可靠自动需求标签器，可作经人工复核的高召回候选来源']])
    text=f'''# D模块：五品牌v2大模型需求识别与四方法统一开发集报告

完成日期：{datetime.now().date().isoformat()}。本地Qwen已实际运行全部204句，保存每句原始输出、token ID、严格解析状态、失败原因、固定回退与最终二分类结果；未改Prompt、人工标签、解析规则或数据划分。独立250句测试集未读取。本报告是开发集比较，不能当作最终独立测试成绩。

## 1. 数据与公平比较范围

冻结数据：`../20261212_five_brand_data_v2/data/train.csv`为601句（214正/387负），`dev.csv`为204句（71正/133负）。五品牌dev：一点点22、喜茶19、茉莉奶白19、蜜雪冰城25、霸王茶姬119。原866标注中805纳入，60 uncertain及1长片段继续排除；未用旧400正例或文档级标签冒充新句子gold。

四方法的204个sentence_id、sentence_text、has_need_gold及顺序逐条一致，均调用原evaluate_rules.metrics口径，并使用Fraction独立复算。规则取五品牌baselines_v2中的原规则v1预测，TF-IDF取同run重新拟合的模型，BERT取five_brand_bert_v4主seed42（epoch1）预测；所有旧85句成绩均未放入新对比表。

Qwen没有拟合训练集、没有few-shot、没有开发标签进入Prompt。推理输入函数只提取ID/正文等源字段，实际messages只包含固定system和原样sentence_text；品牌/ID/gold不作为额外提示字段。train/dev按保守讨论串和重复组隔离，大组件259句整体train；54条旧train进入新dev，因此BERT已经从通用预训练源新训。本次不改划分。开发集已被多个方法反复评估，仍存在开发选择偏差。

标签来自用户确认与修订、存在AI辅助及单人复核/候选预筛选限制，不是双人独立gold。brand_primary是采样来源，不等于每句话诉求的目标品牌。通用指令模型的公开语料预训练重合未知，不能证明这些公开文本从未出现于预训练。

## 2. 本地模型与冻结推理方案

- 模型：Qwen/Qwen2.5-1.5B-Instruct；revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`；参数1,543,714,304。
- 本地源：`modules/needs/experiments/pretrained/Qwen2.5-1.5B-Instruct/`；权重model.safetensors为3,087,467,144字节，SHA256 `dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee`。源配置、chat template、许可证及元信息已归档，权重保留共享本地路径和哈希，未复制第二份3GB权重。
- Prompt：旧`needs_zero_shot_v1`原样复用，prompt.json与旧文件字节哈希完全一致；messages和guarded_json函数AST一致。Prompt哈希`8f07d64970bcccc0d1e4dbd2b78d9a04d56f2deb3fc128f8dda0595d9f3097a0`。没有按本次错例选示例或修改提示。
- 零样本、无微调、seed42、单次生成；temperature=0语义（do_sample=False、贪心，GenerationConfig.temperature=None），num_beams=1，top_p/top_k=None，max_new_tokens=32，repetition_penalty=1，batch1，use_cache=True。
- 未量化：BF16参数及推理，SDPA attention，context上限32768，原句无截断；官方chat template。实际input_tokens逐条tokenization_audit.csv及raw/*.json可复核。
- 环境：隔离.venv-bert，Python {env['python'].split()[0]}、PyTorch {env['torch']}、Transformers {env['transformers']}、CUDA build {env['torch_cuda']}，{env['gpu']}。未安装升级依赖，pip freeze前后相同、pip check通过。
- 本地离线推理，未调用外部API、未发送评论到外部，API费用0元；电费/硬件折旧未计量，不能宣传总成本0元。

## 3. 严格解析、失败与回退

接受格式：仅一个JSON对象、唯一has_need字段、值为整数0/1；拒绝数字裸输出、字符串/布尔/浮点、额外字段/重复键、代码块或解释。达到32 token且未EOS另记generation_limit；运行异常另记runtime_error。每句仅一次生成，不修复格式、不重试。解析失败一律回退0，此方案继承旧实验并在推理前冻结。

本次成功148/204（72.5490%），失败56/204（27.4510%）。其中55条schema_error：裸数字`1`共36条、裸数字`0`共19条；另1条parse_error，输出带Markdown代码块的JSON。runtime_error=0，generation_limit=0。回退56次，格式修复0次，错误驱动重试0次。

56条回退中48条gold0成为TN、8条gold1成为FN；最终16条漏报中8条由固定失败回退产生。裸数字可能表达了一个类别，但本轮不将它们另行解释为成功，避免改变预先固定解析方案。没有运行宽松解析Qwen v2候选，也没有报告其成绩。

成功解析148条的诊断F1={v['f1']:.6f}、Macro-F1={v['macro_f1']:.6f}、Accuracy={v['accuracy']:.6f}，矩阵{v['confusion_matrix']['matrix']}。该子集有63正/85负，不与前三方法全204分数比较；表中主结果始终保留全部204句及回退。回退中的大量真负例使全量Accuracy高于成功解析子集，不能据此说格式失败无害。

{ft}

失败明细dev_failures.csv与format_failure_analysis.json；最终逐句表还保留parsed_has_need、parse_success、fallback_strategy、fallback_count、generation_attempts，能区分“模型成功输出0”和“失败回退0”。

## 4. 同204句四方法主结果

{overall}

矩阵行是真实gold、列为prediction，顺序[0,1]：

{cm}

F1、Macro-F1、Accuracy最高均为BERT主seed42；Precision最高是规则v1；Recall最高是本次Qwen。误报最多Qwen（67），漏报最多规则（46）。BERT F1比TF-IDF高6.2340个百分点，比Qwen高15.4461个百分点；Qwen召回较高不能抵消当前误报和格式风险。Qwen预测正例122/204，而实际71/204，存在明显过度报需求倾向。

{role}

当前若需要综合自动识别可优先考虑BERT；若资源受限且需要轻量CPU推理，可保留TF-IDF。上述是开发证据支持的暂定选择，最终部署取舍还应预先确定误报/漏报代价，再用冻结独立测试验证；本次未调整任何阈值。

## 5. 五品牌差异

{bt}

Qwen在蜜雪Recall=1（11/11）但有9条FP、Precision=.55，不能仅凭召回称最好；在茉莉Precision=.2857、FP10/真实负例14，误报明显。霸王119句占全dev58.33%，Qwen FP35/FN13且39条格式失败，整体结果受其影响较大。一点点失败率40.91%（9/22）高于其他小品牌，霸王32.77%（39/119），表明格式失败并非均匀分布；这只是该来源样本上的差异，不能据此推断模型对品牌名称存在因果歧视。

BERT在一点点/茉莉/霸王的来源子集F1最高，TF-IDF在喜茶最高，Qwen在蜜雪最高；四品牌小子集仅19–25句、部分同串句子相关，未做独立组抽样置信区间或显著性检验，不能视为稳定品牌排名或市场结论。统计在20行brand_four_methods_comparison.csv中完整保留。

## 6. 部署成本与本机实测

{ct}

规则/TF-IDF/BERT均重载已有冻结模型，先1次完整warmup，再重复204句3次计时、取中位数，逐次预测与原记录相同；无训练、调参或重新选模型。BERT计时含分词与动态padding、batch4 FP32，Qwen为本轮逐句生成耗时之和（含decode/解析与首调用开销，输入分词在计时外）；Qwen未为吞吐更换batch或精度。因此是本机部署可行性参考，不是严格统一硬件/预热/批量的性能竞赛，也不包含训练成本。规则在这次CPU计时和模型资源方面成本最低。

Qwen主推理累计{c['primary_inference_seconds_excluding_loads']:.6f}秒，平均{c['mean_primary_ms_per_row']:.3f}ms/句；5次分段调用累计模型加载{c['primary_total_model_load_seconds']:.6f}秒、调用内wall {c['primary_invocation_wall_seconds_excluding_interpreter_start']:.6f}秒，wall未计解释器导入前开销。分段为工具时限处理，不是五次生成同样本；204个completed_ids无重复或遗漏。常驻部署可避免这5次重复加载，未虚构常驻实测数值。

峰值allocated {c['peak_gpu_allocated_bytes']:,}字节（{c['peak_gpu_allocated_bytes']/2**30:.3f}GiB）；reserved {c['peak_gpu_reserved_bytes']:,}字节（{c['peak_gpu_reserved_bytes']/2**30:.3f}GiB）。这些是PyTorch进程统计，不是整机全部显存。

主推理输入64,679 token、输出1,284 token（含EOS），精确来自本地token IDs。验收按预先固定位置[0,50,101,152,203]额外重放5句，输出token IDs完全相同，另耗输入1,514/输出27 token、生成{c['replay_generation_seconds_excluding_load']:.6f}秒；合计本地输入66,193/输出1,311，主评分仍只使用原204次生成。所有API调用/费用均为0，电费和硬件折旧未知，不编造人民币总运行成本。

## 7. 真实错误案例

完整Qwen FP67见dev_false_positives.csv、FN16见dev_false_negatives.csv，全部错例83见dev_errors.csv。以下来自已保存预测文件，包含正常解析漏报和回退漏报，不改原标签：

{et}

这些错例用于说明结果与后续研究记录，本次未据此改Prompt/解析/标签，未追加v2候选分数。

## 8. 验证与产物

- verify_five_brand_qwen.py：重新读取204逐句预测，Fraction独立复算全量指标/矩阵；重算所有Prompt/token IDs/严格解析/token费用汇总；固定5句本地重放输出token IDs完全一致。
- verify_five_brand_qwen_complete.py：独立复算四方法全量及20品牌子集P/R/F1/Macro/Accuracy与各类指标；核对ID/文本/gold/顺序；核对全部原始返回的解析状态/失败原因/回退；核对原Prompt字节/函数AST/源权重/推理参数一致；成功解析诊断、5次执行的204 ID并集也通过。
- 9项合成Prompt/解析测试通过；无开发或测试示例；依赖未变、pip check通过。原数据29文件、五品牌基线128、BERT229、历史Qwen169以及UI/候选表保护哈希核对通过。
- run_five_brand_qwen.py、advance_five_brand_qwen.py为本轮执行与日志入口；report_five_brand_qwen.py生成本报告；benchmark_five_brand_deployment.py只读验证部署计时。完整命令/stdout/stderr/返回码/耗时归档logs/和execution_logs/，源码复制code/；model_source/与model_weight_reference.json保存来源/权重定位。
- 重要文件：protocol.json、prompt.json、actual_generation_config.json、raw/*.json、dev_predictions.csv、dev_failures.csv、dev_errors.csv、four_methods_comparison.csv、paired_four_methods.csv、brand_four_methods_comparison.csv、format_failure_analysis.json、compute_accounting_including_verification.json、readback_verification.json、supplemental_verification.json、final_artifact_sha256.json。

完成run拒绝覆盖。旧实验和D展示页面未修改，本轮不运行LDA/BERTopic、不训练模型、不使用独立250。

## 9. 距离最终独立250句测试的条件

1. 仍须按现有盲标流程由两位互不参照的人工标注者完成has_need等指定字段；不向其提供模型预测，不用AI预标注冒充独立gold。本次未打开测试文件，无法断言盲标是否已有新进展；若已完成，应走回收校验。
2. 比较分歧、记录一致性，由仲裁人解决分歧/uncertain和句子粒度问题，保留原A/B标签与仲裁理由；使用既有collect_annotations.py compare/finalize流程形成可追溯gold。最终需报告实际可评分数量，不能默认250条全部天然有效。
3. 冻结测试ID/正文/gold/哈希与标注规范，并再次核对其讨论串/文档/重复簇不进入601train/204dev、few-shot或规则开发。操作应在正式测试授权阶段进行，本次未读取测试正文。
4. 测试前锁定规则/TF-IDF/BERT checkpoint、Qwen版本/Prompt/解析/回退、阈值、指标及主方法；若另研究宽松Qwen v2，先在开发阶段单独建run并冻结，不能看测试结果后修解析再宣称同一次测试。
5. 用户授权后，四方法在同一冻结有效测试集合一次性统一评测并保存逐条输出/错例/失败率/品牌指标；主开发结果和独立测试分开报告。测试错误不能继续用于调参，模型/Prompt后来改变需要新的未见测试集或明确说明探索性质。

本次完成五品牌开发阶段第四方法，尚未进行最终独立测试。
'''
    report.write_text(text,encoding='utf-8')
    dump(RUN/'model_weight_reference.json',{'model_id':'Qwen/Qwen2.5-1.5B-Instruct','revision':load(RUN/'protocol.json')['revision'],'path_relative_to_project':str((SOURCE/'model.safetensors').relative_to(ROOT)),'sha256':sha(SOURCE/'model.safetensors'),'bytes':(SOURCE/'model.safetensors').stat().st_size,'shared_frozen_local_weight':True,'quantization':'none','dtype':'bfloat16'})
    logs=ROOT/'modules/needs/experiments/setup_logs_five_brand_qwen';shutil.copytree(logs,RUN/'execution_logs',dirs_exist_ok=True)
    for name in ['run_five_brand_qwen.py','advance_five_brand_qwen.py','verify_five_brand_qwen.py','verify_five_brand_qwen_complete.py','test_five_brand_qwen_protocol.py','benchmark_five_brand_deployment.py',Path(__file__).name]:shutil.copy2(Path(__file__).with_name(name),RUN/'code'/name)
    dump(RUN/'additional_validation_commands.json',{'commands_completed_successfully':[[str(ROOT/'.venv-tfidf/Scripts/python.exe'),'-X','utf8','modules/needs/experiments/benchmark_five_brand_deployment.py','rules'],[str(ROOT/'.venv-tfidf/Scripts/python.exe'),'-X','utf8','modules/needs/experiments/benchmark_five_brand_deployment.py','tfidf'],[str(ROOT/'.venv-bert/Scripts/python.exe'),'-X','utf8','modules/needs/experiments/benchmark_five_brand_deployment.py','bert'],[str(ROOT/'.venv-bert/Scripts/python.exe'),'-X','utf8','modules/needs/experiments/verify_five_brand_qwen_complete.py']], 'note':'Measured timings and benchmark results in deployment_*.json; supplementary metrics/tests in supplemental_verification.json and logs/protocol_tests.*. No elapsed times fabricated for commands without wrapper.'})
    dump(RUN/'final_artifact_sha256.json',{str(p.relative_to(RUN)):sha(p) for p in sorted(RUN.rglob('*')) if p.is_file() and p.name!='final_artifact_sha256.json'})
    print(json.dumps({'report':str(report),'four_methods':rows,'files':len(check_manifest(RUN))},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
