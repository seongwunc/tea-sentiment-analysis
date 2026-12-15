"""Write the truthful development-only experiment report and handoff section32."""
import json,shutil
from pathlib import Path
import joblib
from prepare_annotation import ROOT,read_csv,sha
from train_tfidf import dump


def main():
    run=ROOT/'modules/needs/experiments/runs/20261212_tfidf_v1';pack=ROOT/'annotation/needs_bawang_sentence_review_20261212_v1'
    report=run/'D模块_TFIDF开发集实验与霸王茶姬复核报告.md'
    if report.exists():raise FileExistsError('Do not overwrite the delivered report')
    m=json.loads((run/'metrics.json').read_text(encoding='utf-8'));s=json.loads((pack/'summary.json').read_text(encoding='utf-8'))
    v=json.loads((run/'readback_verification.json').read_text(encoding='utf-8'));env=json.loads((run/'environment.json').read_text(encoding='utf-8'))
    a=m['dev'];b=m['rules_v1'];c=json.loads((run/'selected_config.json').read_text(encoding='utf-8'))
    table='| 算法 | Precision | Recall | 正类F1 | Macro-F1 | Accuracy | FP | FN |\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
    for name,x in [('冻结规则法v1',b),('TF-IDF＋逻辑回归',a)]:table+=f"| {name} | {x['precision']:.6f} | {x['recall']:.6f} | {x['f1']:.6f} | {x['macro_f1']:.6f} | {x['accuracy']:.6f} | {x['confusion_matrix']['FP']} | {x['confusion_matrix']['FN']} |\n"
    bybrand='| 采样品牌 | 开发句数 | Precision | Recall | F1 |\n|---|---:|---:|---:|---:|\n'
    for brand,x in m['by_source_brand'].items():bybrand+=f"| {brand} | {x['n']} | {x['precision']:.4f} | {x['recall']:.4f} | {x['f1']:.4f} |\n"
    errors=read_csv(run/'dev_errors.csv');examples=[]
    for error_type in ['FP','FN']:
        for r in [x for x in errors if x['error_type']==error_type][:3]:
            excerpt=r['sentence_text'].replace('\n',' ')[:200]
            examples.append(f"- {error_type} `{r['sentence_id']}`：人工标签{r['has_need_gold']}，预测{r['prediction']}，需求概率{float(r['probability_need']):.6f}。原句{'节选' if len(r['sentence_text'])>200 else ''}：{excerpt}")
    text=f'''# D模块 TF-IDF开发集实验与霸王茶姬复核报告

日期：2026-12-12。模型已实际训练及复现；仅开发集实验，不是最终独立测试结果。未训练BERT，未调用LLM，未修改D模块HTML或Streamlit展示。

## 数据与冻结边界

沿用 `20261211_v1/data/train.csv` 255句（162负、93正），`dev.csv` 85句（55负、30正），25 uncertain仍排除。训练/开发仍来自喜茶、蜜雪冰城、茉莉奶白、一点点，霸王茶姬正式样本0。旧run的54个文件与冻结清单逐一一致，原始400和300标签未修改。规则v1代码、配置、首轮预测和F1保留原处。

人工来源是黄俊乐单人复核、存在AI辅助讨论；第二轮45句有AI预标再经用户确认记录。保留原annotator/review_date/notes及来源哈希，不把AI算第二标注员，不将现有训练/开发标注称为双人独立金标准。日期差异沿用上轮说明，不补造日期。品牌是采样来源，不能直接认为每句痛点针对该品牌。句子口径沿用已冻结的强标点片段，部分无强标点长文本仍较长，本轮不改变输入边界。

## 环境与运行

专用 `.venv-tfidf`，Python {env['python'].split()[0]}；scikit-learn {env['sklearn']}、SciPy {env['scipy']}、NumPy {env['numpy']}，具体全量依赖见 `requirements.lock.txt`。实际导入及12次拟合成功。未执行项目requirements重装；基础Python的sklearn/scipy仍为缺失，说明本轮安装隔离于原项目基础环境。

环境创建先因沙箱临时目录权限导致ensurepip失败，随后获准在隔离环境运行ensurepip与pip安装。安装命令等待超时后，后台安装完成；最终pip列表、实际导入、训练和保存模型回读均成功，不能把等待超时解释为实验失败。

```powershell
& '.venv-tfidf/Scripts/python.exe' -X utf8 modules/needs/experiments/train_tfidf.py
& '.venv-tfidf/Scripts/python.exe' -X utf8 modules/needs/experiments/prepare_bawang_review.py
& '.venv-tfidf/Scripts/python.exe' -X utf8 modules/needs/experiments/verify_tfidf_run.py
```

前两条执行后拒绝覆盖既有目录；如需复现实验，TF-IDF传新的 `--out`，候选生成需明确建立新的标注包版本，不能覆盖已填表格。安装复现可在新的虚拟环境中使用本run的 `requirements.lock.txt`，不把虚拟环境本体作为课程提交依赖。

## 固定搜索协议与拟合范围

在首次拟合/开发评分前写入 `protocol.json`。字符TF-IDF（无需分词），ngram为(1,3)/(2,4)，alpha为0.1/1/10，class_weight为None/balanced，共12组。min_df=1、sublinear_tf=True、L2归一化、smooth_idf=True；逻辑回归lbfgs、L2、max_iter=2000、tol=1e-6、seed=20261212。所有候选收敛，完整warning/迭代数及耗时留在search_results.json。

scikit-learn 1.10的alpha=1/C，使用新alpha接口避开已弃用C；搜索等价C=10/1/0.1。预先固定选优标准：开发Macro-F1最高，再比较正类F1、Accuracy，最终同分取最早候选。概率阈值固定0.5，没有依据错例扩大搜索或调整阈值。

词表、IDF、逻辑回归、balanced类别权重全部只用255句训练。85句仅transform/predict及选参，模型选定后没有用train+dev重新拟合。最终选择 `{c['candidate_id']}`：字符1–3gram、alpha={c['alpha']}（C={c['equivalent_C']}）、balanced。全部候选的85条预测保存在search_predictions/，并非只保留最好的一组。

## 实际结果：完全相同的85条开发样本

{table}
正类F1提升{(a['f1']-b['f1'])*100:.4f}个百分点，但Macro-F1下降{(b['macro_f1']-a['macro_f1'])*100:.4f}个百分点、Accuracy下降{(b['accuracy']-a['accuracy'])*100:.4f}个百分点。规则识别16/30需求，TF-IDF识别24/30；代价是负例误报1→14，不能说TF-IDF全面胜出。相同ID、顺序和标签已断言核对。

矩阵真实标签为行、预测为列，标签顺序[0,1]：规则 `[[54,1],[14,16]]`；TF-IDF `[[41,14],[6,24]]`。完整20条错例见 `dev_errors.csv`，不是生成的示例：

{chr(10).join(examples)}

## 过拟合、类别及来源偏差

训练F1={m['train']['f1']:.6f}，开发F1={a['f1']:.6f}，差距{m['train_dev_f1_gap']:.6f}，有明显过拟合信号；训练集满分只是重代入结果，不能证明泛化好。255句、稀疏字符特征、开发集选12组参数均限制结论，没有独立测试可确认最终泛化能力。没有用独立测试调参或看错例。

开发实际正例30/85=35.29%，模型预测正例38/85=44.71%，表现为相对过报需求。balanced权重减轻未加权部分参数几乎全预测负类的问题，但也带来14个FP。正类召回0.8、负类召回41/55=0.7455。以下均是样本很少的采样品牌分数，不能推断真实全市场表现：

{bybrand}
一点点F1约0.5263，来源表现不均衡。当前没有霸王茶姬训练/开发样本，更不能将分数宣传成五品牌或霸王茶姬专用模型成绩。

## 霸王茶姬候选准备

复核原400条CSV、原300条工作簿和另存300工作簿的当前SHA256，均与冻结来源一致；400及300原字段逐格对照冻结记录通过。旧400依然不自动纳入：293条历史确认范围不明，400条署名未具名，27条摘录非当前原文逐字子串、96条全文不同、29条原notes含待确认、9条官方来源，旗标可以重叠，不代表400条全错或全是AI。

300为文档级91正209负，不能复制给每个句子。旧400有71条霸王记录。以冻结canonical原文切强标点整句，300得到439句次，旧400中王霸摘录逐字匹配后覆盖63句次，共502句次；规范化重复合并1次，得到 **501句待确认候选**（438句仅300来源、62句仅旧400来源、1句双方来源），所有最终标签/标注人/日期留空。旧来源标签、摘录、AI辅助记录保留在独立management，不在标注表预填答案。

Excel：`annotation/needs_bawang_sentence_review_20261212_v1/霸王茶姬_句子级需求_待人工确认.xlsx`。前252句为单有效片段文档；后249句来自多句文档及旧摘录覆盖的整句。先填前252句也可以，不能将它们提前当可靠金标准；仍需人判断。正例填has_need_gold=1和需求类型；负例填0、类型留空；疑难填uncertain并解释。填写真实姓名及日期，当前不要求topic_label_gold。

另8条旧摘录与canonical不逐字一致，单独原文核对；1个300文档没有有效片段而排除。见management/旧来源差异_8条摘录及1条无有效句.xlsx，不能把8条摘录自动改写成需求句或造标签。

## 新数据版本与泄漏约束

501候选预留测试组重合0，与现有365目标规范化完全重复0，当前定义下候选内部/与365的三元组近重复命中0。每个代表句及502来源句次都核验字符偏移，来源副本和回读Excel完全一致。

候选与现有365保守连通组关系：**dev 280句、train 6句、excluded 3句、无现有组重合212句**。这些只是来源组关系，不是新split分配。全底表原有巨大连通组由重复句传递形成，可能包含模板桥；不能据此把280句直接拿去训练并继续评估原dev。原v1保持，未来收回人工标注后必须另建v2，审查模板桥并按讨论串/重复簇重划，重新排除既定独立测试预留组。不依据本轮成绩挑新划分，不把已暴露开发样本作为新的独立测试。

## 验证及下一步

模型joblib回读预测逐条完全复现；人工Fraction复算P=12/19、R=4/5、F1=12/17、Macro-F1=77/102、Accuracy=13/17，与sklearn一致；词表及IDF独立只用train重拟合逐项相同，dev独有ngram入词表数0。20条错例与完整预测重新筛选一致。旧run54文件哈希不变。独立测试的test_master、标注A/B及gold均未打开。

`test_experiment_pipeline.py`9项、`test_annotation_workflow.py`11项实际通过；回读验证exit0，日志与执行命令保存在logs/及validated_executions.json。完整新产物最终清单见final_artifact_sha256.json。

BERT的数据侧已具备四品牌初步对比输入，无需等501句全标完才做初步运行；若目标是五品牌/霸王茶姬，需要先补句子级确认并建v2。当前环境仍没有torch、transformers、datasets、accelerate，也没有HuggingFace权重缓存，尚不能直接启动BERT训练。实际GPU为{v['bert_environment']['gpu']}；显卡可见不等于PyTorch CUDA已验证。下一步需单独兼容环境、预训练中文权重和CUDA小批次验证，再冻结训练参数/开发选优流程，不能根据独立测试调参。LLM另需授权模型/API、固定提示、只从train取示例和完整输出记录。最终统一比较仍等待独立测试双人盲标、仲裁及冻结。
'''.replace('旧400中王霸摘录','旧400中霸王茶姬摘录')
    report.write_text(text,encoding='utf-8')
    guide='''# 霸王茶姬句子级复核：从这里开始

打开同目录 `霸王茶姬_句子级需求_待人工确认.xlsx`，在“标注”工作表按行填写。

本轮501句，前252句优先；它们是候选，不是已经确认的训练数据。只判断sentence_text整句。

- has_need_gold：1=有实际痛点/期望/建议/未满足；0=没有；uncertain=无法确定，并写uncertainty_reason。
- need_type_gold：正例选痛点/期望/建议/未满足；负例留空。无需填写topic_label_gold。
- 填真实annotator及review_date；疑问可在notes记录。不要更改ID、原句及隐藏的来源字段。

所有最终标签为空，没有预填AI答案。以前的文档标签及旧400摘录保存在management中作来源追溯，不是本表句子答案。

另有8条旧摘录原文差异需核对，见management/旧来源差异_8条摘录及1条无有效句.xlsx；其中另1行是无有效片段文档，可保留排除。

标完后回传本工作簿即可，501句无需一次全部完成；不能用未确认或uncertain填充正式金标准。当前v1训练255/开发85保持；280个候选属于当前开发数据的保守连通组，不可直接追加训练。回收后另建v2，先检查讨论串、模板桥、重复/近重复及测试预留组，再分训练/开发。
'''
    (pack/'开始复核.md').write_text(guide,encoding='utf-8')
    model=joblib.load(run/'model.joblib')
    params={name:est.get_params(deep=False) for name,est in model.steps}
    (run/'model_parameters.json').write_text(json.dumps(params,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
    for name in ['verify_tfidf_run.py','report_tfidf_run.py','prepare_bawang_review.py']:
        shutil.copy2(Path(__file__).with_name(name),run/'code'/name)
    handoff=ROOT/'PROJECT_CONTEXT_FOR_CODEX.md';original=handoff.read_text(encoding='utf-8')
    title='## 32. 2026-12-12 TF-IDF实际训练、同85句开发对比及霸王句子复核包'
    if title in original:raise ValueError('Handoff already updated')
    section=f'''

{title}

- 用户授权实际训练TF-IDF＋逻辑回归，保留规则v1/原255训练85开发，不改D展示、不训BERT、不读独立测试调参。本轮真实运行成功，run `modules/needs/experiments/runs/20261212_tfidf_v1/`，报告 `D模块_TFIDF开发集实验与霸王茶姬复核报告.md`。
- 隔离 `.venv-tfidf`：Python3.14.7、sklearn1.10.0、scipy1.18.1、numpy2.5.5、joblib1.6.0，requirements.lock/environment存档。基础Python仍无sklearn/scipy，未重装Streamlit项目requirements。venv不作为提交文件，.gitignore新增.venv-tfidf/。
- 固定12组字符TF-IDF(1,3)/(2,4)×alpha0.1/1/10×None/balanced，先存protocol再拟合，dev Macro-F1优先选参、同分按正类F1/Accuracy/原顺序，阈值0.5固定。sklearn1.10使用alpha=1/C接口。仅255 train拟合词表/IDF/LR/类权重，dev85只评估选参，无train+dev重训。选lr_02：1–3gram、alpha0.1(C10)、balanced；12组全收敛，所有候选预测留存。
- TF-IDF实际dev P={a['precision']:.9f}、R={a['recall']:.9f}、F1={a['f1']:.9f}、Macro-F1={a['macro_f1']:.9f}、Accuracy={a['accuracy']:.9f}，矩阵[[41,14],[6,24]]，14FP6FN。相同85ID/gold/顺序对比冻结规则F1=0.680851064、Macro-F1=0.779449922、Acc=0.823529412、矩阵[[54,1],[14,16]]。正类F1提高2.5031个百分点，但Macro-F1/Accuracy下降，不能说全面优于规则。训练F1=1.0，有明显过拟合信号；实际正例30，预测38，有过报倾向。一点点dev F1=.5263。四品牌初步开发分数，不是独立测试，也不是五品牌结果。
- 当前400/原300/另存300及corpus哈希与冻结来源一致，原400/300字段逐格核验。旧400无新增自动gold；历史确认/未具名/原文差异等原因保持原审计。原300是91正209负文档级，未给每句继承标签。
- 新 `annotation/needs_bawang_sentence_review_20261212_v1/霸王茶姬_句子级需求_待人工确认.xlsx`：501句最终标签/人名/日期全空，优先前252单句文档；300来源439句次+旧400中王霸71条中63条逐字匹配所覆盖63句次=502句次，去重1。438句仅300、62句仅400、1句双来源。管理资料保留旧标签/原摘录/AI辅助/偏移；8条摘录非逐字原文、1文档无有效片段，另有差异Excel。无需topic_label_gold，填has_need_gold、正例need_type_gold及真实来源，uncertain排除。
- 501候选测试预留组重合0、与365同目标0、当前近重复筛查0。**保守组关系dev280/train6/excluded3/无现有组重合212**，绝不能把280句直接追加当前训练后仍评原dev。未新增gold、未改v1split；未来人工回收后另建v2，审查巨大连通组模板桥，重查讨论串/重复/测试预留再分组划分。
- train_tfidf.py实际训练；prepare_bawang_review.py生成候选；verify_tfidf_run.py独立回读；report_tfidf_run.py生成报告及交接。模型joblib预测完全复现，Fraction独立指标与sklearn相符，训练专属词表/IDF复拟合相同、dev独有ngram入表0，旧run54文件不变、全部空标签/502来源逐字偏移回读通过。原流程9+11=20项测试exit0，日志/执行命令及全产物哈希留存。
- BERT目前仅数据可开始四品牌初步对比；torch/transformers/datasets/accelerate缺、HF权重缓存不存在。RTX4050Laptop6141MiB可见，CUDA训练未验证；须独立兼容环境+中文预训练权重+实际GPU小批次验证。本轮未安装BERT依赖/下载权重/训练。五品牌需霸王人工确认及v2；最终比较还需250独立测试双人盲标仲裁冻结，不能用test调参。用户下一步优先复核Excel前252句；可以分批回传。
'''.replace('旧400中王霸71条','旧400中霸王茶姬71条')
    handoff.write_text(original.rstrip()+section,encoding='utf-8')
    readme=ROOT/'modules/needs/experiments/README.md'
    with readme.open('a',encoding='utf-8') as f:
        f.write('''\n\n## 2026-12-12 TF-IDF实验已运行\n\n最新run：`runs/20261212_tfidf_v1/`，255句train拟合、85句dev选12组参数。TF-IDF＋LR正类F1=0.705882、Macro-F1=0.754902、Accuracy=0.764706，14FP6FN。规则v1原run保持：F1=0.680851、Macro-F1=0.779450；TF-IDF召回更高，但误报更多、Macro-F1更低。均是开发成绩，不是独立测试。训练F1=1.0，存在过拟合信号。\n\n使用专用`.venv-tfidf/Scripts/python.exe`运行`train_tfidf.py`（新run可用--out），`verify_tfidf_run.py`回读模型、数据与候选表，`report_tfidf_run.py`生成报告。版本、完整搜索、模型、85条预测和错例、每品牌结果、执行日志及验证记录都在新run；不重写原规则run或D展示。\n\n霸王候选：`annotation/needs_bawang_sentence_review_20261212_v1/`，501句标签全空，优先前252句；另8条摘录差异待查，1文档无有效句。280句与当前dev同保守连通组，候选不能直接加入train；回收后另建v2并重新核对分组。当前未纳入霸王gold、未训练BERT、未打开独立测试表。\n''')
    print(str(report));print(str(pack/'开始复核.md'))


if __name__=='__main__':main()