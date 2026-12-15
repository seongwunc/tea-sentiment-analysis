// Reuse the complete D semantic browser suite, isolating merge verification artifacts.
import fs from 'node:fs';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
const root=process.cwd(),work=path.join(root,'.local/d_main_merge_20261216');
fs.mkdirSync(work,{recursive:true});
let suite=fs.readFileSync(path.join(root,'scripts/verify-d-semantic-final.mjs'),'utf8');
const rewrite=(from,to)=>{if(!suite.includes(from))throw Error('Suite contract changed: '+from);suite=suite.replaceAll(from,to);};
rewrite("out=path.join(root,'docs/d_semantic_final_20261215')", "out=path.join(root,'docs/d_main_merge_20261216')");
rewrite("const base='http://127.0.0.1:3000'", "const base="+JSON.stringify(process.env.D_VERIFY_BASE_URL||'http://127.0.0.1:3031'));
rewrite('9352','9356');
rewrite("'.local/chrome-semantic-final'", "'.local/chrome-main-merge'");
rewrite("path.join(out,'before-stable-dom.json')", "path.join(root,'docs/d_semantic_final_20261215/before-stable-dom.json')");
const extra=`
 const integration={heightSamples:[],moduleResponses:[],competitorReport:null};
 await ev('window.scrollTo(0,0)');
 for(let sample=0;sample<8;sample++){
  integration.heightSamples.push(await ev(\`(()=>{const f=document.querySelector('iframe[src="/api/modules/needs/html"]');return {height:f.getBoundingClientRect().height,contentHeight:f.contentDocument.documentElement.scrollHeight};})()\`));
  await sleep(1000);
 }
 const heights=integration.heightSamples.slice(-4).map(s=>s.height);
 assert(Math.max(...heights)-Math.min(...heights)<=2);assert(Math.max(...heights)<20000);
 check('upstream AutoIframe height stays stable over eight seconds',true);
 const competitorResponse=await fetch(base+'/api/modules/competitor/html');assert.equal(competitorResponse.status,200);
 const competitorText=await competitorResponse.text();assert.equal(competitorText,fs.readFileSync(path.join(root,'modules/competitor/output/assets/competitor_report.html'),'utf8'));
 integration.competitorReport={status:competitorResponse.status,bytes:Buffer.byteLength(competitorText),sha256:createHash('sha256').update(competitorText).digest('hex')};
 await ev(\`[...document.querySelectorAll('[role="tab"]')].find(x=>x.textContent.trim()==='竞品对比').click()\`);
 await until(()=>ev(\`!!document.querySelector('a[href="/api/modules/competitor/html"]')\`));
 assert(await ev(\`document.querySelector('a[href="/api/modules/competitor/html"]').target==='_blank'\`));
 check('upstream competitor report entry rendered and API serves exact upstream HTML',true);
 for(const endpoint of ['/api/modules/voice/html','/api/modules/marketing/html']){
  const response=await fetch(base+endpoint);assert.equal(response.status,200);integration.moduleResponses.push({endpoint,status:response.status,bytes:(await response.text()).length});
 }
 check('voice and marketing report endpoints still available after merge',true);
 fs.writeFileSync(path.join(out,'integration.json'),JSON.stringify(integration,null,2));
`;
rewrite(" fs.writeFileSync(path.join(out,'verification.json')",extra+" fs.writeFileSync(path.join(out,'verification.json')");
const runner=path.join(work,'browser-suite.mjs');fs.writeFileSync(runner,suite);
const result=spawnSync(process.execPath,[runner],{cwd:root,stdio:'inherit',env:process.env});
process.exitCode=result.status??1;
