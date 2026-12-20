const fs=require('fs'),assert=require('assert'),path=require('path');
const d=JSON.parse(fs.readFileSync(path.join(__dirname,'../output/events.json'),'utf8'));
assert(d.events.length>=7);assert.equal(new Set(d.events.map(e=>e.id)).size,d.events.length);
for(const e of d.events){
 assert.equal(e.comments,e.samples.length);assert.equal(e.comments,e.direct+e.context);
 assert.equal(e.comments,Object.values(e.sentiment).reduce((a,b)=>a+b,0));
 assert.equal(e.comments,e.days.reduce((a,b)=>a+(b.comments??0),0));
 assert.equal(e.notes,e.days.reduce((a,b)=>a+(b.notes??0),0));
 assert.equal(new Set(e.samples.map(s=>s.id)).size,e.comments);
 assert(e.samples.every(s=>s.date>=e.start&&s.date<=e.end));
 assert(e.days.every(x=>x.comments===null||x.negative+x.positive+x.neutral===x.comments));
 assert(e.topics.every(t=>t.count===e.samples.filter(s=>s.topics.includes(t.name)).length));
 assert(e.metrics.length&&e.gap);for(const m of e.metrics){for(const field of ['date','category','name','value','scope','status','publisher','sourceTitle','url','limitation','verifiedOn'])assert(m[field],e.id+' 缺字段 '+field);assert(/^https?:\/\//.test(m.url))}
}
console.log('PASS: '+d.events.length+' events, '+d.events.reduce((n,e)=>n+e.comments,0)+' comments, '+d.events.reduce((n,e)=>n+e.metrics.length,0)+' cited metrics.');
