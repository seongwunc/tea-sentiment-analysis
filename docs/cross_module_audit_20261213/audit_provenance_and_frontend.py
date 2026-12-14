from pathlib import Path
exec((Path(__file__).parent/'audit_shared_data.py').read_text(encoding='utf-8-sig').split("for k in ['documents_comparison'")[0])
# Additional provenance and consistency checks, no training and no model execution.
import statistics
labels=cache['modules/voice/experiment/labels_v2.csv']
oldlabels=read(MAIN/'modules/voice/experiment/labels_v2.csv')
result['label_provenance']={'new_rows':len(labels),'old_rows':len(oldlabels),'new_fields':list(labels[0]),'old_label_source':dict(Counter(r.get('label_source','') for r in oldlabels)),'new_missing_source_ids':sum(r['doc_id'] not in dm for r in labels),'new_text_source_mismatch':sum(r.get('text')!=dm[r['doc_id']].get('text_clean') for r in labels if r['doc_id'] in dm),'annotation_claim':'human_annotated_v1 is file-declared; no independent human signoff audit performed'}
result['v3_sentiment_version_delta']={'changed_excerpts':sum(sm[r['doc_id']]['sentiment']!=jm[r['doc_id']]['sentiment'] for r in corpus),'changed_unique_docs':sum(sm[id]['sentiment']!=jm[id]['sentiment'] for id in corpus_ids),'new_joined_distribution_excerpts':dict(Counter(jm[r['doc_id']]['sentiment'] for r in corpus))}
folds=read(OTHER/'modules/voice/experiment/cv_folds.csv')
result['cv_fold_recomputed_means']={method:{'folds':len([r for r in folds if r['方法']==method]),'macro_f1_mean':statistics.mean(float(r['情感macroF1']) for r in folds if r['方法']==method),'accuracy_mean':statistics.mean(float(r['情感准确率']) for r in folds if r['方法']==method)} for method in sorted({r['方法'] for r in folds})}
# Track C evidence alignment with original source. Repeated doc_id is expected: aspect-level rows.
ops=cache['modules/competitor/output/brand_opinions.csv']
result['competitor_evidence']={'nonempty_evidence_rows':sum(bool(r.get('evidence')) for r in ops),'literal_substring_matches_text_clean':sum(bool(r.get('evidence')) and r['evidence'] in dm[r['doc_id']]['text_clean'] for r in ops),'fields':list(ops[0]),'pair_fields':list(cache['modules/competitor/output/comparison_pairs.csv'][0])}
# DataStore metadata reconstruction on real inputs, not a full web-server runtime test.
BRANDS=['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']
def pick(s,text=''):
    parts=[p.strip() for p in s.split('|') if p.strip()]
    return next((p for p in parts if p in BRANDS),None) or next((b for b in BRANDS if b in text),None) or (parts[0] if parts else '')
def clean(s):
    s=s.replace('\u200b','').replace('\xa0',' ')
    for pat in [r'https?://\S+|www\.\S+',r'#[^#\n]{1,40}#',r'#[^\s#]{1,40}']:s=re.sub(pat,' ',s)
    return re.sub(r'\s+',' ',s).strip()
fd={}
for r in cache['notes.csv']:
    text=clean(' '.join(x for x in [r.get('title',''),r.get('desc') or r.get('text','')] if x)); date=r.get('publish_time','')[:10]
    fd['n_'+r['note_id']]={'brand_primary':pick(r.get('brands',''),text),'date':date if re.fullmatch(r'\d{4}-\d{2}-\d{2}',date) else '','categories':r.get('categories') or '', 'products':r.get('products') or '', 'text_clean':text,'stage':'raw_note'}
entries={}
for r in ops:
    id=r['doc_id']
    if id in fd:continue
    if id not in entries:entries[id]={'brand':r['brand'],'date':r['date'],'texts':[]}
    if r.get('evidence') and r['evidence'] not in entries[id]['texts']:entries[id]['texts'].append(r['evidence'])
for id,e in entries.items():
    text='；'.join(e['texts']);date=e['date']
    fd[id]={'brand_primary':pick(e['brand'],text),'date':date if re.fullmatch(r'\d{4}-\d{2}-\d{2}',date) else '2026-10-15','categories':'','products':'','text_clean':text,'stage':'opinion_evidence'}
for r in cache['modules/needs/output/doc_needs.csv']:
    if r['doc_id'] not in fd:fd[r['doc_id']]={'brand_primary':pick('',r['sentence']) or '喜茶','date':'2026-11-01','categories':'','products':'','text_clean':r['sentence'],'stage':'need_fallback'}
field_differences=[]
for id in sorted(corpus_ids):
    for field in ['brand_primary','date','categories','products','text_clean']:
        if fd[id][field]!=dm[id].get(field,''):
            field_differences.append({'doc_id':id,'frontend_source':fd[id]['stage'],'field':field,'canonical_value':dm[id].get(field,'') if field!='text_clean' else '[full text omitted]','frontend_value':fd[id][field] if field!='text_clean' else '[reconstructed text differs]'})
result['v3_frontend_metadata_differences']={'source_docs':len(corpus_ids),'field_counts':dict(Counter(r['field'] for r in field_differences)),'fallback_docs':sum(fd[id]['stage']=='need_fallback' for id in corpus_ids),'empty_category_docs':sum(not fd[id]['categories'] for id in corpus_ids),'canonical_empty_category_docs':sum(not dm[id].get('categories') for id in corpus_ids),'fallback_default_heytea_docs':sum(fd[id]['stage']=='need_fallback' and fd[id]['brand_primary']=='喜茶' for id in corpus_ids)}
with (OUT/'v3_frontend_metadata_differences.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['doc_id','frontend_source','field','canonical_value','frontend_value']);w.writeheader();w.writerows(field_differences)
(OUT/'data_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
for k in ['label_provenance','v3_sentiment_version_delta','cv_fold_recomputed_means','competitor_evidence','v3_frontend_metadata_differences']:print(k,json.dumps(result[k],ensure_ascii=False))
