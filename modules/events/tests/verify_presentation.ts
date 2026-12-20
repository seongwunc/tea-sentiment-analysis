import assert from 'node:assert/strict';
import fs from 'node:fs';
import { eventChartWindow, selectedEventBrands, eventTypeClass } from '../../../src/components/eventPresentation';

const data=JSON.parse(fs.readFileSync('modules/events/output/events.json','utf8'));
const food=data.events.find((e:any)=>e.id==='alt-food-202606');
assert.deepEqual(selectedEventBrands('一点点',['喜茶','茉莉奶白','一点点']),['一点点','喜茶','茉莉奶白']);
assert.equal(data.events.filter((e:any)=>selectedEventBrands('一点点',[]).includes(e.brand)).length,3);
assert.equal(data.events.filter((e:any)=>selectedEventBrands('一点点',['喜茶']).includes(e.brand)).length,4);
assert.equal(data.events.filter((e:any)=>selectedEventBrands('一点点',['喜茶','茉莉奶白','霸王茶姬','蜜雪冰城']).includes(e.brand)).length,7);
assert.equal(new Set(data.events.map((e:any)=>eventTypeClass(e.type))).size,7);
const window=eventChartWindow(food);
assert.equal(window.start,'2026-06-20');
assert.equal(window.end,'2026-07-08');
assert.equal(window.lastComment?.date,'2026-07-08');
assert.equal(window.days.find(d=>d.date==='2026-07-04')?.comments,null);
assert.equal(window.days.find(d=>d.date==='2026-06-27')?.notes,0);
assert.equal(food.days[0].date,'2026-06-16');
for(const e of data.events){
 const w=eventChartWindow(e);
 assert(w.days.every(d=>d.date>=w.start&&d.date<=w.end));
 assert(new Date(e.anchor).getTime()-new Date(w.start).getTime()<=3*86400000);
 assert(w.end>=e.anchor);
 assert(w.days.every(d=>e.days.includes(d)));
 const observed=e.days.filter((d:any)=>d.date>=w.start&&(d.comments!==null||d.notes!==null));
 assert.equal(w.end,[e.anchor,observed.at(-1)?.date||e.anchor].sort()[1]);
}
console.log('PASS: global brand scopes, seven distinct event labels, bounded chart windows, and original null/zero observations.');
