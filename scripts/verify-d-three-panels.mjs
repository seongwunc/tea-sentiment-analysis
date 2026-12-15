import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const root=process.cwd(),out=path.join(root,'docs/d_three_panels_20261215');fs.mkdirSync(out,{recursive:true});
const base='http://127.0.0.1:3022',checks=[],errors=[],network=[];let server,chrome,ws,id=0;const pending=new Map();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn){let last;const end=Date.now()+25000;while(Date.now()<end){try{const v=await fn();if(v)return v;}catch(e){last=e;}await sleep(200);}throw last||Error('timeout');}
function check(name,value){assert(value,name);checks.push({name,status:'PASS'});}
try{
 server=spawn(process.execPath,['node_modules/tsx/dist/cli.mjs','scripts/start-production.ts'],{cwd:root,env:{...process.env,PORT:'3022',HOST:'127.0.0.1'},stdio:['ignore',fs.openSync(path.join(out,'server.stdout.log'),'w'),fs.openSync(path.join(out,'server.stderr.log'),'w')]});
 const health=await until(async()=>{const r=await fetch(base+'/api/health');return r.ok&&r.json();});check('A authority 77060',health.docs===77060);
 chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=9346','--user-data-dir='+path.join(root,'.local/chrome-three-panels'),'about:blank'],{stdio:'ignore'});
 const tab=await until(async()=>{const a=await(await fetch('http://127.0.0.1:9346/json')).json();return a.find(x=>x.type==='page');});
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((res,rej)=>{ws.addEventListener('open',res,{once:true});ws.addEventListener('error',rej,{once:true});});
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);if(m.method==='Log.entryAdded'&&m.params.entry.level==='error')errors.push(m.params.entry);if(m.method==='Network.loadingFailed')network.push(m.params);if(m.method==='Network.responseReceived'&&m.params.response.status>=400)network.push(m.params.response);if(m.id){const q=pending.get(m.id);if(q){pending.delete(m.id);m.error?q.reject(Error(JSON.stringify(m.error))):q.resolve(m.result);}}});
 const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
 const ev=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value;};
 const frame=expression=>ev(`(()=>{const d=document.querySelector('iframe[src="/api/modules/needs/html"]').contentDocument;return (${expression});})()`);
 await send('Runtime.enable');await send('Log.enable');await send('Network.enable');await send('Page.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url:base});
 await until(()=>ev(`!!document.querySelector('[role="tab"]')`));await ev(`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察').click()`);
 await until(()=>frame(`d.querySelector('#evidencePage')?.textContent`));
 await until(()=>frame(`d.querySelector('#supplementScope')?.textContent.includes('权威底座')`));
 await until(()=>frame(`d.querySelector('[data-product-docs]')?.dataset.productDocs!==''`));
 const expected=JSON.parse(fs.readFileSync(path.join(root,'docs/d_product_clues_20261215/expected_evidence.json'),'utf8'));
 const api=await(await fetch(base+'/api/needs/product-clues')).json();
 const digest=x=>createHash('sha256').update(x).digest('hex');
 check('301 historical direction excerpts only',api.rows.length===301&&api.total_excerpts===400&&api.total_source_docs===391);
 for(const row of api.rows){const e=expected.find(x=>x.id===row.id);assert(e,row.id);for(const key of ['doc','sentence','topic','type','brand','date','categories'])assert.equal(row[key],e[key],row.id+':'+key);assert.equal(digest(row.source_text),e.source_text_sha256,row.id+':fulltext');}
 check('all 301 texts IDs dates brands categories and fulltexts independently match source',true);
 fs.writeFileSync(path.join(out,'expression_hints_audit.json'),JSON.stringify(api.rows.map(r=>({id:r.id,doc:r.doc,topic:r.topic,legacy_type:r.type,hint:r.hint})),null,2));
 const checksCounts={},topics=['减少甜度','回归旧品','口味改进'];
 for(const b of ['全部品牌','喜茶','霸王茶姬','蜜雪冰城','茉莉奶白','一点点']){
  await frame(`(d.querySelector('button[data-brand="${b}"]').click(),true)`);
  const actual=await frame(`[...d.querySelectorAll('[data-product-topic]')].map(c=>({topic:c.dataset.productTopic,count:Number(c.querySelector('[data-product-docs]').dataset.productDocs),label:c.querySelector('[data-product-docs]').innerText}))`);
  assert.equal(actual.length,3);for(const c of actual){const n=new Set(expected.filter(e=>e.topic===c.topic&&(b==='全部品牌'||e.brand===b)).map(e=>e.doc)).size;assert.equal(c.count,n,b+c.topic);assert.equal(c.label,n+' 篇');}checksCounts[b]=actual;
 }
 check('six brand scopes deduplicate counts dynamically and display 篇',true);
 await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 for(let index=0;index<3;index++){
  const topic=topics[index];await frame(`(d.querySelectorAll('.product-evidence>summary')[${index}].click(),true)`);
  const q=await frame(`[...d.querySelectorAll('#productEvidence${index} [data-product-sentence]')].map(n=>({id:n.dataset.productSentence,text:n.innerText,body:n.querySelector('.source-body')?.textContent}))`);assert.equal(q.length,3);
  for(const entry of q){const e=expected.find(x=>x.id===entry.id);assert.equal(e.topic,topic);for(const key of ['sentence','doc','brand','type','topic','date'])assert(entry.text.includes(e[key]));assert.equal(digest(entry.body),e.source_text_sha256);}
  const first=q[0].id;await frame(`(d.querySelector('#productEvidence${index} [data-product-next]').click(),true)`);assert.notEqual(await frame(`d.querySelector('#productEvidence${index} [data-product-sentence]').dataset.productSentence`),first);
  await frame(`(()=>{const input=d.querySelector('[data-product-search="${index}"]');input.value=${JSON.stringify(first)};input.dispatchEvent(new Event('input'));return true;})()`);assert.equal(await frame(`d.querySelectorAll('#productEvidence${index} [data-product-sentence]').length`),1);
  await frame(`(()=>{const input=d.querySelector('[data-product-search="${index}"]');input.value='__no_such_sentence__';input.dispatchEvent(new Event('input'));return true;})()`);assert.equal(await frame(`d.querySelectorAll('#productEvidence${index} [data-product-sentence]').length`),0);
  await frame(`(()=>{const input=d.querySelector('[data-product-search="${index}"]');input.value='';input.dispatchEvent(new Event('input'));const select=d.querySelector('[data-product-kind="${index}"]');select.value='request';select.dispatchEvent(new Event('change'));return true;})()`);
  const ids=await frame(`[...d.querySelectorAll('#productEvidence${index} [data-product-sentence]')].map(x=>x.dataset.productSentence)`);assert(ids.every(id=>api.rows.find(r=>r.id===id).hint.group==='request'));
  await frame(`(()=>{const select=d.querySelector('[data-product-kind="${index}"]');select.value='all';select.dispatchEvent(new Event('change'));return true;})()`);
 }
 check('each card opens real source-linked evidence search paging no-match and expression filter',true);
 check('return-wish versus related discussion kept distinct',api.rows.find(r=>r.id==='D0003-01').hint.group==='request'&&api.rows.find(r=>r.id==='D0031-01').hint.group==='discussion'&&api.rows.find(r=>r.id==='D0123-01').hint.group==='discussion');
 const cardText=await frame(`d.querySelector('#ideas').innerText`);check('business content and scope stated',cardText.includes('相关来源文档数')&&!/LDA|BERTopic|seed|主题编号/.test(cardText)&&await frame(`d.querySelector('#productClueScope').innerText.includes('不受顶部品牌、日期、品类')`));
 // Screenshot the compact cards, then the actual evidence panel.
 async function productShot(name){await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');const n=f.contentDocument.querySelector('#ideas').closest('.panel');window.scrollTo(0,window.scrollY+f.getBoundingClientRect().top+n.getBoundingClientRect().top-20);return true;})()`);await sleep(250);const shot=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,name),Buffer.from(shot.data,'base64'));}
 await frame(`([...d.querySelectorAll('.product-evidence')].forEach(x=>x.open=false),true)`);await productShot('after.png');
 await frame(`(d.querySelector('.product-evidence').open=true,true)`);await productShot('after-evidence.png');
 // Date/category changes must NOT pretend to filter this historical block.
 const originalStart=await ev(`document.querySelector('input[aria-label="开始日期"]').value`);
 const previousCounts=await frame(`[...d.querySelectorAll('[data-product-docs]')].map(e=>e.innerText)`);
 const filterAction=await ev(`(()=>{const el=document.querySelector('input[aria-label="开始日期"]');const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;setter.call(el,'2026-11-01');el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));const c=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='咖啡');if(c)c.click();return !!c;})()`);
 check('category control actually clicked',filterAction);await sleep(700);check('date and category controls actually changed',await ev(`document.querySelector('input[aria-label="开始日期"]').value==='2026-11-01'&&[...document.querySelectorAll('.filter-toggle')].some(b=>b.textContent.trim()==='咖啡'&&b.classList.contains('active'))`));assert.deepEqual(await frame(`[...d.querySelectorAll('[data-product-docs]')].map(e=>e.innerText)`),previousCounts);check('top date/category leave disclosed historical counts unchanged',true);
 await ev(`(()=>{const el=document.querySelector('input[aria-label="开始日期"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,${JSON.stringify(originalStart)});el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));[...document.querySelectorAll('.filter-toggle')].find(b=>b.textContent.trim()==='咖啡').click();return true;})()`);await sleep(700);

 // Lexical adapter internals are private; verify via the same read-only API instead.
 const bootstrap=await(await fetch(base+'/api/bootstrap')).json();
 const fullEvidence=await(await fetch(base+'/api/needs/evidence',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({mainBrand:'喜茶',competitors:['蜜雪冰城','霸王茶姬','茉莉奶白','一点点'],dateRange:[bootstrap.minDate,bootstrap.maxDate],categories:[],validOnly:false,docType:'全部'})})).json();
 await ev(`document.querySelector('iframe[src="/api/modules/needs/html"]').contentWindow.postMessage({type:'needs-business-filters',filters:{mainBrand:'喜茶',competitors:['蜜雪冰城','霸王茶姬','茉莉奶白','一点点'],dateRange:[${JSON.stringify(bootstrap.minDate)},${JSON.stringify(bootstrap.maxDate)}],categories:[],validOnly:false,docType:'全部'}},location.origin)`);
 await until(()=>frame(`d.querySelector('#supplementScope').textContent.includes('310 段')`));
 await frame(`(()=>{const e=d.querySelector('#showMixedClues');e.checked=true;e.dispatchEvent(new Event('change'));return true;})()`);
 assert.equal(await frame(`d.querySelectorAll('.clue-row').length`),16);
 const displayed=await frame(`[...d.querySelectorAll('.clue-row')].map(x=>({name:x.querySelector('.clue-name').textContent,count:Number(x.lastElementChild.textContent.replace(' 篇','')),tooltip:x.title}))`);
 for(const row of displayed){const topic=fullEvidence.topics.find(x=>x.trial==='bertopic_m8_s42_zh'&&x.display_label===row.name);assert(topic);const members=fullEvidence.rows.filter(x=>x.topic_keys.includes(topic.model_topic_key));assert.equal(row.count,new Set(members.map(x=>x.doc_id)).size);assert(members.some(x=>x.raw_excerpt===row.tooltip));}
 assert(displayed.every((x,i)=>!i||displayed[i-1].count>=x.count));check('all 16 clues available sorted by deduplicated doc count with real tooltip',true);
 await frame(`(()=>{const e=d.querySelector('#showMixedClues');e.checked=false;e.dispatchEvent(new Event('change'));return true;})()`);assert.equal(await frame(`d.querySelectorAll('.clue-row').length`),7);check('explicit reviewed mixed-ID toggle works',true);
 await frame(`(()=>{d.querySelector('button[data-brand="全部品牌"]').click();const e=d.querySelector('#evidenceSource');e.value='historical';e.dispatchEvent(new Event('change'));d.querySelector('#evidenceTopic').value='';d.querySelector('#evidenceSearch').value='';d.querySelector('#evidenceSearch').dispatchEvent(new Event('input'));return true;})()`);
 assert(await frame(`d.querySelector('#evidenceCount').textContent.includes('命中 400 段')`));assert.equal(await frame(`d.querySelector('#evidenceTopic').options.length`),27);check('400 formal quotes and 26 themes retained',true);
 const structure=await frame(`[...d.querySelectorAll('[data-business-section]')].map(x=>x.dataset.businessSection)`);check('exact four business sections',JSON.stringify(structure)===JSON.stringify(['消费者需求概览','品牌需求差异','需求机会与变化','消费者证据与改进建议']));
 const charts=await frame(`Object.fromEntries(['typesChart','topicChart','opportunityChart','heatmap','trendChart','evidence','ideas'].map(id=>[id,{length:d.getElementById(id)?.innerHTML.length,svg:d.getElementById(id)?.querySelectorAll('svg').length}]))`);check('seven original business visualizations filled',Object.values(charts).every(x=>x.length>0));
 const text=await frame(`d.body.innerText`);check('no experiment tables/model identifiers in business view',!(/Macro.F1|BERTopic|LDA|seed.?42|bertopic_m|lda_k|模型实验与探索性主题|分类模型比较/.test(text)));check('history and 26-theme disclosure',text.includes('历史图表口径')&&text.includes('26个人工主题')&&text.includes('B模块正式情感版本未统一'));
 check('unmounted experimental/support panels',await ev(`!document.querySelector('[data-testid="needs-experiment-panel"]')`));
 const quotes=()=>frame(`[...d.querySelectorAll('#evidence .quote')].map(x=>({id:x.dataset.evidenceId,text:x.innerText}))`);
 check('default three reader quotes', (await quotes()).length===3);
 const first=(await quotes())[0].id;await frame(`(d.querySelector('#nextEvidence').click(),true)`);check('next page changes actual rows',(await quotes())[0].id!==first);await frame(`(d.querySelector('#prevEvidence').click(),true)`);check('previous page returns rows',(await quotes())[0].id===first);
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value=${JSON.stringify(first)};e.dispatchEvent(new Event('input',{bubbles:true}));return true;})()`);check('unique ID search returns one', (await quotes()).length===1);
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value='';e.dispatchEvent(new Event('input'));const s=d.querySelector('#evidenceTopic');s.selectedIndex=1;s.dispatchEvent(new Event('change'));return true;})()`);
 const theme=await frame(`d.querySelector('#evidenceTopic').value`);check('theme selector filters actual quotes',(await quotes()).every(q=>q.text.includes(theme)));
 await frame(`(()=>{const s=d.querySelector('#evidenceTopic');s.value='';s.dispatchEvent(new Event('change'));return true;})()`);
 const brands=['喜茶','霸王茶姬','蜜雪冰城','茉莉奶白','一点点'],brandRows={};
 for(const b of brands){await frame(`(d.querySelector('button[data-brand="${b}"]').click(),true)`);const q=await quotes();check('historical brand filter '+b,q.length>0&&q.every(x=>x.text.includes(b)));brandRows[b]=await frame(`d.querySelector('#typesChart').innerText`);}
 check('five pain comparison cards',await frame(`d.querySelectorAll('#brandPain article').length===5`));
 const clueCount=await frame(`d.querySelectorAll('#needClues .clue-row').length`);check('supplementary clues populated',clueCount>0);
 await frame(`(d.querySelector('#needClues button').click(),d.querySelector('#readClueEvidence').click(),true)`);check('clue traces one supplemental quote',(await quotes()).length>0&&(await quotes()).length<=3&&await frame(`d.querySelector('#evidenceSource').value==='supplement'`));
 check('supplemental quote type populated',(await quotes())[0].text.includes('undefined')===false);
 const boot=await(await fetch(base+'/api/bootstrap')).json();const scopeCounts={};
 for(const b of brands){const params={mainBrand:b,competitors:[],dateRange:[boot.minDate,boot.maxDate],categories:[],validOnly:true,docType:'全部'};const data=await(await fetch(base+'/api/needs/evidence',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(params)})).json();check('source mapping '+b,data.rows.length>0&&data.rows.every(r=>r.doc_primary_brand===b));scopeCounts[b]=data.rows.length;}
 const oldScope=await frame(`d.querySelector('#supplementScope').innerText`);
 const filterChanged=await ev(`(()=>{const s=document.querySelector('#main-brand-select');if(!s)return false;s.value=s.value==='一点点'?'喜茶':'一点点';s.dispatchEvent(new Event('change',{bubbles:true}));return true;})()`);check('outer brand select exists',filterChanged);
 await until(()=>frame(`d.querySelector('#supplementScope').innerText!==${JSON.stringify(oldScope)}&&!d.querySelector('#supplementScope').innerText.includes('正在')`));check('top filter bridge updates supplemental scope',true);
 // Reset historical view for screenshots; quotes remain paginated.
 await frame(`(()=>{const b=d.querySelector('button[data-brand="全部品牌"]');if(b)b.click();const s=d.querySelector('#evidenceSource');s.value='historical';s.dispatchEvent(new Event('change'));const e=d.querySelector('#evidenceSearch');e.value='';e.dispatchEvent(new Event('input'));return true;})()`);
 for(const section of ['types','brands','opportunity','trend']){await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');const n=f.contentDocument.getElementById('${section}');window.scrollTo(0,window.scrollY+f.getBoundingClientRect().top+n.getBoundingClientRect().top-30);return true;})()`);await sleep(300);const image=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,section+'.png'),Buffer.from(image.data,'base64'));}


 await frame(`(()=>{d.querySelector('button[data-brand="全部品牌"]').click();const e=d.querySelector('#evidenceSource');e.value='historical';e.dispatchEvent(new Event('change'));d.querySelector('#evidenceSearch').value='';d.querySelector('#evidenceTopic').value='';d.querySelector('#evidenceSearch').dispatchEvent(new Event('input'));d.querySelectorAll('.product-evidence').forEach(x=>x.open=false);d.querySelector('#showMixedClues').dispatchEvent(new Event('change'));return true;})()`);
 check('three panels remain separate and in original sections',await frame(`d.querySelector('#needClues').closest('.section').id==='opportunity'&&d.querySelector('#ideas').closest('.section').id==='trend'&&d.querySelector('#evidence').closest('.panel')!==d.querySelector('#ideas').closest('.panel')`));
 for(const width of [1920,1440]){await send('Emulation.setDeviceMetricsOverride',{width,height:1080,deviceScaleFactor:1,mobile:false});await sleep(200);check('no iframe horizontal overflow '+width,await frame(`d.documentElement.scrollWidth<=d.documentElement.clientWidth+1`));}
 for(const [selector,name] of [['#needClues','after-clue-matrix.png'],['#evidence','after-reader.png'],['#ideas','after-products.png']]){
 await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');const n=f.contentDocument.querySelector('${selector}').closest('.panel');window.scrollTo(0,window.scrollY+f.getBoundingClientRect().top+n.getBoundingClientRect().top-20);return true;})()`);await sleep(250);const shot=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,name),Buffer.from(shot.data,'base64'));}
 // Other chart markup must be byte-identical to unmodified historical renderer on same rows.
 const originalHtml=fs.readFileSync(path.join(root,'modules/needs/output/assets/需求洞察报告.html'),'utf8');
 await ev(`(()=>{const f=document.createElement('iframe');f.id='original-chart-reference';f.style.display='none';document.body.append(f);f.srcdoc=${JSON.stringify(originalHtml)};return true;})()`);
 await until(()=>ev(`!!document.querySelector('#original-chart-reference').contentDocument.querySelector('#typesChart')?.innerHTML`));
 await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 const equal=await ev(`(()=>{const a=document.querySelector('iframe[src="/api/modules/needs/html"]').contentDocument,b=document.querySelector('#original-chart-reference').contentDocument;return Object.fromEntries(['typesChart','topicChart','opportunityChart','heatmap','trendChart'].map(id=>[id,a.getElementById(id).innerHTML===b.getElementById(id).innerHTML]));})()`);assert(Object.values(equal).every(Boolean));check('five original chart DOM outputs byte-identical at same brand scope',true);
 check('no runtime or browser console errors',errors.length===0);check('no failed network requests apart from browser-canceled navigation',network.filter(x=>!x.canceled).length===0);
 fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify({status:'PASS',timestamp:new Date().toISOString(),base,checks,structure,charts,scopeCounts,clueCount,chartEquivalence:equal,clueRows:displayed,productCounts:checksCounts,errors,network},null,2));console.log(JSON.stringify({status:'PASS',checks,scopeCounts,clueCount},null,2));
}catch(e){fs.writeFileSync(path.join(out,'failure.json'),JSON.stringify({error:e.stack,checks,errors,network},null,2));throw e;}finally{if(ws)ws.close();if(chrome)chrome.kill();if(server)spawn('taskkill',['/pid',String(server.pid),'/t','/f'],{stdio:'ignore'});}
