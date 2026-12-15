"""Freeze five-brand v2 data; retain conservative corpus groups and sealed test isolation."""
import argparse
import collections
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from prepare_annotation import ROOT,SOURCE_FIELDS,LABEL_FIELDS,Groups,normalize,sentence_spans,read_csv,write_csv,sha
from collect_annotations import validate
from integrate_experiment_data import near_pairs,allocate_groups,counts


def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def cross_overlap(a,b,key):return sorted({r[key] for r in a if r.get(key)} & {r[key] for r in b if r.get(key)})


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",default="modules/needs/experiments/runs/20261212_five_brand_data_v2");a=ap.parse_args()
    out=(ROOT/a.out).resolve()
    assert out.is_relative_to(ROOT)
    if out.exists():raise FileExistsError("Never overwrite frozen versions")
    old=ROOT/"modules/needs/experiments/runs/20261211_v1"
    returned=ROOT/"annotation/review/霸王茶姬501句_20261212_直接修订回收_v2"
    source_old=old/"data/all365_with_provenance.csv"
    source_new=returned/"all501_revised_with_provenance.csv"
    source_master=ROOT/"annotation/needs_bawang_sentence_review_20261212_v1/management/candidate_master.csv"
    reservations=ROOT/"annotation/needs_experiment_20261209/management/group_reservations.csv"
    protected=json.loads((ROOT/"annotation/review/霸王茶姬501句_20261212_首次回收/protected_artifacts_sha256.json").read_text(encoding="utf-8"))
    for rel,digest in protected.items():assert sha(ROOT/rel)==digest,rel
    # Read declared train/dev annotations and group-only reservation metadata, no test targets.
    oldrows=read_csv(source_old);newrows=read_csv(source_new)
    assert len(oldrows)==365 and len(newrows)==501
    validate(newrows,{r["sentence_id"]:r for r in read_csv(source_master)})
    reserved={r["group_id"] for r in read_csv(reservations) if r["reservation"]=="blind_test"}
    out.mkdir(parents=True)
    for name in ["data","audit","provenance","code"]:(out/name).mkdir()
    protocol={"frozen_at_before_split":datetime.now().isoformat(),"seed":20261212,"dev_fraction_target":0.25,"allocation":"original allocate_groups deterministic size-first brand/label balance, no model predictions or score search","group_policy":"retain every original conservative corpus group; additionally union same doc/note and normalized exact/char-trigram Jaccard>=.8 targets; no corpus bridge removed","max_group_policy":"keep entire giant group intact, do not optimize grouping by model scores","exclusions":"uncertain; explicit existing long-fragment exclusion; reserved test group; duplicate conflicting binary labels; duplicate copies keep first","old_dev_policy":"not anchored: new development split, prior exposure recorded, not independent test","sealed_test_targets_opened":False,"model_training_or_prediction":False,"input_hashes":{str(p.relative_to(ROOT)):sha(p) for p in [source_old,source_new,source_master,reservations]},"source_limitations":"single-human AI-assisted development labels; Bawang source brand is not per-sentence target brand; no independent double annotation","bridge_audit_boundary":"Only exposed legacy700 canonical texts may be inspected; full corpus graph cannot be reconstructed from this subset. Existing giant group retained."}
    dump(out/"protocol.json",protocol)
    rows=[]
    for source,rs in [("four_brand365",oldrows),("bawang501_revision",newrows)]:
        for r in rs:
            history=dict(r)
            item={k:r.get(k,"") for k in SOURCE_FIELDS+LABEL_FIELDS}
            item.update(source_dataset=source,source_file=str((source_old if source=="four_brand365" else source_new).relative_to(ROOT)),source_sha256=sha(source_old if source=="four_brand365" else source_new),source_record_json=json.dumps(history,ensure_ascii=False,sort_keys=True),previous_split=r.get("split",r.get("current_group_split_relation","")),previous_exclusion_reason=r.get("exclusion_reason",""),experiment_group_id="",split="",exclusion_reason="",label_provenance="single-human submitted/reviewed labels; AI-assisted provenance preserved in source_record_json and original archives")
            rows.append(item)
    assert len({r['sentence_id'] for r in rows})==866
    g=Groups();edges=[];same_doc={};same_note={}
    for r in rows:
        g.find(r['group_id'])
        for kind,key,index in [("same_document",r['doc_id'],same_doc),("same_thread",r['note_id'],same_note)]:
            if not key:continue
            if key in index:
                previous=index[key]
                if previous['group_id']!=r['group_id']:
                    edges.append({'left_id':previous['sentence_id'],'right_id':r['sentence_id'],'kind':kind,'similarity':1})
                    g.union(previous['group_id'],r['group_id'])
            else:index[key]=r
    pairs=near_pairs(rows);conflicts=set();duplicates=[]
    for i,j,kind,score in pairs:
        x,y=rows[i],rows[j];g.union(x['group_id'],y['group_id'])
        conflict=x['has_need_gold'] in {'0','1'} and y['has_need_gold'] in {'0','1'} and x['has_need_gold']!=y['has_need_gold']
        if conflict:conflicts.update([x['sentence_id'],y['sentence_id']])
        duplicates.append({'left_id':x['sentence_id'],'right_id':y['sentence_id'],'kind':kind,'similarity':score,'binary_label_conflict':conflict})
    used_text={}
    for r in rows:
        r['experiment_group_id']=g.find(r['group_id']);reasons=[]
        if r['has_need_gold']=='uncertain':reasons.append('uncertain_not_binary_gold')
        if r['source_dataset']=='bawang501_revision' and r['previous_exclusion_reason']=='requires_resegmentation_and_human_review':reasons.append('requires_resegmentation_and_human_review')
        if r['group_id'] in reserved:reasons.append('reserved_test_group')
        if r['sentence_id'] in conflicts:reasons.append('duplicate_binary_label_conflict')
        t=normalize(r['sentence_text'])
        if not reasons:
            if t in used_text:reasons.append('normalized_exact_duplicate_keep_first')
            else:used_text[t]=r['sentence_id']
        r['exclusion_reason']='|'.join(reasons)
        if reasons:r['split']='excluded'
    usable=[r for r in rows if not r['exclusion_reason']]
    assert len(usable)==805,"Unexpected admission count requires review before split"
    allocate_groups(usable,seed=protocol['seed'],dev_fraction=protocol['dev_fraction_target'])
    train=[r for r in usable if r['split']=='train'];dev=[r for r in usable if r['split']=='dev'];excluded=[r for r in rows if r['split']=='excluded']
    overlaps={key:cross_overlap(train,dev,key) for key in ['sentence_id','doc_id','note_id','group_id','experiment_group_id']}
    overlaps['normalized_target_text']=sorted({normalize(r['sentence_text']) for r in train}&{normalize(r['sentence_text']) for r in dev})
    assert all(not value for value in overlaps.values())
    assert not reserved & {r['group_id'] for r in usable}
    for i,j,_,_ in pairs:
        x,y=rows[i],rows[j]
        if x['split']!='excluded' and y['split']!='excluded':assert x['split']==y['split']
    for brand in {r['brand_primary'] for r in usable}:
        for split in [train,dev]:assert {r['has_need_gold'] for r in split if r['brand_primary']==brand}=={'0','1'}
    fields=list(rows[0])
    for name,rs in [('all866_with_provenance',rows),('train',train),('dev',dev),('excluded',excluded)]:write_csv(out/'data'/f'{name}.csv',fields,rs)
    write_csv(out/'data/counts_by_brand_split.csv',list(counts(rows)[0]),counts(rows))
    write_csv(out/'audit/duplicate_pairs.csv',['left_id','right_id','kind','similarity','binary_label_conflict'],duplicates)
    write_csv(out/'audit/additional_group_edges.csv',['left_id','right_id','kind','similarity'],edges)
    group_rows=[]
    for gid in sorted({r['experiment_group_id'] for r in rows}):
        sub=[r for r in rows if r['experiment_group_id']==gid];inc=[r for r in sub if r['split']!='excluded']
        group_rows.append({'group_id':gid,'included':len(inc),'excluded':len(sub)-len(inc),'split':inc[0]['split'] if inc else 'excluded','positive':sum(r['has_need_gold']=='1' for r in inc),'negative':sum(r['has_need_gold']=='0' for r in inc),'note_count':len({r['note_id'] for r in inc}),'doc_count':len({r['doc_id'] for r in inc})})
    write_csv(out/'audit/group_assignments.csv',list(group_rows[0]),group_rows)
    transitions=collections.Counter((r['source_dataset'],r['previous_split'],r['split']) for r in rows)
    write_csv(out/'audit/old_to_new_split.csv',['source','previous_split','new_split','n'],[dict(source=a,previous_split=b,new_split=c,n=n) for (a,b,c),n in sorted(transitions.items())])
    # Inspect only previously exposed audit documents, without sealed test targets.
    queue=read_csv(old/'review/legacy700_review_queue.csv');docs={r['doc_id']:r for r in queue};text_threads=collections.defaultdict(set)
    for d in docs.values():
        for _,_,text in sentence_spans(d['canonical_text']):
            t=normalize(text)
            if len(t)>=12:text_threads[t].add(d['note_id'] or d['doc_id'])
    bridge_evidence=[{'normalized_text':t,'distinct_threads':len(keys)} for t,keys in text_threads.items() if len(keys)>1]
    dump(out/'audit/bridge_subset_audit.json',{'subset_unique_exposed_docs':len(docs),'multi_thread_shared_eligible_sentences':len(bridge_evidence),'evidence':bridge_evidence,'full_corpus_reconstructed':False,'removed_group_edges':0,'conclusion':'No full bridge chain is available from exposed subset; preserve all original components. No claim that the giant group was safely dismantled.'})
    shutil.copy2(old/'review/grouping_diagnostics.json',out/'audit/original_corpus_grouping_diagnostics.json')
    summary={'data_version':'five_brand_v2','data_audit_passed_for_current_scope':True,'scope':'five-source-brand development data only; not independent test','input_rows':866,'usable_rows':len(usable),'train_rows':len(train),'dev_rows':len(dev),'excluded_rows':len(excluded),'labels_usable':dict(collections.Counter(r['has_need_gold'] for r in usable)),'exclusion_reason_counts':dict(collections.Counter(r['exclusion_reason'] for r in excluded)),'duplicate_pairs':len(duplicates),'binary_conflict_pairs':sum(r['binary_label_conflict'] for r in duplicates),'largest_groups':sorted(group_rows,key=lambda r:-r['included'])[:10],'cross_split_overlap_counts':{k:len(v) for k,v in overlaps.items()},'reserved_test_group_overlap':0,'independent_test_content_opened':False,'conservative_groups_split':0,'previous_dev_rows_moved_to_train':sum(r['source_dataset']=='four_brand365' and r['previous_split']=='dev' and r['split']=='train' for r in rows),'no_model_results_used_for_split':True,'models_trained':False,'UI_modified':False,'historical_experiment_files_verified':len(protected)}
    dump(out/'data_summary.json',summary);dump(out/'audit/leakage_checks.json',overlaps)
    # Re-read every source and label field, reconstruct allocation, and verify old artifacts.
    saved=read_csv(out/'data/all866_with_provenance.csv')
    for before,after in zip(rows,saved):assert before==after
    replay=[dict(r) for r in saved if r['split']!='excluded'];allocate_groups(replay,seed=protocol['seed'],dev_fraction=.25)
    assert [(r['sentence_id'],r['split']) for r in replay]==[(r['sentence_id'],r['split']) for r in usable]
    for rel,digest in protected.items():assert sha(ROOT/rel)==digest,rel
    for rel,digest in protocol['input_hashes'].items():assert sha(ROOT/rel)==digest,rel
    dump(out/'verification.json',{'passed':True,'all866_rows_roundtrip_equal':True,'allocation_replay_identical':True,'all_five_brands_both_classes_in_train_dev':True,'cross_split_leakage_checks_zero':True,'old_artifacts_unchanged':len(protected),'sealed_test_inputs_or_gold_read':False})
    for p in [Path(__file__),Path(__file__).with_name('prepare_annotation.py'),Path(__file__).with_name('integrate_experiment_data.py'),Path(__file__).with_name('collect_annotations.py')]:shutil.copy2(p,out/'code'/p.name)
    dump(out/'provenance/execution.json',{'argv':sys.argv,'python':sys.version,'completed':True,'timestamp':datetime.now().isoformat()})
    dump(out/'provenance/artifacts_sha256.json',{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()})
    print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
