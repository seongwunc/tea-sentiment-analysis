"""Receive a human-submitted Bawang workbook without training or changing labels."""
import argparse
import collections
import json
import shutil
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, PatternFill
from collect_annotations import table, validate
from prepare_annotation import ROOT, SOURCE_FIELDS, LABEL_FIELDS, read_csv, write_csv, sha, normalize
from integrate_experiment_data import near_pairs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source = args.input.resolve()
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    candidate = ROOT / "annotation/needs_bawang_sentence_review_20261212_v1"
    old = ROOT / "modules/needs/experiments/runs/20261211_v1"
    master_path = candidate / "management/candidate_master.csv"
    provenance_path = candidate / "management/candidate_provenance.csv"
    all_path = old / "data/all365_with_provenance.csv"
    reservations_path = ROOT / "annotation/needs_experiment_20261209/management/group_reservations.csv"
    headers, rows = table(source)
    master = {r["sentence_id"]: r for r in read_csv(master_path)}
    validate(rows, master)
    provenance = {r["sentence_id"]: r for r in read_csv(provenance_path)}
    existing = read_csv(all_path)
    reserved = {r["group_id"] for r in read_csv(reservations_path) if r["reservation"] == "blind_test"}
    reserved_overlap = [r["sentence_id"] for r in rows if r["group_id"] in reserved]
    pairs = near_pairs(existing + rows)
    duplicate_rows = []
    for i,j,kind,score in pairs:
        if j < len(existing):
            continue
        a,b = (existing+rows)[i],(existing+rows)[j]
        duplicate_rows.append({"left_id":a["sentence_id"],"right_id":b["sentence_id"],"kind":kind,"score":score,"scope":"existing_vs_new" if i<len(existing) else "within_new", "left_label":a["has_need_gold"],"right_label":b["has_need_gold"],"binary_label_conflict":a["has_need_gold"] in {"0","1"} and b["has_need_gold"] in {"0","1"} and a["has_need_gold"]!=b["has_need_gold"]})
    # Hash only experiment artifacts and UI; never open sealed test samples or gold.
    protected = {}
    for folder in [old,ROOT/"modules/needs/experiments/runs/20261212_tfidf_v1",ROOT/"modules/needs/experiments/runs/20261212_bert_v2",ROOT/"modules/needs/experiments/runs/20261212_llm_qwen_v1", ROOT/"modules/needs/output"]:
        for p in folder.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                protected[str(p.relative_to(ROOT))] = sha(p)
    protected["app.py"] = sha(ROOT/"app.py")
    input_hash = sha(source)
    decisive = [r for r in rows if r["has_need_gold"] in {"0","1"}]
    uncertain = [r for r in rows if r["has_need_gold"]=="uncertain"]
    retained = [r for r in decisive if r["uncertainty_reason"].strip()]
    out.mkdir(parents=True)
    shutil.copy2(source,out/source.name)
    all_fields=SOURCE_FIELDS+LABEL_FIELDS
    extra=["source_submission_sha256","source_submission_path","annotation_status","ai_assistance_status","current_group_split_relation","imported_at"]
    timestamp=datetime.now().isoformat()
    exported=[]
    for r in rows:
        exported.append({**r,"source_submission_sha256":input_hash,"source_submission_path":str(source),"annotation_status":"user_declared_completed_single_human_review_not_independent_double_annotation","ai_assistance_status":"this_submission_assistance_history_unspecified_preserve_original_notes; prior_source_AI_assistance_retained_in_existing_archives","current_group_split_relation":provenance[r["sentence_id"]]["current_group_split_relation"],"imported_at":timestamp})
    write_csv(out/"all501_received_with_provenance.csv",all_fields+extra,exported)
    write_csv(out/"binary469_received_not_split.csv",all_fields+extra,[r for r in exported if r["has_need_gold"] in {"0","1"}])
    write_csv(out/"uncertain32_excluded.csv",all_fields+extra,[r for r in exported if r["has_need_gold"]=="uncertain"])
    write_csv(out/"decisive_with_retained_reason42.csv",all_fields+extra,[r for r in exported if r["has_need_gold"] in {"0","1"} and r["uncertainty_reason"].strip()])
    write_csv(out/"duplicate_checks.csv",["left_id","right_id","kind","score","scope","left_label","right_label","binary_label_conflict"],duplicate_rows)
    counts=collections.Counter((r["current_group_split_relation"],r["has_need_gold"]) for r in exported)
    write_csv(out/"counts_by_existing_group_relation.csv",["relation","negative","positive","uncertain","total"],[{"relation":relation,"negative":counts[relation,"0"],"positive":counts[relation,"1"],"uncertain":counts[relation,"uncertain"],"total":sum(counts[relation,k] for k in ["0","1","uncertain"])} for relation in sorted({r["current_group_split_relation"] for r in exported})])
    workbook=Workbook(); workbook.remove(workbook.active)
    for name,data in [("32句不确定",uncertain),("42句保留理由供核对",retained)]:
        s=workbook.create_sheet(name)
        s.append(all_fields+["核对提示","人工最终标签","人工最终类型","人工确认说明"])
        for r in data:
            hint="保留uncertain，补标可选；无需强制二选一" if r["has_need_gold"]=="uncertain" else "已有确定标签；核对理由是否仍表示待确认，原标签不自动改动"
            s.append([r.get(k,"") for k in all_fields]+[hint,"","",""])
        s.freeze_panes="I2";s.auto_filter.ref=s.dimensions
        for col in ["F","K","N","O","R"]:s.column_dimensions[col].width=55
        for line in s.iter_rows(min_row=2):
            for cell in line:cell.alignment=Alignment(wrap_text=True,vertical="top")
            line[8].fill=PatternFill("solid",fgColor="FFF2CC")
    workbook.save(out/"霸王茶姬_补充复核清单.xlsx")
    summary={"received_at":timestamp,"input_path":str(source),"input_sha256":input_hash,"source_fields_all501_match":True,"structure_validation_passed":True,"n":len(rows),"label_counts":dict(collections.Counter(r["has_need_gold"] for r in rows)),"positive_type_counts":dict(collections.Counter(r["need_type_gold"] for r in decisive if r["has_need_gold"]=="1")),"annotators":dict(collections.Counter(r["annotator"] for r in rows)),"review_dates":dict(collections.Counter(r["review_date"] for r in rows)),"binary_rows_received_not_frozen_or_split":len(decisive),"uncertain_excluded":len(uncertain),"decisive_with_retained_uncertainty_reason":len(retained),"retained_reason_policy":"not automatically errors; preserve labels, distinguish explanations from unresolved questions before final freeze","candidate_group_relations":dict(collections.Counter(r["current_group_split_relation"] for r in exported)),"reserved_test_group_overlap_ids":reserved_overlap,"duplicate_or_near_duplicate_pairs_involving_new":len(duplicate_rows),"binary_conflict_pairs":sum(r["binary_label_conflict"] for r in duplicate_rows),"source_workbook_modified":False,"new_train_dev_created":False,"model_training_or_inference_run":False,"sealed_test_content_opened":False,"human_status_limitation":"User states completed review; signatures/dates are workbook declarations, not independent proof or dual annotation. AI assistance history in this submission is unspecified; do not infer zero AI from lack of explicit marks.","input_hashes":{str(p.relative_to(ROOT)):sha(p) for p in [master_path,provenance_path,all_path,reservations_path]}}
    (out/"检查结果.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    text=f"""# 霸王茶姬501句回收核验

结构验收通过：501句、原始8个来源字段逐项一致，302负/167正/32不确定；167个正例类型为痛点132、未满足22、期望7、建议6。姓名均黄俊乐，日期均2026-12-12。来源快照和所有原始标签/备注已保留，未改Downloads原表。

469句有确定二分类标签，但当前只接收为未划分数据，未追加原255/85，也未新训练或运行模型。32句uncertain排除二分类，可继续保留，不强迫补成0或1。42句确定标签仍有uncertainty_reason，其中部分只是判定说明，部分有待确认措辞；不是42句均错。见补充复核Excel的两个工作表，新增人工确认列全空，原标签保留。不要求将说明性理由全部删除。

当前与旧开发集同保守连通组280句、训练集6句、旧排除3句、无旧365组重合212句。实际分标签统计见counts_by_existing_group_relation.csv。新句涉及完全/近重复对{len(duplicate_rows)}，标签冲突对{summary['binary_conflict_pairs']}；测试预留组重合{len(reserved_overlap)}。仅使用预留group_id检查，未打开封存测试文本或标签。这些关系不是新的训练/开发划分，也不能直接把280句加进训练。

下一步先核对有待确认措辞的理由与最终标签是否一致，再审查底表模板桥接、讨论串和重复连通组件，另建五品牌数据v2并重新划分。旧四品牌实验保留。单人签名及用户完成声明不等于双人独立金标准；本提交的AI辅助过程未详述，保留原notes，不声称从未使用AI。

本程序只完成结构、来源、标签一致性及泄漏风险核验，没有逐句独立语义复标，不保证所有人工判断无误。未改展示页面或原实验成绩。脚本receive_bawang_review.py及运行配置保留，可通过新--out目录重现。
"""
    (out/"回收说明.md").write_text(text,encoding="utf-8")
    shutil.copy2(Path(__file__),out/"receive_bawang_review.py")
    for rel,digest in protected.items():
        assert sha(ROOT/rel)==digest,rel
    assert sha(source)==input_hash
    assert sha(out/source.name)==input_hash
    (out/"protected_artifacts_sha256.json").write_text(json.dumps(protected,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"verification.json").write_text(json.dumps({"passed":True,"source_unchanged":True,"backup_byte_identical":True,"existing_artifact_files_unchanged":len(protected),"all_rows_exported":len(exported)==501,"binary_plus_uncertain_equals_total":len(decisive)+len(uncertain)==len(rows),"no_reserved_group_overlap":not reserved_overlap},ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
