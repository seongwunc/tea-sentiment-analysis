import assert from 'node:assert/strict';
import fs from 'node:fs';
import { parse } from 'csv-parse/sync';
import { getDataStore, filterDocs } from '../server/dataStore.js';
import { getNeedsEvidence } from '../server/needsEvidence.js';
import { BRANDS, CATEGORIES, FilterParams } from '../server/types.js';
const store = getDataStore();
const a: Record<string,string>[] = parse(fs.readFileSync('dataset/processed/documents.csv','utf8'),{columns:true,bom:true,skip_empty_lines:true});
assert.equal(a.length,77060); assert.equal(store.docs.length,a.length); assert.equal(store.docMap.size,a.length);
for(const r of a){ const d=store.docMap.get(r.doc_id)!; assert(d); for(const k of ['doc_id','doc_type','date','month','brand_primary','products','categories','ip_region','text_clean']) assert.equal((d as any)[k],r[k],`${r.doc_id} ${k}`); assert.equal(d.brands,r.brands_all); assert.equal(d.likes,Number(r.likes||0)); }
const params: FilterParams = { mainBrand:'喜茶',competitors:BRANDS.filter(b=>b!=='喜茶'),dateRange:[store.minDate,store.maxDate],categories:[],validOnly:false,docType:'全部' };
const all=getNeedsEvidence(store,params); assert.equal(all.scope.selected_excerpts,310); assert.equal(all.scope.selected_docs,302);
assert.equal(all.corpus.manual_topics,26); assert.equal(all.classification.methods.length,4);
const brandCounts: Record<string,number>={};
for(const b of BRANDS){const p={...params,mainBrand:b,competitors:[]}; const d=getNeedsEvidence(store,p); assert(d.rows.every(r=>r.doc_primary_brand===b)); brandCounts[b]=d.rows.length;}
assert.equal(Object.values(brandCounts).reduce((a,b)=>a+b,0),310);
const categoryCounts: Record<string,number>={};
for(const c of CATEGORIES){const d=getNeedsEvidence(store,{...params,categories:[c]});assert(d.rows.every(r=>r.categories.split('|').includes(c)));categoryCounts[c]=d.rows.length;}
assert.equal(getNeedsEvidence(store,{...params,dateRange:['1900-01-01','1900-01-02']}).rows.length,0);
for(const t of ['笔记','评论'] as const){ const d=getNeedsEvidence(store,{...params,docType:t});assert(d.rows.every(r=>store.docMap.get(r.doc_id)?.doc_type===(t==='笔记'?'note':'comment'))); }
const valid=getNeedsEvidence(store,{...params,validOnly:true});assert(valid.rows.every(r=>{const d=store.docMap.get(r.doc_id)!;return !d.is_low_info&&!d.is_dup_text;}));
for(const r of all.rows){assert.equal(r.document_sentiment_versions.length,2);assert(r.competitor_opinions.every(c=>c.doc_id===r.doc_id));}
for(const trial of ['lda_k10_s42','bertopic_m25_s42_zh','bertopic_m8_s42_zh']){const keys=all.rows.map(r=>r.topic_keys.filter(k=>k.startsWith(`topics_v3:${trial}:`)));assert(keys.every(k=>k.length===1));}
const report={status:'PASS',authority_docs:a.length,excerpts:all.rows.length,docs:all.scope.selected_docs,brandCounts,categoryCounts,valid_excerpts:valid.rows.length,topic_counts_by_trial:Object.fromEntries(['lda_k10_s42','bertopic_m25_s42_zh','bertopic_m8_s42_zh'].map(t=>[t,all.topics.filter(x=>x.trial===t && x.model_topic_id!=='-1').length])),sentiment_conflict_docs:all.scope.sentiment_conflict_docs,checked_fields_per_document:11, independent_test_read:false, date_range:[store.minDate,store.maxDate]};
fs.writeFileSync('docs/d_delivery_20261215/runtime_data_validation.json',JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
