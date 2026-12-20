const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../output/dashboard.html'),'utf8');
const snapshot=html.match(/<script type="application\/json" id="snapshot">([\s\S]*?)<\/script>/)[1];
const script=html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
const d=JSON.parse(snapshot);assert.equal(d.events.length,7);
for(const e of d.events){
 assert.equal(e.comments,e.samples.length);
 assert.equal(e.comments,e.direct+e.context);
 assert.equal(e.comments,Object.values(e.sentiment).reduce((a,b)=>a+b,0));
 assert.equal(e.comments,e.days.reduce((a,b)=>a+(b.comments??0),0));
 assert.equal(e.notes,e.days.reduce((a,b)=>a+(b.notes??0),0));
 assert.equal(new Set(e.samples.map(s=>s.id)).size,e.comments);
 assert(e.samples.every(s=>s.date>=e.start&&s.date<=e.end));
 assert(e.days.every(x=>x.comments===null||x.negative+x.positive+x.neutral===x.comments));
 assert(e.topics.every(t=>t.count===e.samples.filter(s=>s.topics.includes(t.name)).length));
}
const els=new Map(),capture=[];
function elem(id){if(!els.has(id))els.set(id,{value:'',checked:false,innerHTML:'',textContent:'',classList:{toggle(){}},addEventListener(){},querySelectorAll(){return[]},scrollIntoView(){},click(){if(this.download)capture.push(this.download)},remove(){}});return els.get(id)}
elem('snapshot').textContent=snapshot;
let ctx=vm.createContext({console,URLSearchParams,location:{search:''},document:{getElementById:elem,createElement:()=>elem('download'),body:{append(){}}},URL:{createObjectURL:()=>'',revokeObjectURL(){}},Blob,setTimeout:()=>0});
vm.runInContext(script,ctx);
assert(elem('list').innerHTML.includes('门店食品安全'));assert(elem('detail').innerHTML.includes('事件发展曲线'));assert(elem('curve').innerHTML.includes('<svg'));
vm.runInContext("$('brand').value='一点点';render();",ctx);
assert.equal(vm.runInContext('visible().length',ctx),3);
vm.runInContext("compareOn=true;render();",ctx);
assert(elem('compare').innerHTML.includes('舆情事件横向对比'));assert(elem('compare').innerHTML.includes('相对日期趋势'));
vm.runInContext("setActive('alt-food-202606');emotion='neg';renderSamples(events.find(e=>e.id===active));",ctx);
assert(elem('samples').innerHTML.includes('负面'));
assert(vm.runInContext('matching(events.find(e=>e.id===active)).every(s=>s.sentiment==="neg")',ctx));
vm.runInContext("page=1;renderSamples(events.find(e=>e.id===active));exportReport(events.find(e=>e.id===active));exportSamples(events.find(e=>e.id===active));",ctx);
assert(elem('samples').innerHTML.includes('2 /'));assert.equal(capture.length,2);
vm.runInContext("$('start').value='2027-01-01';render();",ctx);assert.equal(vm.runInContext('visible().length',ctx),0);
console.log('PASS: snapshot invariants, JavaScript parsing/rendering with DOM stub, brand/date filtering, compare, sentiment filter, pager, export invocation.');
