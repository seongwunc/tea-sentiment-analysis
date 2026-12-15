"""Merge a submitted direct-edit review checklist into a new 501-row version."""
import argparse
import collections
import json
import shutil
from pathlib import Path
from openpyxl import load_workbook
from collect_annotations import table, validate
from prepare_annotation import ROOT, SOURCE_FIELDS, LABEL_FIELDS, read_csv, write_csv, sha


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args()
    out=a.out.resolve()
    if out.exists():raise FileExistsError(out)
    previous=ROOT/"annotation/review/霸王茶姬501句_20261212_首次回收"
    masterpath=ROOT/"annotation/needs_bawang_sentence_review_20261212_v1/management/candidate_master.csv"
    fullpath=previous/"霸王茶姬_501句.xlsx"
    checklist=previous/"霸王茶姬_补充复核清单.xlsx"
    source=a.input.resolve()
    hashes={str(p):sha(p) for p in [source,fullpath,checklist,masterpath]}
    master={r["sentence_id"]:r for r in read_csv(masterpath)}
    _,base=table(fullpath)
    original={r["sentence_id"]:dict(r) for r in base}
    updated={r["sentence_id"]:dict(r) for r in base}
    seen=set();changes=[];sheetcounts={}
    for sheet in ["32句不确定","42句保留理由供核对"]:
        _,before=table(checklist,sheet)
        _,after=table(source,sheet)
        expected={r["sentence_id"]:r for r in before}
        validated=validate(after,{sid:master[sid] for sid in expected})
        assert set(validated)==set(expected)
        sheetcounts[sheet]=len(after)
        for r in after:
            sid=r["sentence_id"]
            assert sid not in seen
            seen.add(sid)
            # Direct-edit submission: original label columns authoritative.
            assert all(not r.get(k,"") for k in ["人工最终标签","人工最终类型","人工确认说明"]),"Nonempty override columns require explicit conflict handling"
            edits={k:{"before":original[sid][k],"after":r[k]} for k in LABEL_FIELDS if original[sid][k]!=r[k]}
            if edits:changes.append({"sentence_id":sid,"sheet":sheet,"sentence_text":r["sentence_text"],"field_changes":edits})
            for k in LABEL_FIELDS:updated[sid][k]=r[k]
    merged=[updated[r["sentence_id"]] for r in base]
    validate(merged,master)
    # Respect the submitted explicit instruction for the multi-event target.
    long_id="BW_SENT_V1_0442"
    assert "重新" in updated[long_id]["notes"] and "不应直接" in updated[long_id]["notes"]
    metadata=[]
    oldmeta={r["sentence_id"]:r for r in read_csv(previous/"all501_received_with_provenance.csv")}
    for r in merged:
        reason="uncertain_excluded" if r["has_need_gold"]=="uncertain" else "requires_resegmentation_and_human_review" if r["sentence_id"]==long_id else ""
        metadata.append({**r,"submission_original_sha256":sha(fullpath),"revision_submission_sha256":sha(source),"revision_sheet_present":str(r["sentence_id"] in seen),"label_fields_changed_in_revision":str(r["sentence_id"] in {c["sentence_id"] for c in changes}),"current_group_split_relation":oldmeta[r["sentence_id"]]["current_group_split_relation"],"exclusion_reason":reason,"annotation_provenance":"user_submitted_single_human_revision; original notes and source archives retained; not independent double gold"})
    out.mkdir(parents=True)
    shutil.copy2(source,out/source.name)
    fields=list(metadata[0])
    write_csv(out/"all501_revised_with_provenance.csv",fields,metadata)
    write_csv(out/"binary466_before_granularity_exclusion.csv",fields,[r for r in metadata if r["has_need_gold"] in {"0","1"}])
    eligible=[r for r in metadata if not r["exclusion_reason"]]
    write_csv(out/"eligible465_pending_group_audit.csv",fields,eligible)
    excluded=[r for r in metadata if r["exclusion_reason"]]
    write_csv(out/"excluded36.csv",fields,excluded)
    retained=[r for r in metadata if not r["exclusion_reason"] and r["uncertainty_reason"].strip()]
    write_csv(out/"remaining_reason_annotations.csv",fields,retained)
    w=load_workbook(fullpath);s=w["标注"]
    headers=[c.value for c in s[1]]
    for row in s.iter_rows(min_row=2):
        sid=row[headers.index("sentence_id")].value
        for k in LABEL_FIELDS:row[headers.index(k)].value=updated[sid][k] or None
    w.save(out/"霸王茶姬_501句_合并修订版.xlsx");w.close()
    _,readback=table(out/"霸王茶姬_501句_合并修订版.xlsx")
    assert readback==merged
    changedids={c["sentence_id"] for c in changes}
    assert all(r==original[r["sentence_id"]] for r in merged if r["sentence_id"] not in changedids)
    summary={"structure_passed":True,"source_fields_501_unchanged":True,"submitted_checklist_rows":sheetcounts,"changed_records":len(changes),"label_counts":dict(collections.Counter(r["has_need_gold"] for r in merged)),"positive_type_counts":dict(collections.Counter(r["need_type_gold"] for r in merged if r["has_need_gold"]=="1")),"binary_before_granularity_exclusion":sum(r["has_need_gold"] in {"0","1"} for r in merged),"eligible_pending_group_audit":len(eligible),"eligible_label_counts":dict(collections.Counter(r["has_need_gold"] for r in eligible)),"uncertain_excluded":sum(r["has_need_gold"]=="uncertain" for r in merged),"extra_resegmentation_excluded_ids":[long_id],"remaining_eligible_rows_with_reason":len(retained),"reason_policy":"preserved, not automatically incorrect; no extra confirmation was fabricated for unchanged rows","new_split_created":False,"training_or_predictions_run":False,"test_content_opened":False,"input_hashes":hashes}
    (out/"修订差异.json").write_text(json.dumps(changes,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"检查结果.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"合并说明.md").write_text("""# 霸王茶姬补充复核直接修订版回收

按用户提交的直接修订表原has_need_gold/need_type_gold等列合并，不要求重复填写新增最终标签列。两表74个ID及来源字段完全一致，7条记录发生变化，其余494条保持原字段。

合并后303负/163正/35uncertain，确定标签466句。BW_SENT_V1_0442原标签1保留，但用户明确要求重新分句及逐句复核，额外排除建模。当前候选可用465句=303负162正；排除36句=35uncertain+1待分句。全部只是未划分的新版本标注，尚未追加原训练集。

变更：0172/0194/0364从1改uncertain；0367从1改0；0176类型期望改建议；0284类型未满足改痛点；0442补充粒度排除说明。正例类型：痛点132、未满足19、期望5、建议7（含待分句0442痛点）。原文件与原实验均不覆盖，旧标签见首次回收和差异JSON。

仍有35个候选保留理由文字，原样保存；它们不自动等于标错，也没有自动生成“已人工确认”签名。32条原uncertain保持，加3条新uncertain。没有逐句独立语义复标，不保证所有标签正确。

下一步审查280句旧dev保守连通组、模板桥接与讨论串/重复，另建五品牌数据v2。当前不训练、不改四方法成绩、不打开独立250、不改D展示。原来的测试预留组0重合检查继续适用，因为来源字段未变。
""",encoding="utf-8")
    # Verify archived experiment/UI hashes from the previous receipt.
    protected=json.loads((previous/"protected_artifacts_sha256.json").read_text(encoding="utf-8"))
    for rel,digest in protected.items():assert sha(ROOT/rel)==digest,rel
    for p,digest in hashes.items():assert sha(Path(p))==digest,p
    assert len(merged)==501 and len(eligible)+len(excluded)==501
    shutil.copy2(Path(__file__),out/Path(__file__).name)
    (out/"verification.json").write_text(json.dumps({"passed":True,"merged_workbook_full_readback_equal":True,"unchanged494_records_equal":True,"input_files_unchanged":True,"historical_artifacts_unchanged":len(protected),"candidate_source_fields_unchanged":True},ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
