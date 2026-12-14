"""Generate a report from frozen local LLM artifacts; never modify predictions."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "modules/needs/experiments/runs/20261212_llm_qwen_v1"

def main():
    target = RUN / "D模块_大模型开发集实验与四方法对比报告.md"
    if target.exists():
        raise FileExistsError(target)
    m = json.loads((RUN / "metrics.json").read_text(encoding="utf-8"))
    c = json.loads((RUN / "cost_and_tokens.json").read_text(encoding="utf-8"))
    v = json.loads((RUN / "readback_verification.json").read_text(encoding="utf-8"))
    with (RUN / "four_methods_comparison.csv").open(encoding="utf-8-sig", newline="") as f:
        comparison = list(csv.DictReader(f))
    with (RUN / "dev_predictions.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    lines = [
        "# D模块：本地大模型需求识别与四方法开发集对比", "",
        "本次实际完成85句离线零样本推理。大模型完整流程F1=0.588235，严格解析成功64/85；21句格式失败按推理前冻结的规则回退为0。结果已保留，不改标签、提示或解析规则追分。代码与产物核验通过不代表模型质量达标，本轮未设质量验收阈值。", "",
        "## 1. 数据范围与比较条件", "",
        "沿用20261211_v1冻结数据：255训练句（162负、93正）、85开发句（55负、30正），来自喜茶、蜜雪冰城、茉莉奶白、一点点。LLM不拟合训练数据、不选few-shot示例，输入仅为相同原始sentence_text；四种方法的85个ID、文本、标签及顺序均已核验一致。独立250句未用于训练、提示或评测；霸王茶姬501句待人工确认，未纳入。25句uncertain继续排除。", "",
        "标签为单人复核、包含AI辅助来源，不能称为独立双人金标准。当前开发集曾用于TF-IDF参数与BERT checkpoint选择，因此比较是开发实验；不同方法的调参预算不同。公开社媒文本与预训练语料是否重合无法完全排除。", "",
        "## 2. 模型方案、授权与实际环境", "",
        "实际使用Qwen/Qwen2.5-1.5B-Instruct，固定revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306。官方源仓库模型卡、Apache-2.0许可证及源文件SHA256已归档，权重LFS SHA256验证通过。实际参数1,543,714,304，权重3,087,467,144字节。未进行任务微调，复现使用原预训练权重与冻结协议，不生成虚构的微调checkpoint。", "",
        "复用已有隔离.venv-bert：Python3.14.7、torch2.11.0+cu128、Transformers4.57.6，RTX4050 Laptop 6GB，BF16/SDPA。本次未安装或升级依赖，pip freeze前后相同，pip check通过。原Streamlit环境和展示不变。模型公开下载后，评论推理以local_files_only和离线环境执行，无评论上传、无付费API调用。", "",
        "方案评估及公开文档快照见assessment/方案评估_本地优先_无付费调用.md。本地1.5B适合现有显存；7B级16位权重约14GB，需要另选量化方案或硬件并核对版本/许可证。API备选DeepSeek的模型别名、当日价格及预算假设见快照，价格是估算条件，不是实际账单。API会上传评论，执行前仍需用户付费及上传授权，并核对适用条款、保留政策和实际服务版本；本次未读取密钥或创建付费请求。", "",
        "## 3. 推理前冻结的协议", "",
        "完整提示见prompt.json，协议见protocol.json。需求包含实际消费者痛点、改进期待和建议，不要求出现‘希望’；排除单纯情绪、玩笑、购买欲和无具体需求的信息提问。输入被视为待判文本而非可执行指令。仅允许JSON对象{\"has_need\":0}或{\"has_need\":1}，无解释。无few-shot，无开发集示例。", "",
        "temperature=0语义对应do_sample=False贪心生成；实际GenerationConfig.temperature/top_p/top_k为None（采样关闭），seed42、num_beams1、max_new_tokens32、batch1、BF16、无截断。单句一次生成，无格式修复和基于错误的重试。", "",
        "严格json.loads解析，拒绝重复键、额外字段、布尔/浮点/字符串标签、代码围栏和解释文字。预先固定失败回退为0，保留全部85句用于完整流程评测，并另报覆盖率和有效输出子集诊断；不得事后把裸数字直接认作合法JSON对象来提高原成绩。", "",
        "## 4. 四方法相同85句结果", "",
        "指标均调用evaluate_rules.metrics()，正类为has_need=1；混淆矩阵行gold、列prediction，类别顺序[0,1]。BERT采用预先指定的主seed42 checkpoint，不挑最高种子。", "",
        "| 方法 | P | R | F1 | Macro-F1 | Accuracy | TN/FP/FN/TP |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for x in comparison:
        lines.append("| " + x["model"] + " | " + " | ".join(f"{float(x[k]):.6f}" for k in ["precision","recall","f1","macro_f1","accuracy"]) + " | " + "/".join(x[k] for k in ["TN","FP","FN","TP"]) + " |")
    lines += ["", "LLM这一行包含21句失败回退，代表模型＋提示＋严格解析＋失败策略的完整流程。不能将其描述为85句均成功获得规范模型判定。", "",
        "| 方法 | 优点 | 本次局限 |",
        "|---|---|---|",
        "| 规则v1 | 透明、轻量；精确率最高，误报1句 | 漏报14句，隐含痛点覆盖不足 |",
        "| TF-IDF＋逻辑回归 | 本地训练成本低，召回较规则提升 | 14句误报；训练F1=1.0而开发F1=0.705882，有过拟合信号 |",
        "| BERT主seed42 | 本次开发F1、Macro-F1及准确率最高 | 小样本且开发集选epoch；训练F1=0.890173与开发差0.083156，仍需独立测试 |",
        "| 本地Qwen1.5B零样本 | 无任务训练，召回较高，评论本地处理 | 30句误报，21句格式失败；当前小模型与单提示表现有限 |", "",
        "这不能推出‘所有大模型不如BERT’：本次只测一个1.5B指令模型及一个固定零样本协议，未测更大模型、API或train-only few-shot。", "",
        "## 5. 格式失败与类别偏差", "",
        f"严格成功{m['successful_parses']}/85，覆盖率{m['coverage']:.6%}，失败{m['failures']}。其中19句返回裸数字（15个1、4个0），另2句带代码围栏。21句失败的真实标签为18负3正，回退产生18个TN及3个FN。因而部分‘判对负例’来自失败策略，不能算作成功的模型分类能力。", "",
        "有效输出64句子集：混淆矩阵[[7,30],[2,25]]，P=0.454545、R=0.925926、F1=0.609756、Macro-F1=0.457052、Accuracy=0.500000。该子集标签分布改变（37负27正），仅作解析诊断，不与其他方法85句成绩直接排名。", "",
        "完整流程预测正例55句，真实正例30句，明显偏向报需求；负类Recall=25/55=0.454545。完整矩阵[[25,30],[5,25]]。本方法无任务训练，训练F1和训练/开发拟合差距不适用。当前提示只有一版，无根据开发错误重调；未来若继续调提示必须保留版本与全部尝试，防止对开发集过拟合。", "",
        "| 来源品牌 | n | P | R | F1 | Macro-F1 |", "|---|---:|---:|---:|---:|---:|"]
    for b,x in m['by_source_brand'].items():
        lines.append(f"| {b} | {x['n']} | {x['precision']:.6f} | {x['recall']:.6f} | {x['f1']:.6f} | {x['macro_f1']:.6f} |")
    lines += ["", "## 6. 实际错例（保持原人工标签）", ""]
    ids = ['DEV_n_69840960000000000e00d3d6_515_547','DEV_n_6afe88da000000002b030b02_637_678','DEV_c_6af5dc220000000012039718_0_16','DEV_n_69935584000000001a0201a4_0_68']
    byid = {x['sentence_id']:x for x in rows}
    for sid in ids:
        x=byid[sid]
        lines += [f"- `{sid}`：gold={x['has_need_gold']}，预测={x['prediction']}，状态={x['parse_status']}；原始返回`{x['raw_return']}`。原句：{x['sentence_text']}", ""]
    lines += ["上述涉及行业叙述误报、实际改配需求因格式失败漏报及等待痛点识别不足。全量错例35句见dev_errors.csv，全部失败21句见dev_failures.csv；不据此更改人工标签。", "",
        "## 7. 成本、token与运行验证", "",
        f"正式85句：输入{c['local_input_tokens']:,} tokens，生成{c['local_generated_tokens_including_eos']:,} tokens（包含EOS），总生成耗时{c['inference_seconds_excluding_loads']:.6f}秒，排除模型加载、下载及验证。峰值GPU allocated {c['peak_gpu_memory_bytes']:,}字节。API调用0次、API费用0元；本地电费/硬件成本未测量，不称总成本为零。", "",
        f"额外5句固定位置重放只用于复核，未替换预测：输入{v['replay_extra_local_input_tokens']:,}、输出{v['replay_extra_local_output_tokens']} tokens，生成{v['replay_generation_seconds']:.6f}秒。合计已观察输入29,994、输出598 tokens，正式与复核分开入账。精确生成token IDs均归档。", "",
        "已独立用Fraction手算复核P=5/11、R=5/6，F1/Macro-F1/Accuracy=10/17；重建85句prompt/token及解析状态，5句重放token IDs完全相同。9项LLM协议＋9项实验工具＋11项标注流程合成测试，共29项通过；这些是软件核验，不是额外真实标注评测。pip check通过。", "",
        "原规则及数据54文件、TF-IDF50文件、BERT160文件哈希不变；D展示、app.py和霸王候选工作簿哈希不变。详见readback_verification.json、verification.json及logs/；命令、退出码、stdout/stderr均保留。", "",
        "## 8. 产物与复现", "",
        "- prompt.json / protocol.json：推理前冻结提示、失败策略、模型与源哈希。",
        "- raw/：逐句完整聊天、原始返回、输入/输出token IDs、解析、原因、耗时。",
        "- dev_predictions.csv / dev_errors.csv / dev_failures.csv：85条预测、35条错例、21条失败。",
        "- metrics.json / confusion_matrix.csv：完整85句、有效输出诊断与品牌指标。",
        "- paired_four_methods.csv / four_methods_comparison.csv：配对预测与四方法指标。",
        "- cost_and_tokens.json / compute_accounting_including_verification.json：正式与额外复核成本。",
        "- code/ / model_source/ / requirements.lock.txt / logs/：源码、模型来源、环境及执行记录。",
        "- artifact_sha256.json：原评分产物哈希；final_artifact_sha256.json：新增报告与日志后的清单。", "",
        "在项目根目录用.venv-bert/Scripts/python.exe -X utf8执行modules/needs/experiments/run_llm.py的init、infer --count 25（分段重复至85句）、finalize，再执行verify_llm_run.py。当前run已完成，init和后续写入拒绝覆盖；若另做实验须显式建立新run和版本，先修改入口的目标配置，不能删除本run重跑。原权重在pretrained/Qwen2.5-1.5B-Instruct/，原模型检查点及SHA256保留。", "",
        "## 9. 最终独立测试前还缺什么", "",
        "1. 由未参与开发的另外两人完成封存250句盲标，检查覆盖的品牌/正负分布、分歧与一致性，由人工仲裁，冻结gold及哈希。不得让模型预测冒充人工金标准。",
        "2. 冻结四种最终方法的代码、训练数据、BERT checkpoint、提示/示例/模型版本、阈值、解析和失败策略。所有选择在开封前完成，不按测试成绩换提示或模型；API方案须先确认付费、隐私和预算。",
        "3. 核查训练/开发/测试的讨论串、同文档、完全/近重复连通组泄漏；测试仅在所有方法冻结后统一评测相同ID，保留失败率与原始返回。当前四品牌结果不能替代五品牌结论。",
        "4. 用户继续分批复核霸王501句。280句与现有dev处于保守连通组，不能直接追加训练；完成后另建五品牌数据v2，处理模板桥接与泄漏、重新划分并重跑相应比较，保留当前v1成果。未经确认的候选与uncertain不得成为正式gold。", "",
        "本轮D模块展示页面保持原状；规则v1、TF-IDF与BERT v2历史成果完整保留。"]
    target.write_text("\n".join(lines)+"\n", encoding="utf-8")
    print(target.relative_to(ROOT))

if __name__ == "__main__":
    main()
