"""Render frozen five-brand baseline results without model or label changes."""
import json
from pathlib import Path
from prepare_annotation import ROOT,read_csv

def main():
    run=ROOT/'modules/needs/experiments/runs/20261212_five_brand_baselines_v2'
    out=run/'D模块_五品牌规则法与TFIDF开发集实验报告.md'
    if out.exists():raise FileExistsError(out)
    load=lambda p:json.loads(p.read_text(encoding='utf-8'))
    tf=load(run/'tfidf_lr/metrics.json');rule=load(run/'rules_v1/metrics.json');selected=load(run/'tfidf_lr/selected_config.json');trials=load(run/'search_results.json')
    rows=read_csv(run/'two_methods_comparison.csv')
    lines=['# D模块五品牌v2：规则法与TF-IDF＋逻辑回归开发集实验','','两种方法已实际完成，使用冻结601句训练/204句开发；规则沿用原v1，TF-IDF从零拟合12组固定配置并按开发Macro-F1选择。选中TF-IDF正类F1=0.662069，规则F1=0.500000。软件与数据验证通过，不代表已达预设质量门槛，本轮未定义质量通过阈值。','','## 数据与实验边界','','数据来自20261212_five_brand_data_v2：train601=387负214正，dev204=133负71正。旧四品牌340确定＋霸王465确定且粒度可用，共805。另60uncertain和1待分句不参与训练或评测。原标签、ID、逐字文本与来源字段均未改。五品牌是采样brand_primary，非每句需求目标品牌gold。','','单人复核及AI辅助历史仍是限制，不能称双人独立金标准。原最大保守连通组件259纳入句整体在训练，霸王dev119句仅25组，独立样本数小于句子数。旧train54句进入新dev，因此本次TF-IDF每个候选均重新拟合；不加载旧任务模型。dev此前已在项目开发中暴露，当前成绩属于开发，不是盲测。独立250目标与gold未打开。','','## 运行环境与推理前协议','','沿用隔离.venv-tfidf：Python3.14.7、scikit-learn1.10.0、scipy1.18.1、numpy2.5.5、joblib1.6.0；无安装升级，pip freeze前后相同且pip check通过。全本地CPU运行，付费API调用0，不读取密钥。模型/数据/代码哈希与环境锁归档。','','protocol.json在新规则评分和任何拟合前冻结。规则v1代码及评测函数与首次run归档SHA256相同，无错误驱动修规则。输入只有原sentence_text，不向分类器传品牌/ID/标签/来源等元数据。','','TF-IDF字符ngram(1,3)/(2,4) × alpha(.1,1,10) × class_weight(None,balanced)，固定12组，alpha=1/C，L2/lbfgs、max_iter2000、tol1e-6、seed20261212；阈值.5。仅train601拟合词表/IDF/分类器和类别权重；dev204只推理与选择，按最高Macro-F1，再正类F1、Accuracy、最早配置破同分，无train+dev重拟合。原文不截断。','','## 同204句结果','','| 方法 | Precision | Recall | F1 | Macro-F1 | Accuracy | TN/FP/FN/TP |','|---|---:|---:|---:|---:|---:|---|']
    for r in rows:lines.append('| '+r['model']+' | '+' | '.join(f"{float(r[k]):.6f}" for k in ['precision','recall','f1','macro_f1','accuracy'])+' | '+'/'.join(r[k] for k in ['TN','FP','FN','TP'])+' |')
    lines+=['','正类为有需求；混淆矩阵行gold、列prediction，顺序[0,1]。规则[[129,4],[46,25]]，TF-IDF[[107,26],[23,48]]。TF-IDF相对规则F1增加0.162069，少23漏报、多22误报；Accuracy只增加1/204。多数类全预测0的Accuracy=133/204=0.651961、正类F1=0，不能只用Accuracy评价不平衡分类。','','## 参数选择与过拟合','',f"选中{selected['candidate_id']}：ngram={selected['ngram_range']}、alpha={selected['alpha']}（C={selected['equivalent_C']}）、class_weight={selected['class_weight']}。12模型均收敛，所有候选模型/训练与开发逐条预测及错例/完整成绩均保存。不是只留下最好结果。",'',f"选中模型train F1={tf['train']['f1']:.6f}，dev F1={tf['dev']['f1']:.6f}，差距={tf['train_dev_f1_gap']:.6f}，有明显过拟合信号。词表已复核仅来自训练；这种差距不自动等于数据泄漏，也不能因词表无泄漏就认定没有过拟合。",'','开发预测正例74/204，实际71/204；整体数量接近仍有26FP/23FN，不能据此称无类别问题。未加balanced且alpha10的lr_05/lr_11在开发全判0，完整保留，没有为了得分扩大搜索。最终类别性能：正类Recall48/71=.676056，负类Recall107/133=.804511。概率是模型分数，未做校准，不能称为真实正确率。','','| 来源品牌 | n | 规则F1 | TF-IDF F1 | TF-IDF FP | TF-IDF FN |','|---|---:|---:|---:|---:|---:|']
    for b in sorted(tf['by_source_brand']):
        m=tf['by_source_brand'][b];lines.append(f"| {b} | {m['n']} | {rule['by_source_brand'][b]['f1']:.6f} | {m['f1']:.6f} | {m['confusion_matrix']['FP']} | {m['confusion_matrix']['FN']} |")
    lines+=['','品牌子集较小且同讨论串相关，分数差异不是显著性结论。霸王119句FP10/FN16，F1=.657895；不等于霸王全部评论需求识别水平。','','## 真实错例','','以下完全按原人工标签评估，不为模型分数改标；完整文件中保留原句和所有来源字段。']
    for method in ['rules_v1','tfidf_lr']:
        errors=read_csv(run/method/'dev_predictions_errors.csv')
        lines+=['',f'### {method}']
        for error_type in ['FP','FN']:
            for r in [r for r in errors if r['error_type']==error_type][:2]:lines+=['',f"- {error_type} `{r['sentence_id']}`，gold={r['has_need_gold']}、预测={r['prediction']}：{r['sentence_text']}"]
    lines+=['','规则可因“老品回归”事实描述误报，也会漏掉没有典型触发词的配料、配置和体验痛点；TF-IDF增加召回但存在语境/否定/一般消费表达误判。例句仅作误差解释，不用于本次追加调参。','','## 独立验证与运行记录','','独立Fraction复算12候选的train/dev及最终品牌指标；规则F1=1/2、TF-IDF F1=96/145。加载选中joblib后重现全部601/204预测及概率。另新建同配置模型只用601句重拟合，词表、IDF、完整系数及截距精确一致；这一验证拟合不参与参数选择，是正式12次之外额外1次复现检查。规则204逐句回放一致，FP/FN文件与预测筛选一致。','','9项实验工具合成测试与pip check通过。原数据/历史四方法/展示510文件哈希不变，开发204ID/原文/gold/顺序两方法一致。staging artifact_sha256.json在finalize输出日志闭合前生成，唯一后续变化为该次stdout追加；independent_verification明确记录，最终final_artifact_sha256.json覆盖闭合日志，未改预测/模型/指标。','','首个入口解析曾因新脚本一处括号错误退出；在init/冻结协议/任何拟合前修复，未生成部分实验run，也未据成绩改代码。后续init、12正式候选、finalize和verify均成功，执行命令/退出码/运行日志保存。','','## 产物与后续','','- protocol.json：评分前冻结的配置、数据与代码哈希。','- rules_v1/：固定规则配置、204预测、50错例、指标与混淆矩阵。','- tfidf_lr/：选中model.joblib、601/204预测、49开发错例、特征系数与品牌指标。','- trials/lr_01..lr_12/：全部12模型、预测、成绩和耗时。','- search_scores.csv/search_results.json：完整搜索结果。','- two_methods_comparison.csv/paired_dev_predictions.csv：同204句指标及配对预测。','- verification.json/independent_verification.json、logs/、code/、requirements.lock.txt：验证、原始日志、源码和环境。','','使用.venv-tfidf/Scripts/python.exe -X utf8运行run_five_brand_baselines.py init、trial --count N、finalize；advance_five_brand_baselines.py捕获分段日志；verify_five_brand_baselines.py独立验收。本次run完成后入口拒绝覆盖，新增实验须另建版本。','','当前只完成五品牌规则和TF-IDF，两种方法比较；旧四品牌BERT .807018及LLM .588235不能填进新204对照表。下一步BERT从固定通用预训练源全新训练，dev204选轮次，后续本地LLM同204句预测；不使用旧任务模型或独立测试调参。报告未来的四方法均为五品牌开发成绩，最终250仍需独立盲标/仲裁和方案冻结后统一评测。D展示页面及旧四品牌分数保持不变。']
    out.write_text('\n'.join(lines)+'\n',encoding='utf-8');print(out.relative_to(ROOT))

if __name__=='__main__':main()
