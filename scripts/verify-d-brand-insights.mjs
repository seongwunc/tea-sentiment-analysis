import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const root=process.cwd(),out=path.join(root,'docs/d_brand_insights_20261215');fs.mkdirSync(out,{recursive:true});
const base='http://127.0.0.1:3000',checks=[],errors=[],network=[];const evidenceRequests=[];let server,chrome,ws,id=0;const pending=new Map();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn){let last;const end=Date.now()+25000;while(Date.now()<end){try{const v=await fn();if(v)return v;}catch(e){last=e;}await sleep(200);}throw last||Error('timeout');}
function check(name,value){assert(value,name);checks.push({name,status:'PASS'});}
try{
 const health=await until(async()=>{const r=await fetch(base+'/api/health');return r.ok&&r.json();});check('A authority 77060',health.docs===77060);
 chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=9348','--user-data-dir='+path.join(root,'.local/chrome-final-detail'),'about:blank'],{stdio:'ignore'});
 const tab=await until(async()=>{const a=await(await fetch('http://127.0.0.1:9348/json')).json();return a.find(x=>x.type==='page');});
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((res,rej)=>{ws.addEventListener('open',res,{once:true});ws.addEventListener('error',rej,{once:true});});
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.method==='Network.requestWillBeSent'&&m.params.request.url.endsWith('/api/needs/evidence')&&m.params.request.postData)evidenceRequests.push(JSON.parse(m.params.request.postData));if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);if(m.method==='Log.entryAdded'&&m.params.entry.level==='error')errors.push(m.params.entry);if(m.method==='Network.loadingFailed')network.push(m.params);if(m.method==='Network.responseReceived'&&m.params.response.status>=400)network.push(m.params.response);if(m.id){const q=pending.get(m.id);if(q){pending.delete(m.id);m.error?q.reject(Error(JSON.stringify(m.error))):q.resolve(m.result);}}});
 const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
 const ev=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value;};
 const frame=expression=>ev(`(()=>{const d=document.querySelector('iframe[src="/api/modules/needs/html"]').contentDocument;return (${expression});})()`);
 await send('Runtime.enable');await send('Log.enable');await send('Network.enable');await send('Page.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url:base});
 await until(()=>ev(`!!document.querySelector('[role="tab"]')`));await ev(`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察').click()`);
 await until(()=>frame(`d.querySelector('#evidencePage')?.textContent`));
 await until(()=>frame(`d.querySelector('#supplementScope')?.textContent.includes('已与统一来源数据核对')`));

 await until(()=>frame(`d.querySelector('[data-product-docs]')?.dataset.productDocs!==''`));
 const source=JSON.parse(fs.readFileSync(path.join(out,'expected-evidence.json'),'utf8')),rows=source.rows;
 const before=JSON.parse(fs.readFileSync(path.join(out,'before-dom.json'),'utf8'));
 const count=rs=>new Set(rs.map(r=>r.doc)).size;
 function topics(rs){const keys=[...new Set(rs.map(r=>r.topic))];return keys.map(topic=>({topic,docs:count(rs.filter(r=>r.topic===topic))})).sort((a,b)=>b.docs-a.docs||a.topic.localeCompare(b.topic,'zh-CN'));}
 await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 const current=await frame(`({types:d.querySelector('#typesChart').innerHTML,topic:d.querySelector('#topicChart').innerHTML,heat:d.querySelector('#heatmap').innerHTML,scatter:d.querySelector('#opportunityChart').innerHTML,trend:d.querySelector('#trendChart').innerHTML,quoteIds:[...d.querySelectorAll('#evidence .quote')].map(x=>x.dataset.evidenceId),quoteText:[...d.querySelectorAll('#evidence .quote>p')].map(x=>x.textContent),nav:d.querySelector('.nav-inner').innerHTML,header:d.querySelector('header').innerHTML})`);
 const beforeQuotes=await ev(`(()=>{const d=new DOMParser().parseFromString(${JSON.stringify(before.evidence)},'text/html');return {quoteIds:[...d.querySelectorAll('.quote')].map(x=>x.dataset.evidenceId),quoteText:[...d.querySelectorAll('.quote>p')].map(x=>x.textContent)};})()`);const beforeComparable={...before,...beforeQuotes};delete beforeComparable.evidence;
 for(const key of Object.keys(beforeComparable))assert.deepEqual(current[key],beforeComparable[key],key+' changed unexpectedly');
 check('all existing chart SVG/HTML, formal reader text and IDs, header and navigation remain intact',true);
 assert(await frame(`d.querySelectorAll('[data-insight-brand-card]').length===5`));
 assert(await frame(`!d.querySelector('#brandSupportingStats').open&&!d.querySelector('#brandScatterDetails').open&&!d.querySelector('#brandSupplementDetails').open`));
 check('five business brand entries; research-style auxiliary charts collapsed by default',true);
 const screenshots=async(sel,name)=>{await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');window.scrollTo(0,window.scrollY+f.getBoundingClientRect().top+f.contentDocument.querySelector('${sel}').getBoundingClientRect().top-20);return true;})()`);await sleep(200);const shot=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,name),Buffer.from(shot.data,'base64'));};
 await screenshots('#types','after-overview.png');
 const verified=[];
 for(const brand of ['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点']){
  await frame(`(d.querySelector('[data-insight-select="${brand}"]').click(),true)`);
  assert(await frame(`d.querySelector('#brandSwitch .active').dataset.brand===${JSON.stringify(brand)}`));
  const rs=rows.filter(r=>r.brand===brand),others=rows.filter(r=>r.brand!==brand),den=count(rs),otherDen=count(others),expected=topics(rs).slice(0,3);
  const cards=await frame(`[...d.querySelectorAll('[data-insight-topic]')].map(e=>({topic:e.dataset.insightTopic,docs:+e.dataset.insightDocs,den:+e.dataset.insightDen,otherDocs:+e.dataset.otherDocs,otherDen:+e.dataset.otherDen,text:e.querySelector('.comparison').textContent,id:e.querySelector('[data-insight-evidence]').dataset.insightEvidence,quote:e.querySelector('[data-insight-evidence]').textContent,reading:e.querySelector('p').textContent,action:e.querySelector('.brand-validation p').textContent}))`);
  assert.equal(cards.length,3);assert.deepEqual(cards.map(c=>({topic:c.topic,docs:c.docs})),expected);
  for(const c of cards){assert.equal(c.den,den);assert.equal(c.otherDen,otherDen);assert.equal(c.otherDocs,count(others.filter(r=>r.topic===c.topic)));assert(c.text.includes((c.docs/den*100).toFixed(1)+'%'));assert(c.text.includes((c.otherDocs/otherDen*100).toFixed(1)+'%'));const original=rows.find(r=>r.id===c.id);assert(original);assert.equal(original.sentence,c.quote);assert.equal(original.brand,brand);assert.equal(original.topic,c.topic);assert.equal(source.documents[original.doc].brand_primary,brand);assert(c.action.length>8);}
  await frame(`(()=>{const e=d.querySelector('#evidenceTopic');e.value='';e.dispatchEvent(new Event('change'));return true;})()`);
  assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 ${rs.length} 段')`));
  const product=await frame(`[...d.querySelectorAll('[data-product-docs]')].map(e=>+e.dataset.productDocs)`);assert.deepEqual(product,['减少甜度','回归旧品','口味改进'].map(topic=>count(rs.filter(r=>r.topic===topic))));
  await frame(`(d.querySelector('[data-insight-read]').click(),true)`);
  const target=expected[0].topic;assert(await frame(`d.querySelector('#evidenceSource').value==='historical'&&d.querySelector('#evidenceTopic').value===${JSON.stringify(target)}`));
  const matchCount=rs.filter(r=>r.topic===target).length;assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 ${matchCount} 段')`));
  verified.push({brand,den,otherDen,cards});
  if(brand==='霸王茶姬')await screenshots('#types','after-chagee.png');
  if(brand==='一点点')await screenshots('#types','after-yidiandian.png');
  await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 }
 check('five brands top themes shares pooled comparator evidence exact text and attribution independently verified',true);
 check('brand-entry buttons select existing internal filter; topic buttons reach matching formal reader',true);
 check('brand-switch formal quote totals and existing product counts remain correct',true);
 await frame(`(()=>{const e=d.querySelector('#evidenceTopic');e.value='';e.dispatchEvent(new Event('change'));return true;})()`);
 assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 400 段')`));
 const first=await frame(`d.querySelector('#evidence .quote').dataset.evidenceId`);await frame(`(d.querySelector('#nextEvidence').click(),true)`);assert.notEqual(await frame(`d.querySelector('#evidence .quote').dataset.evidenceId`),first);
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value=${JSON.stringify(first)};e.dispatchEvent(new Event('input'));return true;})()`);assert.equal(await frame(`d.querySelectorAll('#evidence .quote').length`),1);
 await frame(`(d.querySelector('#evidence .quote details summary').click(),true)`);assert(await frame(`d.querySelector('#evidence .quote details').open`));
 check('all400 formal reader search pagination and source expansion remain available',true);
 for(const id of ['brandSupportingStats','brandScatterDetails','brandSupplementDetails']){await frame(`(d.querySelector('#${id}>summary').click(),true)`);assert(await frame(`d.querySelector('#${id}').open`));}
 assert(await frame(`d.querySelectorAll('#opportunityChart [data-scatter-topic]').length===14`));
 check('existing auxiliary distributions and scatter expand with intact original values',true);
 const heatModes=await frame(`[...d.querySelectorAll('[data-heat-mode]')].map(e=>e.dataset.heatMode)`);assert.deepEqual(heatModes,['share','count']);
 await frame(`(d.querySelector('[data-heat-mode="count"]').click(),true)`);assert(await frame(`d.querySelector('[data-heat-mode="count"]').getAttribute('aria-pressed')==='true'`));
 await frame(`(d.querySelector('[data-heat-mode="share"]').click(),true)`);assert.equal(await frame(`d.querySelector('#heatmap').innerHTML`),before.heat);
 check('heatmap percentage/count controls unchanged',true);
 await until(()=>frame(`d.querySelectorAll('[data-clue]').length>0`));
 const defaultClues=await frame(`d.querySelectorAll('[data-clue]').length`);await frame(`(d.querySelector('#showMixedClues').click(),true)`);assert(await frame(`d.querySelectorAll('[data-clue]').length>=${defaultClues}`));
 await frame(`(d.querySelector('[data-clue]').click(),true)`);assert(await frame(`!!d.querySelector('#clueDetail blockquote')`));await frame(`(d.querySelector('#readClueEvidence').click(),true)`);assert(await frame(`d.querySelector('#evidenceSource').value==='supplement'&&d.querySelectorAll('#evidence .quote').length>0`));
 check('supplemental clue filtering detail and reader evidence remain functional without new formal categories',true);
 for(let i=0;i<3;i++){await frame(`(d.querySelectorAll('.product-evidence>summary')[${i}].click(),true)`);assert(await frame(`d.querySelectorAll('.product-evidence')[${i}].open&&d.querySelector('#productEvidence${i} [data-product-sentence]')!==null`));await frame(`(d.querySelector('#productEvidence${i} .product-source summary').click(),true)`);assert(await frame(`d.querySelector('#productEvidence${i} .source-body').textContent.length>0`));}
 check('three product directions true40/61/199 documents and source evidence retained',await frame(`[...d.querySelectorAll('[data-product-docs]')].map(x=>+x.dataset.productDocs).join(',')==='40,61,199'`));
 await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 for(const width of [1920,1440]){await send('Emulation.setDeviceMetricsOverride',{width,height:1080,deviceScaleFactor:1,mobile:false});await sleep(200);assert(await frame(`d.documentElement.scrollWidth<=d.documentElement.clientWidth+1`));await screenshots('#types','after-'+width+'.png');}
 check('1920 and1440 no horizontal overflow',true);
 const technical=await frame(`d.querySelector('#brandNeedsReading').textContent`);assert(!/LDA|BERTopic|seed|checkpoint|TF-IDF|BERT|F1/.test(technical));check('brand business reading has no model or experiment metrics',true);
 check('no console exceptions',errors.length===0);check('no noncancelled network failures',network.filter(x=>!x.canceled).length===0);
 fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify({status:'PASS',checks,verified,errors,network,timestamp:new Date().toISOString()},null,2));console.log(JSON.stringify({status:'PASS',checks},null,2));
}catch(e){fs.writeFileSync(path.join(out,'failure.json'),JSON.stringify({error:e.stack,checks,errors,network},null,2));throw e;}finally{if(ws)ws.close();if(chrome)chrome.kill();}
