import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const root=process.cwd(),out=path.join(root,'docs/d_semantic_final_20261215');fs.mkdirSync(out,{recursive:true});
const base='http://127.0.0.1:3000',checks=[],errors=[],network=[];const evidenceRequests=[];let server,chrome,ws,id=0;const pending=new Map();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn){let last;const end=Date.now()+25000;while(Date.now()<end){try{const v=await fn();if(v)return v;}catch(e){last=e;}await sleep(200);}throw last||Error('timeout');}
function check(name,value){assert(value,name);checks.push({name,status:'PASS'});}
try{
 const health=await until(async()=>{const r=await fetch(base+'/api/health');return r.ok&&r.json();});check('A authority 77060',health.docs===77060);
 chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=9352','--user-data-dir='+path.join(root,'.local/chrome-semantic-final'),'about:blank'],{stdio:'ignore'});
 const tab=await until(async()=>{const a=await(await fetch('http://127.0.0.1:9352/json')).json();return a.find(x=>x.type==='page');});
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((res,rej)=>{ws.addEventListener('open',res,{once:true});ws.addEventListener('error',rej,{once:true});});
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.method==='Network.requestWillBeSent'&&m.params.request.url.endsWith('/api/needs/evidence')&&m.params.request.postData)evidenceRequests.push(JSON.parse(m.params.request.postData));if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);if(m.method==='Log.entryAdded'&&m.params.entry.level==='error')errors.push(m.params.entry);if(m.method==='Network.loadingFailed')network.push(m.params);if(m.method==='Network.responseReceived'&&m.params.response.status>=400)network.push(m.params.response);if(m.id){const q=pending.get(m.id);if(q){pending.delete(m.id);m.error?q.reject(Error(JSON.stringify(m.error))):q.resolve(m.result);}}});
 const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
 const ev=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value;};
 const frame=expression=>ev(`(()=>{const d=document.querySelector('iframe[src="/api/modules/needs/html"]').contentDocument;return (${expression});})()`);
 await send('Runtime.enable');await send('Log.enable');await send('Network.enable');await send('Page.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url:base});
 await until(()=>ev(`!!document.querySelector('[role="tab"]')`));await ev(`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察').click()`);
 await until(()=>frame(`d.querySelector('#evidencePage')?.textContent`));
 await until(()=>frame(`d.querySelector('#supplementScope')?.textContent.startsWith('补充探索样本 · 随全局筛选变化')`));

 await until(()=>frame(`d.querySelector('[data-product-docs]')?.dataset.productDocs!==''`));
 const expected=JSON.parse(fs.readFileSync(path.join(root,'docs/d_business_final_20261215/expected.json'),'utf8')),formal=expected.formal;const count=rs=>new Set(rs.map(r=>r.doc)).size;
 const titles=await frame(`[...d.querySelectorAll('.section>.sec-title')].map(x=>x.textContent)`);
 assert.deepEqual(titles,['消费者最关注什么？','不同品牌的需求有什么区别？','消费者具体希望改善什么？','品牌下一步可以验证什么？']);check('four ordered business sections',true);assert.equal(await frame(`[...d.querySelectorAll('.hero-stat')].filter(e=>getComputedStyle(e).display!=='none').length`),3);assert(await frame(`d.querySelector('#takeaways').closest('.panel').hidden`));check('only three visible key metrics; repeated takeaway cards hidden',true);
 assert.equal(await frame(`d.querySelector('#opportunityChart')`),null);assert(await frame(`!d.querySelector('#historyNeedsTrend').open`));check('scatter removed from business DOM; historical trend collapsed',true);
 assert(await frame(`d.querySelector('#needsEvidenceDialog').open===false`));assert.equal(await frame(`d.querySelectorAll('[data-formal-topic]').length`),8);
 await frame(`(d.querySelector('#expandFormalTopics').click(),true)`);assert.equal(await frame(`d.querySelectorAll('[data-formal-topic]').length`),26);check('formal top8 expands to original26 topics',true);
 const bars=await frame(`[...d.querySelectorAll('[data-formal-topic]')].map(x=>({topic:x.dataset.formalTopic,n:+x.querySelector('.value').textContent}))`);bars.forEach(x=>assert.equal(x.n,count(formal.filter(r=>r.topic===x.topic))));
 await frame(`(d.querySelector('[data-formal-topic="减少甜度"]').click(),true)`);assert(await frame(`d.querySelector('#needsEvidenceDialog').open&&d.querySelector('#evidenceTopic').value==='减少甜度'&&d.querySelector('#evidenceCount').textContent.includes('命中 40 段')`));assert.equal(await frame(`d.querySelectorAll('#evidence .quote').length`),2);
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});assert(await frame(`!d.querySelector('#needsEvidenceDialog').open`));check('theme opens exact formal evidence and modal Escape closes',true);
 for(const mode of ['count','share']){
  await frame(`(d.querySelector('[data-heat-mode="${mode}"]').click(),true)`);
  const cells=await frame(`[...d.querySelectorAll('.heat-cell')].map(c=>({b:c.dataset.brand,t:c.dataset.topic,n:+c.dataset.count,den:+c.dataset.den,share:+c.dataset.share,top:c.dataset.top,text:c.textContent,title:c.title}))`);
  for(const c of cells){const rs=formal.filter(r=>r.brand===c.b),n=count(rs.filter(r=>r.topic===c.t)),den=count(rs);assert.equal(c.n,n);assert.equal(c.den,den);assert.equal(c.share,n/den);assert.equal(c.text,n?(mode==='count'?String(n):(n/den*100).toFixed(1)+'%'):'—');assert(c.title.includes(c.b)&&c.title.includes(c.t)&&c.title.includes('命中 '+n+'篇'));}
  await frame(`(d.querySelector('.heat-cell[data-brand="霸王茶姬"][data-topic="口味改进"]').click(),true)`);assert(await frame(`d.querySelector('#needsEvidenceDialog').open&&d.querySelector('#readerBrand').value==='霸王茶姬'&&d.querySelector('#evidenceTopic').value==='口味改进'`));
  await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 }
 check('all heat cells independently recomputed in both modes; clicks reach exact brand/theme quotes',true);
 await frame(`(d.querySelector('.brand-head[data-heat-brand="蜜雪冰城"]').click(),true)`);assert(await frame(`d.querySelector('#needsEvidenceDialog').open&&d.querySelector('#readerBrand').value==='蜜雪冰城'&&d.querySelector('#evidenceTopic').value===''`));assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 '+${formal.filter(r=>r.brand==='蜜雪冰城').length}+' 段')`));await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);check('heat brand headers open full matching-brand formal evidence',true);

 await frame(`(d.querySelector('#openFormalEvidence').click(),true)`);
 await frame(`(()=>{const e=d.querySelector('#evidenceTopic');e.value='';e.dispatchEvent(new Event('change'));return true;})()`);assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 400 段')`));
 const first=await frame(`d.querySelector('#evidence .quote').dataset.evidenceId`);await frame(`(d.querySelector('#nextEvidence').click(),true)`);assert.notEqual(await frame(`d.querySelector('#evidence .quote').dataset.evidenceId`),first);
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value=${JSON.stringify(first)};e.dispatchEvent(new Event('input'));return true;})()`);assert.equal(await frame(`d.querySelectorAll('#evidence .quote').length`),1);await frame(`(d.querySelector('#evidence .quote details summary').click(),true)`);assert(await frame(`d.querySelector('#evidence .quote details').open`));
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value='';e.dispatchEvent(new Event('input'));return true;})()`);
 await frame(`(()=>{const e=d.querySelector('#readerBrand');e.value='一点点';e.dispatchEvent(new Event('change'));return true;})()`);assert(await frame(`d.querySelector('#brandSwitch .active').dataset.brand==='一点点'`));
 await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 check('all400 formal queries search pagination brand select and source tracing work',true);
 const observedClues=[];
 const keys=await frame(`[...d.querySelectorAll('[data-clue-key]')].map(e=>e.dataset.clueKey)`);
 for(const key of keys){
  const cfg=expected.directions.find(c=>c.key===key);assert(cfg);
  await frame(`(d.querySelector('[data-clue-key="${key}"]').click(),true)`);assert.equal(await frame(`d.querySelector('#clueDetail').dataset.activeClue`),key);
  const quotes=await frame(`[...d.querySelectorAll('[data-clue-evidence]')].map(e=>({id:e.dataset.clueEvidence,text:e.childNodes[0].textContent}))`);
  for(const q of quotes){assert(cfg.ids.includes(q.id));assert.equal(expected.assignments[q.id],cfg.topic);assert.equal(expected.excerpts.find(x=>x.sentence_id===q.id).raw_excerpt,q.text);}
  await frame(`(d.querySelector('#readClueEvidence').click(),true)`);assert(await frame(`d.querySelector('#needsEvidenceDialog').open&&d.querySelector('#evidenceSource').value==='supplement'`));
  const counts=await frame(`d.querySelector('#evidenceCount').textContent`);assert(!counts.includes('命中 400 段'));observedClues.push({key,quotes,count:counts});await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);
 }
 check('curated directions exact member IDs match frozen assignments confirmed reviews and verbatim source text',true);
 await frame(`(d.querySelector('#showMixedClues').click(),true)`);
 const rawKeys=await frame(`[...d.querySelectorAll('[data-clue-key]')].map(e=>e.dataset.clueKey).filter(k=>k.startsWith('reviewed:'))`);assert(rawKeys.length>0);
 for(const key of rawKeys){await frame(`(d.querySelector('[data-clue-key="${key}"]').click(),true)`);const boundary=await frame(`d.querySelector('#clueDetail .clue-boundary').textContent`);assert(boundary.includes('混杂')||boundary.includes('探索性')||(key.endsWith(':7')&&boundary.includes('等待、价格'))||(key.endsWith(':13')&&boundary.includes('并非都已调整糖度')));assert(await frame(`d.querySelectorAll('#clueDetail [data-clue-evidence]').length<=2`));}
 check('current-scope reviewed groups remain accessible; mixed directions keep interpretation boundaries',true);
 await frame(`(d.querySelector('#historyNeedsTrend>summary').click(),true)`);assert(await frame(`d.querySelector('#historyNeedsTrend').open&&d.querySelector('#trendChart svg')!==null`));
 const baseline=JSON.parse(fs.readFileSync(path.join(root,'docs/d_business_final_20261215/before-dom.json'),'utf8'));assert.equal(await frame(`d.querySelector('#trendChart').innerHTML`),baseline.trend);
 const products=await frame(`[...d.querySelectorAll('[data-product-docs]')].map(x=>+x.dataset.productDocs)`);assert.deepEqual(products,[40,61,199]);
 for(const b of ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']){await frame(`(d.querySelector('button[data-brand="${b}"]').click(),true)`);const rs=formal.filter(r=>r.brand===b);assert(await frame(`d.querySelector('#productClueScope').textContent.startsWith('历史正式需求样本 · ${b}')`));assert.deepEqual(await frame(`[...d.querySelectorAll('[data-product-docs]')].map(x=>+x.dataset.productDocs)`),['减少甜度','回归旧品','口味改进'].map(t=>count(rs.filter(r=>r.topic===t))));const points=await frame(`[...d.querySelectorAll('#trendChart circle')].map(c=>({t:c.dataset.topic,m:c.dataset.month,n:+c.dataset.count}))`);points.forEach(p=>assert.equal(p.n,count(rs.filter(r=>r.topic===p.t&&r.month===p.m))));}
 await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 for(let i=0;i<3;i++){await frame(`(d.querySelectorAll('.product-evidence>summary')[${i}].click(),true)`);assert(await frame(`d.querySelectorAll('.product-evidence')[${i}].open&&d.querySelector('#productEvidence${i} [data-product-sentence]')!==null`));await frame(`(d.querySelector('#productEvidence${i} .product-source summary').click(),true)`);assert(await frame(`d.querySelector('#productEvidence${i} .source-body').textContent.length>0`));}
 check('three product directions40/61/199 and brand-specific counts verified; evidence and fulltext expand',true);check('historical monthly SVG matches baseline; each brand monthly value recomputed by unique doc',true);
 // Real global controls are independent from the formal400 scope.
 const originalRows=formal,expectedSource=JSON.parse(fs.readFileSync(path.join(root,'docs/d_business_final_20261215/filter_expected_sources.json'),'utf8'));
 function expectedIDs(params){const brands=new Set([params.mainBrand,...params.competitors]);const docs=new Set(expectedSource.documents.filter(d=>brands.has(d.brand_primary)&&(!params.validOnly||(+d.is_low_info===0&&+d.is_dup_text===0))&&(params.docType==='全部'||d.doc_type===(params.docType==='笔记'?'note':'comment'))&&d.date>=params.dateRange[0]&&d.date<=params.dateRange[1]&&(!params.categories.length||params.categories.some(c=>d.categories.split('|').includes(c)))).map(d=>d.doc_id));return expectedSource.excerpts.filter(e=>docs.has(e.doc_id)).map(e=>e.id).sort();}
 const filterResults=[];
 async function verifyCurrentScope(label){await until(()=>frame(`!d.querySelector('#supplementScope').textContent.includes('正在')&&d.querySelector('#supplementScope').textContent.includes('已与统一来源数据核对')`));const params=evidenceRequests.at(-1);const api=await(await fetch(base+'/api/needs/evidence',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(params)})).json();assert.deepEqual(api.rows.map(r=>r.sentence_id).sort(),expectedIDs(params));assert.deepEqual(await frame(`[...d.querySelectorAll('[data-product-docs]')].map(e=>+e.dataset.productDocs)`),[40,61,199]);filterResults.push({label,params,excerpts:api.rows.length,docs:new Set(api.rows.map(r=>r.doc_id)).size});}
 await verifyCurrentScope('initial');
 async function afterControl(expression,label){const n=evidenceRequests.length;await ev(expression);await until(()=>evidenceRequests.length>n);await verifyCurrentScope(label);}
 await afterControl(`(()=>{const s=document.querySelector('#main-brand-select');s.value='蜜雪冰城';s.dispatchEvent(new Event('change',{bubbles:true}));return true;})()`,'global main brand');
 await afterControl(`(()=>{const s=document.querySelector('#main-brand-select').closest('.filter-row-primary').querySelectorAll('.ctrl-field')[1].querySelector('button');s.click();return true;})()`,'global competitor');
 const actualStart=await ev(`document.querySelector('input[aria-label="开始日期"]').value`);const dateNext=actualStart==='2026-10-01'?'2026-11-01':'2026-10-01';
 await afterControl(`(()=>{const e=document.querySelector('input[aria-label="开始日期"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,${JSON.stringify(dateNext)});e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));return true;})()`,'global date');
 await afterControl(`(()=>{[...document.querySelectorAll('.filter-row-secondary .filter-toggle')].find(x=>x.textContent.trim()==='奶茶').click();return true;})()`,'global category');
 check('real top mainbrand competitor date category controls update only supplemental evidence with independent source membership',true);

 // Validate the complete310 exploratory scope through a controlled same-parent filter message.
 const broad={...filterResults[0].params,mainBrand:'喜茶',competitors:['蜜雪冰城','霸王茶姬','茉莉奶白','一点点'],dateRange:['1900-01-01','2100-12-31'],categories:[],validOnly:false,docType:'全部'};
 const broadResponse=await(await fetch(base+'/api/needs/evidence',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(broad)})).json();assert.equal(broadResponse.rows.length,310);assert.equal(new Set(broadResponse.rows.map(r=>r.doc_id)).size,302);
 await ev(`(document.querySelector('iframe[src="/api/modules/needs/html"]').contentWindow.postMessage({type:'needs-business-filters',filters:${JSON.stringify(broad)}},location.origin),true)`);
 await until(()=>frame(`d.querySelector('#supplementScope').textContent.includes('310 段')`));
 await frame(`(d.querySelector('#showMixedClues').checked=true,d.querySelector('#showMixedClues').dispatchEvent(new Event('change')),true)`);
 const fullKeys=await frame(`[...d.querySelectorAll('[data-clue-key]')].map(x=>x.dataset.clueKey)`);assert.equal(fullKeys.filter(k=>k.startsWith('reviewed:')).length,16);assert.equal(fullKeys.filter(k=>!k.startsWith('reviewed:')).length,9);
 const verifiedMemberSets=[];
 async function verifyMembers(wanted,label){
  const seen=[];let pages=0;
  do{
   const rows=await frame(`[...d.querySelectorAll('#evidence .quote')].map(e=>({id:e.dataset.evidenceId,text:e.querySelector('p').textContent,source:e.querySelector('details p').textContent}))`);
   for(const row of rows){const raw=expected.excerpts.find(x=>x.sentence_id===row.id);assert(raw);assert.equal(row.text,'“'+raw.raw_excerpt+'”');seen.push(row.id);const source=broadResponse.rows.find(r=>r.sentence_id===row.id);assert(source);assert.equal(row.source,source.doc_text);}
   pages++;if(await frame(`d.querySelector('#nextEvidence').disabled`))break;
   await frame(`(d.querySelector('#nextEvidence').click(),true)`);assert(pages<200);
  }while(true);
  assert.deepEqual(seen.slice().sort(),wanted.slice().sort());assert.equal(new Set(seen).size,seen.length);verifiedMemberSets.push({label,ids:seen,pages});
 }
 for(const cfg of expected.directions){await frame(`(d.querySelector('[data-clue-key="${cfg.key}"]').click(),true)`);await frame(`(d.querySelector('#readClueEvidence').click(),true)`);assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 ${cfg.ids.length} 段')`));assert(await frame(`d.querySelector('#readerBrand').disabled`));await verifyMembers(cfg.ids,cfg.key);await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);}
 // Explicit raw group readers contain all frozen members, not the curated subsets.
 for(const key of fullKeys.filter(k=>k.startsWith('reviewed:'))){await frame(`(d.querySelector('[data-clue-key="${key}"]').click(),true)`);await frame(`(d.querySelector('#readClueEvidence').click(),true)`);const topic=key.split(':').at(-1),members=Object.entries(expected.assignments).filter(([id,t])=>t===topic).map(([id])=>id);assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 ${members.length} 段')`));await verifyMembers(members,key);await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);}
 await frame(`(()=>{d.querySelector('#openFormalEvidence').click();d.querySelector('#evidenceSearch').value='';const s=d.querySelector('#evidenceSource');s.value='supplement';s.dispatchEvent(new Event('change'));const t=d.querySelector('#evidenceTopic');t.value='';t.dispatchEvent(new Event('change'));return true;})()`);
 assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 310 段')`));
 await verifyMembers(broadResponse.rows.map(r=>r.sentence_id),'all-supplement-including-outliers');
 await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);
 check('complete310 excerpts302 docs separate from formal400; all9 explicit directions and all16 full groups queryable',true);
 const displayNames={'sweet-after-adjustment':'甜感偏强与搭配体验','sweet-opposites':'糖度选择与不同风味感受','evening':'饮用后睡眠与心慌自述'};
 for(const [key,label] of Object.entries(displayNames)){await frame(`(d.querySelector('[data-clue-key="${key}"]').click(),true)`);assert.equal(await frame(`d.querySelector('#clueDetail h4').textContent`),label);assert(await frame(`d.querySelector('#clueDetail').textContent.includes('后续核查')`));}
 await frame(`(d.querySelector('[data-clue-key="sweet-after-adjustment"]').click(),d.querySelector('#readClueEvidence').click(),true)`);
 for(const [id,note] of [['D0014-01','gelato'],['D0266-01','麒麟大口茶'],['D0232-01','后续打算']]){
  await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value='${id}';e.dispatchEvent(new Event('input'));return true;})()`);
  assert.equal(await frame(`d.querySelector('#evidence .quote').dataset.evidenceId`),id);assert(await frame(`d.querySelector('#evidence').textContent.includes('${note}')`));
 }
 await frame(`(d.querySelector('#needsEvidenceDialog .reader-close').click(),true)`);
 check('all310 frozen member excerpts and fulltexts verified through actual pagination; no fuzzy group matching',true);
 check('neutral sweetness and sleep labels plus dessert cross-brand and future-plan context notes',true);

 await frame(`(d.querySelector('#openFormalEvidence').click(),true)`);
 // Backdrop close uses real browser input in iframe coordinates.

 const modalVisible=await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]'),r=f.contentDocument.querySelector('#needsEvidenceDialog').getBoundingClientRect(),fr=f.getBoundingClientRect();return {top:r.top+fr.top,bottom:r.bottom+fr.top,left:r.left+fr.left,frameLeft:fr.left,frameTop:fr.top};})()`);
 assert(modalVisible.top>=0&&modalVisible.top<1080);assert(modalVisible.bottom<=1100);
 const backdrop={x:modalVisible.frameLeft+2,y:modalVisible.top+30};assert(backdrop.x<modalVisible.left);
 await send('Input.dispatchMouseEvent',{type:'mousePressed',x:backdrop.x,y:backdrop.y,button:'left',clickCount:1});await send('Input.dispatchMouseEvent',{type:'mouseReleased',x:backdrop.x,y:backdrop.y,button:'left',clickCount:1});await until(()=>frame(`!d.querySelector('#needsEvidenceDialog').open`));
 check('reader visible in parent browser viewport; close button Escape and actual backdrop click work',true);
 // Reload restores actual visible global controls and the default scope before taking screenshots.
 await send('Page.navigate',{url:base});await until(()=>ev(`!!document.querySelector('[role="tab"]')`));await ev(`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察').click()`);await until(()=>frame(`d.querySelector('#supplementScope')?.textContent.startsWith('补充探索样本 · 随全局筛选变化')`));await until(()=>frame(`d.querySelector('[data-product-docs]')?.dataset.productDocs!==''`));
 const shots=async(selector,file)=>{await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');window.scrollTo(0,window.scrollY+f.getBoundingClientRect().top+f.contentDocument.querySelector('${selector}').getBoundingClientRect().top-20);return true;})()`);await sleep(200);const x=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,file),Buffer.from(x.data,'base64'));};
 assert(await frame(`d.querySelector('#supplementScope').textContent.startsWith('补充探索样本 · 随全局筛选变化')`));
 const initialScope=evidenceRequests.at(-1);const initialAPI=await(await fetch(base+'/api/needs/evidence',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(initialScope)})).json();
 const defaultScope={filters:initialScope,excerpts:initialAPI.rows.length,docs:new Set(initialAPI.rows.map(r=>r.doc_id)).size};
 fs.writeFileSync(path.join(out,'default-scope.json'),JSON.stringify(defaultScope,null,2));
 await frame(`(d.querySelector('#showMixedClues').click(),true)`);
 const raw7=await frame(`[...d.querySelectorAll('[data-clue-key]')].find(x=>x.dataset.clueKey.startsWith('reviewed:')&&x.dataset.clueKey.endsWith(':7'))?.dataset.clueKey`);
 if(raw7){await frame(`(d.querySelector('[data-clue-key="${raw7}"]').click(),true)`);assert.equal(await frame(`d.querySelector('#clueDetail h4').textContent`),'饮后体验与其他消费讨论');assert(await frame(`d.querySelector('#clueDetail .clue-boundary').textContent.includes('等待、价格')`));}
 await frame(`(d.querySelector('#showMixedClues').click(),true)`);
 await frame(`(d.querySelector('[data-clue-key="sweet-after-adjustment"]').click(),true)`);
 check('scope notices reflect real global and independent report brand filters; full T7 avoids uniform night-time interpretation',true);

 const stableDOM=await frame(`Object.fromEntries(['#types','#brands','#historyNeedsTrend','#brandSwitch'].map(s=>[s,d.querySelector(s).outerHTML]))`);
 fs.writeFileSync(path.join(out,'after-stable-dom.json'),JSON.stringify(stableDOM,null,2));
 const stableBefore=JSON.parse(fs.readFileSync(path.join(out,'before-stable-dom.json'),'utf8'));assert.deepEqual(stableDOM,stableBefore);check('overview heatmap monthly panel and report brand switch DOM byte-identical to pre-change baseline',true);

 for(const width of [1920,1440]){await send('Emulation.setDeviceMetricsOverride',{width,height:1080,deviceScaleFactor:1,mobile:false});await sleep(200);assert(await frame(`d.documentElement.scrollWidth<=d.documentElement.clientWidth+1`));for(const [id,name] of [['types','overview'],['brands','brands'],['opportunity','explorer'],['trend','actions']])await shots('#'+id,'after-'+name+'-'+width+'.png');
  await ev(`window.scrollTo(0,0)`);await sleep(250);const metrics=await send('Page.getLayoutMetrics');const size=metrics.cssContentSize||metrics.contentSize;
  const fullshot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true,clip:{x:0,y:0,width:width,height:Math.ceil(size.height),scale:1}});fs.writeFileSync(path.join(out,'after-full-'+width+'.png'),Buffer.from(fullshot.data,'base64'));
 }
 check('1920 and1440 responsive no horizontal overflow',true);const missingIcon=x=>x.url===base+'/favicon.ico'&&(x.status===404||x.source==='network');const peripheralWarnings=[...errors,...network].filter(missingIcon);check('no business console exceptions (optional missing favicon recorded separately)',errors.filter(x=>!missingIcon(x)).length===0);check('no noncancelled business network failure',network.filter(x=>!x.canceled&&!missingIcon(x)).length===0);
 fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify({status:'PASS',timestamp:new Date().toISOString(),checks,titles,observedClues,filterResults,verifiedMemberSets,errors,network,peripheralWarnings},null,2));console.log(JSON.stringify({status:'PASS',checks},null,2));
}catch(e){fs.writeFileSync(path.join(out,'failure.json'),JSON.stringify({error:e.stack,checks,errors,network},null,2));throw e;}finally{if(ws)ws.close();if(chrome)chrome.kill();}
