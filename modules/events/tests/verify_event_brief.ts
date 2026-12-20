import assert from 'node:assert/strict';
import fs from 'node:fs';
import {buildBriefHtml,buildBriefMarkdown,briefFilename} from '../../../src/components/eventBriefReport';

const snapshot=JSON.parse(fs.readFileSync('modules/events/output/events.json','utf8'));
for(const event of snapshot.events){
  const html=buildBriefHtml(event,snapshot), md=buildBriefMarkdown(event,snapshot);
  assert(html.startsWith('<!DOCTYPE html>'));
  assert(html.includes(event.comments.toLocaleString('zh-CN')));
  assert.equal((html.match(/class="ebr-fact"/g)||[]).length,event.timeline.length);
  assert.equal((html.match(/class="ebr-metric"/g)||[]).length,event.metrics.length);
  assert(md.includes('| 核心指标 | 数值 | 说明 |\n| --- | ---: | --- |\n'));
  assert(md.includes('## 事件时间轴'));
  const scopeHtml=html.match(/<ul class="ebr-scope-list">(.*?)<\/ul>/s)?.[1];
  assert(scopeHtml,'data scope must be a bulleted list');
  const scopeMd=md.split('## 数据来源与口径\n\n')[1]?.split('\n\n---')[0];
  assert(scopeMd,'Markdown data scope section missing');
  const expected=event.note.trim()?9:8;
  assert.equal((scopeHtml.match(/<li>/g)||[]).length,expected);
  assert.equal(scopeMd.split('\n').filter(line=>line.startsWith('- **')).length,expected);
  assert(scopeHtml.includes(snapshot.model.labelVersion)&&scopeMd.includes(snapshot.model.labelVersion));
  for(const value of ['数据来源','样本去重','事件关联','情感模型','模型局限','情绪口径','主题口径','外部证据']){
    assert(scopeHtml.includes(`<strong>${value}：</strong>`));
    assert(scopeMd.includes(`- **${value}：**`));
  }
  assert(briefFilename(event).endsWith('舆情事件简报'));
  assert(!/[<>:"/\\|?*]/.test(briefFilename(event)));
}
const original=snapshot.events[0];
const test={...original,description:'<script>alert(1)</script>',metrics:[{...original.metrics[0],url:'javascript:alert(2)'}]};
const html=buildBriefHtml(test,snapshot);
assert(!html.includes('<script>')&&!html.includes('href="javascript:'));
assert(html.includes('&lt;script&gt;'));
console.log(`PASS: ${snapshot.events.length} self-contained HTML and structured Markdown reports; fact/metric counts match; safe text and source links.`);
