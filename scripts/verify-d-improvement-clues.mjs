import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const root=process.cwd(),out=path.join(root,'docs/d_improvement_clues_20261215');fs.mkdirSync(out,{recursive:true});
const base='http://127.0.0.1:3022',checks=[],errors=[],network=[];let server,chrome,ws,id=0;const pending=new Map();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn){let last;const end=Date.now()+25000;while(Date.now()<end){try{const v=await fn();if(v)return v;}catch(e){last=e;}await sleep(200);}throw last||Error('timeout');}
function check(name,value){assert(value,name);checks.push({name,status:'PASS'});}
try{
 server=spawn(process.execPath,['node_modules/tsx/dist/cli.mjs','scripts/start-production.ts'],{cwd:root,env:{...process.env,PORT:'3022',HOST:'127.0.0.1'},stdio:['ignore',fs.openSync(path.join(out,'server.stdout.log'),'w'),fs.openSync(path.join(out,'server.stderr.log'),'w')]});
 const health=await until(async()=>{const r=await fetch(base+'/api/health');return r.ok&&r.json();});check('A authority 77060',health.docs===77060);
 chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=9342','--user-data-dir='+path.join(root,'.local/chrome-needs-business'),'about:blank'],{stdio:'ignore'});
 const tab=await until(async()=>{const a=await(await fetch('http://127.0.0.1:9342/json')).json();return a.find(x=>x.type==='page');});
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((res,rej)=>{ws.addEventListener('open',res,{once:true});ws.addEventListener('error',rej,{once:true});});
 ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails);if(m.method==='Log.entryAdded'&&m.params.entry.level==='error')errors.push(m.params.entry);if(m.method==='Network.loadingFailed')network.push(m.params);if(m.method==='Network.responseReceived'&&m.params.response.status>=400)network.push(m.params.response);if(m.id){const q=pending.get(m.id);if(q){pending.delete(m.id);m.error?q.reject(Error(JSON.stringify(m.error))):q.resolve(m.result);}}});
 const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});
 const ev=async expression=>{const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value;};
 const frame=expression=>ev(`(()=>{const d=document.querySelector('iframe[src="/api/modules/needs/html"]').contentDocument;return (${expression});})()`);
 await send('Runtime.enable');await send('Log.enable');await send('Network.enable');await send('Page.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url:base});
 await until(()=>ev(`!!document.querySelector('[role="tab"]')`));await ev(`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察').click()`);
 await until(()=>frame(`d.querySelector('#evidencePage')?.textContent`));
 await until(()=>frame(`d.querySelector('#supplementScope')?.textContent.includes('权威底座')`));
 const structure=await frame(`[...d.querySelectorAll('[data-business-section]')].map(x=>x.dataset.businessSection)`);check('exact four business sections',JSON.stringify(structure)===JSON.stringify(['消费者需求概览','品牌需求差异','需求机会与变化','消费者证据与改进建议']));
 const charts=await frame(`Object.fromEntries(['typesChart','topicChart','opportunityChart','heatmap','trendChart','evidence','ideas'].map(id=>[id,{length:d.getElementById(id)?.innerHTML.length,svg:d.getElementById(id)?.querySelectorAll('svg').length}]))`);check('seven original business visualizations filled',Object.values(charts).every(x=>x.length>0));
 const text=await frame(`d.body.innerText`);check('no experiment tables/model identifiers in business view',!(/Macro.F1|BERTopic|LDA|seed.?42|bertopic_m|lda_k|模型实验与探索性主题|分类模型比较/.test(text)));check('history and 26-theme disclosure',text.includes('历史图表口径')&&text.includes('26个人工主题')&&text.includes('B模块正式情感版本未统一'));
 check('unmounted experimental/support panels',await ev(`!document.querySelector('[data-testid="needs-experiment-panel"]')`));
 const quotes=()=>frame(`[...d.querySelectorAll('#evidence .quote')].map(x=>({id:x.dataset.evidenceId,text:x.innerText}))`);
 check('default six quotes', (await quotes()).length===6);
 const first=(await quotes())[0].id;await frame(`(d.querySelector('#nextEvidence').click(),true)`);check('next page changes actual rows',(await quotes())[0].id!==first);await frame(`(d.querySelector('#prevEvidence').click(),true)`);check('previous page returns rows',(await quotes())[0].id===first);
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value=${JSON.stringify(first)};e.dispatchEvent(new Event('input',{bubbles:true}));return true;})()`);check('unique ID search returns one', (await quotes()).length===1);
 await frame(`(()=>{const e=d.querySelector('#evidenceSearch');e.value='';e.dispatchEvent(new Event('input'));const s=d.querySelector('#evidenceTopic');s.selectedIndex=1;s.dispatchEvent(new Event('change'));return true;})()`);
 const theme=await frame(`d.querySelector('#evidenceTopic').value`);check('theme selector filters actual quotes',(await quotes()).every(q=>q.text.includes(theme)));
 await frame(`(()=>{const s=d.querySelector('#evidenceTopic');s.value='';s.dispatchEvent(new Event('change'));return true;})()`);
 const brands=['喜茶','霸王茶姬','蜜雪冰城','茉莉奶白','一点点'],brandRows={};
 for(const b of brands){await frame(`(d.querySelector('button[data-brand="${b}"]').click(),true)`);const q=await quotes();check('historical brand filter '+b,q.length>0&&q.every(x=>x.text.includes(b)));brandRows[b]=await frame(`d.querySelector('#typesChart').innerText`);}

 await frame(`(d.querySelector('button[data-brand="全部品牌"]').click(),true)`);
 check('improvement heading renamed',await frame(`d.querySelector('#ideas').previousElementSibling.previousElementSibling.textContent==='基于消费者反馈的产品改进线索'`));
 const cards=await frame(`[...d.querySelectorAll('[data-improvement-topic]')].map(c=>({topic:c.dataset.improvementTopic,count:Number(c.querySelector('[data-related-doc-count]').dataset.relatedDocCount),expected:new Set(d.defaultView.eval('ROWS').filter(r=>r.topic===c.dataset.improvementTopic).map(r=>r.doc)).size,quotes:[...c.querySelectorAll('blockquote')].map(q=>q.dataset.sourceId),action:c.querySelector('.improvement-action').innerText,open:c.querySelector('details').open}))`);
 check('three improvement cards with verified document counts',cards.length===3&&cards.every(c=>c.count===c.expected&&c.quotes.length>0&&new Set(c.quotes).size===c.quotes.length&&c.action.includes('建议验证动作')&&!c.open));
 await frame(`(d.querySelector('.improvement-clue summary').click(),true)`);
 check('card click expands original evidence',await frame(`d.querySelector('.improvement-clue details').open`));
 const originalMatches=await frame(`[...d.querySelectorAll('.improvement-clue blockquote')].every(q=>d.defaultView.eval('ROWS').some(r=>r.doc===q.dataset.sourceId&&q.textContent.includes(r.sentence)))`);
 check('each quote matches original sentence and document',originalMatches);
 await frame(`(d.querySelector('[data-improvement-evidence]').click(),true)`);
 check('card links to filtered paginated evidence',await frame(`d.querySelector('#evidenceSource').value==='historical'&&d.querySelector('#evidenceTopic').value==='减少甜度'`));
 check('count limitations disclosed',await frame(`d.querySelector('#ideas').previousElementSibling.textContent.includes('不等于独立消费者人数')`));
 check('five pain comparison cards',await frame(`d.querySelectorAll('#brandPain article').length===5`));
 const clueCount=await frame(`d.querySelectorAll('#needClues article').length`);check('supplementary clues populated',clueCount>0);
 await frame(`(d.querySelector('#needClues button').click(),true)`);check('clue traces one supplemental quote',(await quotes()).length===1&&await frame(`d.querySelector('#evidenceSource').value==='supplement'`));
 check('supplemental quote type populated',(await quotes())[0].text.includes('undefined')===false);
 const boot=await(await fetch(base+'/api/bootstrap')).json();const scopeCounts={};
 for(const b of brands){const params={mainBrand:b,competitors:[],dateRange:[boot.minDate,boot.maxDate],categories:[],validOnly:true,docType:'全部'};const data=await(await fetch(base+'/api/needs/evidence',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(params)})).json();check('source mapping '+b,data.rows.length>0&&data.rows.every(r=>r.doc_primary_brand===b));scopeCounts[b]=data.rows.length;}
 const oldScope=await frame(`d.querySelector('#supplementScope').innerText`);
 const filterChanged=await ev(`(()=>{const s=document.querySelector('#main-brand-select');if(!s)return false;s.value=s.value==='一点点'?'喜茶':'一点点';s.dispatchEvent(new Event('change',{bubbles:true}));return true;})()`);check('outer brand select exists',filterChanged);
 await until(()=>frame(`d.querySelector('#supplementScope').innerText!==${JSON.stringify(oldScope)}&&!d.querySelector('#supplementScope').innerText.includes('正在')`));check('top filter bridge updates supplemental scope',true);
 // Reset historical view for screenshots; quotes remain paginated.
 await frame(`(()=>{const b=d.querySelector('button[data-brand="全部"]');if(b)b.click();const s=d.querySelector('#evidenceSource');s.value='historical';s.dispatchEvent(new Event('change'));const e=d.querySelector('#evidenceSearch');e.value='';e.dispatchEvent(new Event('input'));return true;})()`);
 for(const section of ['types','brands','opportunity','trend']){await ev(`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');const n=f.contentDocument.getElementById('${section}');window.scrollTo(0,window.scrollY+f.getBoundingClientRect().top+n.getBoundingClientRect().top-30);return true;})()`);await sleep(300);const image=await send('Page.captureScreenshot',{format:'png'});fs.writeFileSync(path.join(out,section+'.png'),Buffer.from(image.data,'base64'));}
 check('no runtime or browser console errors',errors.length===0);check('no failed network requests',network.length===0);
 fs.writeFileSync(path.join(out,'verification.json'),JSON.stringify({status:'PASS',timestamp:new Date().toISOString(),base,checks,structure,charts,scopeCounts,clueCount,improvementCards:cards,errors,network},null,2));console.log(JSON.stringify({status:'PASS',checks,scopeCounts,clueCount},null,2));
}catch(e){fs.writeFileSync(path.join(out,'failure.json'),JSON.stringify({error:e.stack,checks,errors,network},null,2));throw e;}finally{if(ws)ws.close();if(chrome)chrome.kill();if(server)spawn('taskkill',['/pid',String(server.pid),'/t','/f'],{stdio:'ignore'});}
