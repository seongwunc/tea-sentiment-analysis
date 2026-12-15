import csv,gzip,json,hashlib,re,sys
from pathlib import Path
from collections import Counter
csv.field_size_limit(10_000_000)
MAIN=Path(r'C:\Users\wongc\Downloads\tea-sentiment-analysis-main')
OTHER=Path(r'C:\Users\wongc\Desktop\tea-sentiment-analysis-main2\tea-sentiment-analysis-main')
OUT=MAIN/'docs/cross_module_audit_20261213'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def read(p):
    op=gzip.open if p.suffix=='.gz' else open
    with op(p,'rt',encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def profile(p, rows):
    fields=list(rows[0]) if rows else []
    result={'rows':len(rows),'fields':fields,'sha256':sha(p)}
    if 'doc_id' in fields:
        ids=[r['doc_id'] for r in rows]; result.update(unique_doc_ids=len(set(ids)),empty_doc_ids=ids.count(''),duplicate_doc_rows=len(ids)-len(set(ids)))
    for field in ['sentiment','sentiment_gold','label_source','review_status','source','need_type','event_type','metric','dimension','winner','brand','brand_primary','doc_type']:
        if field in fields:result[field]=dict(Counter(r.get(field,'') for r in rows))
    return result
rels=['dataset/processed/documents.csv','notes.csv','comments.csv','annotation/need_sentences_400_confirmed.csv','modules/needs/output/doc_needs.csv','modules/needs/output/need_topics.csv','modules/needs/output/opportunity.csv','modules/voice/output/doc_sentiment.csv','modules/voice/experiment/labels_v2.csv','modules/voice/experiment/doc_sentiment_joined.csv.gz','modules/competitor/output/brand_opinions.csv','modules/competitor/output/comparison_pairs.csv','modules/competitor/output/substitution_edges.csv','modules/marketing/output/events.csv','modules/marketing/output/event_impact.csv','modules/marketing/output/event_cases.csv','modules/marketing/output/event_daily.csv']
result={'main':str(MAIN),'other':str(OTHER),'profiles':{},'same_as_main':{}}
cache={}
for rel in rels:
    p=OTHER/rel
    if not p.exists():result['profiles'][rel]={'missing':True};continue
    rows=read(p);cache[rel]=rows;result['profiles'][rel]=profile(p,rows)
    q=MAIN/rel
    result['same_as_main'][rel]={'main_exists':q.exists(),'identical_bytes':sha(q)==sha(p) if q.exists() else None}
shared=['dataset/processed/data_quality.json','dataset/MANIFEST.json','dataset/dictionary/brands.csv','dataset/dictionary/products.csv','dataset/dictionary/categories.csv','modules/voice/output/summary.json','modules/voice/output/benchmark.json','modules/marketing/output/summary.json','modules/marketing/output/benchmark.json','modules/needs/output/summary.json','modules/needs/output/benchmark.json']
for rel in shared:
    p,q=OTHER/rel,MAIN/rel
    result['same_as_main'][rel]={'other_exists':p.exists(),'main_exists':q.exists(),'identical_bytes':sha(p)==sha(q) if p.exists() and q.exists() else None}
docs=cache['dataset/processed/documents.csv']; dm={r['doc_id']:r for r in docs}
main_docs=read(MAIN/'dataset/processed/documents.csv'); mdm={r['doc_id']:r for r in main_docs}
result['documents_comparison']={'main_rows':len(main_docs),'other_rows':len(docs),'only_main_ids':len(set(mdm)-set(dm)),'only_other_ids':len(set(dm)-set(mdm)),'changed_fields':dict(Counter(k for id in set(dm)&set(mdm) for k in set(dm[id])|set(mdm[id]) if dm[id].get(k)!=mdm[id].get(k)))}
sent=cache['modules/voice/output/doc_sentiment.csv'];sm={r['doc_id']:r for r in sent}
valid={r['doc_id'] for r in docs if r.get('is_low_info')=='0' and r.get('is_dup_text')=='0'}
result['sentiment_coverage']={'valid_documents':len(valid),'prediction_ids_outside_documents':len(set(sm)-set(dm)),'valid_missing_prediction':len(valid-set(sm)),'prediction_outside_valid':len(set(sm)-valid)}
corpus=read(MAIN/'modules/needs/experiments/runs/20261213_topics_v3/data/corpus.csv')
corpus_ids={r['doc_id'] for r in corpus}
result['v3_corpus_fields']=list(corpus[0]);result['v3_joins']={'excerpts':len(corpus),'unique_docs':len(corpus_ids),'missing_source_ids':len(corpus_ids-set(dm)),'sentiment_matched_excerpts':sum(r['doc_id'] in sm for r in corpus),'sentiment_matched_docs':len(corpus_ids&set(sm)),'sentiment_unmatched_doc_ids':sorted(corpus_ids-set(sm)),'matched_sentiment_distribution_excerpts':dict(Counter(sm[r['doc_id']]['sentiment'] for r in corpus if r['doc_id'] in sm))}
result['module_source_joins']={}
for rel in ['modules/needs/output/doc_needs.csv','modules/competitor/output/brand_opinions.csv','modules/competitor/output/comparison_pairs.csv','modules/marketing/output/event_cases.csv']:
    rows=cache[rel];ids={r['doc_id'] for r in rows if r.get('doc_id')};result['module_source_joins'][rel]={'rows':len(rows),'unique_docs':len(ids),'missing_documents':len(ids-set(dm)),'overlap_v3_docs':len(ids&corpus_ids),'missing_id_field_or_empty_rows':sum(not r.get('doc_id') for r in rows)}
joined=cache['modules/voice/experiment/doc_sentiment_joined.csv.gz']; fields=list(joined[0]); common=[x for x in sent[0] if x in fields];jm={r['doc_id']:r for r in joined}
result['sentiment_joined_consistency']={'id_sets_equal':set(jm)==set(sm),'different_common_field_counts':dict(Counter(k for id in set(jm)&set(sm) for k in common if jm[id][k]!=sm[id][k])),'different_text_from_documents':sum(r.get('text_clean')!=dm[r['doc_id']].get('text_clean') for r in joined if r['doc_id'] in dm)}
# Reproduce the document membership of TS getDataStore without starting server or invoking APIs.
frontend={f"n_{r['note_id']}":'raw_note' for r in cache['notes.csv']}
for r in cache['modules/competitor/output/brand_opinions.csv']:
    if r.get('doc_id') and r['doc_id'] not in frontend:frontend[r['doc_id']]='opinion_evidence'
for r in cache['modules/needs/output/doc_needs.csv']:
    if r.get('doc_id') and r['doc_id'] not in frontend:frontend[r['doc_id']]='need_fallback'
result['frontend_membership_static_reproduction']={'rows_unique_ids':len(frontend),'source_counts':dict(Counter(frontend.values())),'documents_absent':len(set(dm)-set(frontend)),'unknown_ids':len(set(frontend)-set(dm)),'sentiment_ids_absent':len(set(sm)-set(frontend)),'v3_docs_by_frontend_source':dict(Counter(frontend.get(id,'absent') for id in corpus_ids))}
# Inspect only declared CSV and JSON paths in dataStore, not secrets or test files.
ts=(OTHER/'server/dataStore.ts').read_text(encoding='utf-8')
paths=re.findall(r"read(?:Csv|Json)(?:<[^>]+>)?\('([^']+)'\)",ts)
result['frontend_missing_data_files']=[x for x in paths if not (OTHER/x).exists()]
result['reproducibility_missing_inputs']={'docs_slim.csv.gz':not any(OTHER.rglob('docs_slim.csv.gz')),'app.py':not (OTHER/'app.py').exists(),'requirements.txt':not (OTHER/'requirements.txt').exists()}
(OUT/'data_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
for k in ['documents_comparison','sentiment_coverage','v3_joins','module_source_joins','sentiment_joined_consistency','frontend_membership_static_reproduction','frontend_missing_data_files','reproducibility_missing_inputs']:
    print(k,json.dumps(result[k],ensure_ascii=False))
print('PROFILES',json.dumps({k:{f:v for f,v in p.items() if f!='fields' and f!='sha256'} for k,p in result['profiles'].items()},ensure_ascii=False))
print('IDENTICAL',json.dumps(result['same_as_main'],ensure_ascii=False))
