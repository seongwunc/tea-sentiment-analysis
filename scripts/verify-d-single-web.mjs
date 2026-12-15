import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
const root=process.cwd(),out=path.join(root,'docs/d_final_single_20261215_v2');
const pause=ms=>new Promise(r=>setTimeout(r,ms));
const logs=fs.openSync(path.join(out,'server-runtime.log'),'w');
const server=spawn(process.execPath,['node_modules/tsx/dist/cli.mjs','scripts/start-production.ts'],{cwd:root,env:{...process.env,PORT:'3016',HOST:'127.0.0.1',GEMINI_API_KEY:'',DEEPSEEK_API_KEY:''},stdio:['ignore',logs,logs]});
let chrome,ws;
async function until(fn,seconds=25){const start=Date.now();let last;while(Date.now()-start<seconds*1000){try{const v=await fn();if(v)return v;}catch(e){last=e;}await pause(200);}throw last||Error('Timed out');}
const results=[];
try{
 const base='http://127.0.0.1:3016';await until(async()=>{const h=await(await fetch(base+'/api/health')).json();return h.docs===77060;});
 const boot=await(await fetch(base+'/api/bootstrap')).json();assert.equal(boot.totalDocsCount,77060);assert.equal(boot.aiConfigured,false);
 const params={mainBrand:'喜茶',competitors:boot.brands.filter(x=>x!=='喜茶'),dateRange:[boot.minDate,boot.maxDate],categories:[],validOnly:false,docType:'全部'};
 async function post(route,p){const r=await fetch(base+route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(p)});assert.equal(r.status,200,route);return r.json();}
 const d=await post('/api/needs/evidence',params);assert.equal(d.rows.length,310);assert.equal(d.scope.selected_docs,302);assert.equal(d.classification.methods.length,4);assert.equal(d.classification.dev,204); assert.equal(d.holdout.n_scored,235); assert.equal(d.holdout.n_inputs,250); assert.equal(d.holdout.methods.length,4); assert(!JSON.stringify(d.holdout).includes('sentence_text')); assert(!JSON.stringify(d.holdout).includes('has_need_gold'));
 for(const b of boot.brands){const subset=await post('/api/needs/evidence',{...params,mainBrand:b,competitors:[]});assert(subset.rows.every(r=>r.doc_primary_brand===b));results.push({check:'HTTP brand '+b,rows:subset.rows.length,status:'PASS'});}
 for(const route of ['/api/summary','/api/needs/data','/api/competitor/data','/api/report']){const r=await post(route,params);assert(r);if(route==='/api/report'){assert(r.reportMd.includes('D模块新增实验与证据层'));assert(r.reportMd.includes('235句明确标签评分'));assert(!r.reportMd.includes('等待双人'));}results.push({check:route,status:'PASS'});}
 for(const route of ['/','/api/modules/voice/html','/api/modules/needs/html','/api/modules/marketing/html']){const r=await fetch(base+route);assert.equal(r.status,200);assert((await r.text()).length>100);results.push({check:route,status:'PASS'});}
 chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=9336','--user-data-dir='+path.join(root,'.local/chrome-d-single-verification'),'about:blank'],{stdio:'ignore'});
 const tabs=await until(async()=>{const r=await(await fetch('http://127.0.0.1:9336/json')).json();return r.find(x=>x.type==='page');});
 ws=new WebSocket(tabs.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
 let id=0;const pending=new Map(),exceptions=[];
 ws.addEventListener('message',event=>{const m=JSON.parse(event.data);if(m.id){const p=pending.get(m.id);if(p){pending.delete(m.id);m.error?p.reject(Error(JSON.stringify(m.error))):p.resolve(m.result);}}if(m.method==='Runtime.exceptionThrown')exceptions.push(m.params.exceptionDetails.text);});
 function send(method,params={}){return new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}));});}
 async function evaluate(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
 await send('Page.enable');await send('Runtime.enable');await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});await send('Page.navigate',{url:base});
 await until(()=>evaluate(`!![...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察')`));
 await evaluate(`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='需求洞察').click()`);
 await until(()=>evaluate(`!!document.querySelector('[data-testid="method-comparison"] tbody tr')`));
 assert.equal(await evaluate(`document.querySelectorAll('[data-testid="method-comparison"] tbody tr').length`),4);
 assert(await evaluate(`document.querySelector('[data-testid="needs-experiment-panel"]').textContent.includes('77,060')`));
 assert.equal(await evaluate(`document.querySelectorAll('[data-testid="holdout-comparison"] tbody tr').length`),4); assert(await evaluate(`document.querySelector('[data-testid="holdout-summary"]').textContent.includes('235句')`));
 const before=await evaluate(`document.querySelector('[data-testid="selected-excerpts"]').textContent`);
 await evaluate(`(()=>{const x=document.querySelector('[aria-label="主题方案"]');x.value='lda_k10_s42';x.dispatchEvent(new Event('change',{bubbles:true}));})()`);
 await until(()=>evaluate(`document.querySelector('[aria-label="主题方案"]').value==='lda_k10_s42' && document.querySelector('[data-testid="topic-distribution"]').querySelectorAll('tbody tr').length===11`));
 await evaluate(`document.querySelector('[data-testid="topic-distribution"]')?.scrollIntoView()`);
 await evaluate(`document.querySelector('[data-testid="needs-experiment-panel"]').scrollIntoView()`);
 await pause(400);
 const screenshot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,'需求洞察页面_运行验证.png'),Buffer.from(screenshot.data,'base64'));
 assert.equal(exceptions.length,0,JSON.stringify(exceptions));results.push({check:'Chrome real UI, 4 methods, topic switch, screenshot, no runtime exception',status:'PASS',default_selected_excerpts:before});
 await send('Browser.close').catch(()=>{});
 fs.writeFileSync(path.join(out,'web_runtime_validation.json'),JSON.stringify({status:'PASS',results,paid_api_calls:0,private_test_details_read:false,public_holdout_summary_verified:true},null,2));console.log(JSON.stringify({status:'PASS',results},null,2));
}finally{if(ws)ws.close();if(chrome&&!chrome.killed)chrome.kill();server.kill();fs.closeSync(logs);}
