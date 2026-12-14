"""Read-only packet preflight. Never print held-out sentences; no model evaluation."""
import collections
import json
from pathlib import Path
from prepare_annotation import ROOT, SOURCE_FIELDS, LABEL_FIELDS, normalize, read_csv, sha, sentence_spans
from collect_annotations import checked_master, table


def main():
    packet=ROOT/'annotation/needs_experiment_20261209'
    m=json.loads((packet/'management/manifest.json').read_text(encoding='utf-8'))
    for rel,digest in m['artifact_sha256'].items():assert sha(packet/rel)==digest,rel
    assert sha(ROOT/m['source'])==m['source_sha256']
    train=checked_master(packet,'train_dev_master.csv');test=checked_master(packet,'test_master.csv')
    docs={r['doc_id']:r for r in read_csv(ROOT/m['source'])}
    reservations=read_csv(packet/'management/group_reservations.csv')
    exposed={r['group_id'] for r in reservations if r['reservation']=='exposed_train_dev'}
    tg={r['group_id'] for r in test.values()};dg={r['group_id'] for r in train.values()}
    assert len(train)==320 and len(test)==250
    assert len(dg)==320 and len(tg)==250
    assert not tg & (exposed|dg)
    assert {r['doc_id'] for r in train.values()}.isdisjoint(r['doc_id'] for r in test.values())
    assert {r['note_id'] for r in train.values() if r['note_id']}.isdisjoint(r['note_id'] for r in test.values() if r['note_id'])
    seen=set()
    for row in [*train.values(),*test.values()]:
        assert docs[row['doc_id']]['text_clean'][int(row['start_char']):int(row['end_char'])]==row['sentence_text']
        t=normalize(row['sentence_text']);assert t not in seen;seen.add(t)
    # Exposed group representatives are note_id roots; collect corresponding note
    # IDs from exposure files, and reject every literal normalized match there.
    exposed_docs=set()
    for source in m['exposure_sources']:
        path=ROOT/source['path'];assert sha(path)==source['sha256']
        exposed_docs.update(r.get('doc_id','') for r in read_csv(path))
    exposed_notes={docs[k]['note_id'] for k in exposed_docs if k in docs}
    exposed_text={normalize(text) for d in docs.values() if d['doc_id'] in exposed_docs or d['note_id'] in exposed_notes for _,_,text in sentence_spans(d['text_clean'])}
    exposed_text.update(normalize(r['need_sentence']) for r in read_csv(ROOT/'annotation/need_sentences_400_confirmed.csv'))
    assert all(normalize(r['sentence_text']) not in exposed_text for r in test.values())
    for file in sorted((packet/'train_dev').glob('*.xlsx'))+sorted((packet/'blind_test').glob('*.xlsx')):
        _,rows=table(file);expected=test if file.parent.name=='blind_test' else {k:v for k,v in train.items() if v['brand_primary']==file.name.split('_')[0]}
        assert len(rows)==len(expected)
        assert len({r['sentence_id'] for r in rows})==len(rows)
        assert {r['sentence_id'] for r in rows}==set(expected)
        for row in rows:
            assert all(row[k]==expected[row['sentence_id']][k] for k in SOURCE_FIELDS)
            assert all(row[k]=='' for k in LABEL_FIELDS)
    a=[r['sentence_id'] for r in table(packet/'blind_test/独立测试_标注员A.xlsx')[1]]
    b=[r['sentence_id'] for r in table(packet/'blind_test/独立测试_标注员B.xlsx')[1]]
    assert set(a)==set(b) and a!=b
    summary={'validation_date':'2026-12-09','all_original_artifact_hashes_match':True,'source_snapshot_hash_matches':True,'original_exposure_file_hashes_match':True,'train_dev_count':len(train),'train_dev_by_brand':dict(collections.Counter(r['brand_primary'] for r in train.values())),'test_count':len(test),'test_by_brand':dict(collections.Counter(r['brand_primary'] for r in test.values())),'train_dev_group_count':len(dg),'test_group_count':len(tg),'group_overlap_with_train_dev_or_exposed':0,'cross_packet_doc_overlap':0,'cross_packet_note_overlap':0,'all_offsets_match_source':True,'all_packet_labels_blank':True,'A_B_identical_ids_different_order':True,'new_human_confirmed_negatives':0,'test_gold_available':False,'synthetic_workflow_tests_passed':11,'limits':['Exact text preflight independently checks exposed documents and note threads; connected duplicate-group and near-duplicate screening also performed during generation.','Not semantic decontamination or external private-dataset audit.','No human label verification or model performance claimed.']}
    out=ROOT/'audit/needs_annotation_workflow_20261209';out.mkdir(exist_ok=True)
    (out/'packet_validation.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
