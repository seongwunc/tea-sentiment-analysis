type Sent = 'neg' | 'neu' | 'pos';
type BriefMetric = { date:string; category:string; name:string; value:string; scope:string; status:string; publisher:string; sourceTitle:string; url:string; limitation:string; verifiedOn:string };
export type BriefEvent = {
 id:string; brand:string; title:string; type:string; anchor:string; start:string; end:string; description:string; status:string; timeline:string[][]; metrics:BriefMetric[]; gap:string; action:string; note:string;
 notes:number; comments:number; sentiment:Partial<Record<Sent,number>>; topics:{name:string;count:number}[];
 days:{date:string;offset:number;notes:number|null;comments:number|null}[];
 direct:number; context:number; lowConfidence:number; trainingOverlap:number; sourceCounts:Record<string,number>; deduplicatedCount:number; excluded:Record<string,number>;
};
export type BriefSnapshot = {asOf:string; model:{name:string;labelCount:number;labelVersion:string;threshold:number}};
const num=(n:number|undefined)=>Number(n??0).toLocaleString('zh-CN');
const ratio=(n:number|undefined,total:number)=>total?((n??0)/total*100).toFixed(1)+'%':'—';
const esc=(s:unknown)=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]!));
const safeUrl=(u:string)=>{try{const x=new URL(u);return ['http:','https:'].includes(x.protocol)?x.href:''}catch{return ''}};
const link=(u:string,label:string)=>safeUrl(u)?`<a href="${esc(safeUrl(u))}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`:esc(label);
const md=(s:unknown)=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/[\\*`_[\]|]/g,'\\$&').replace(/\r?\n/g,' ');
const mdLink=(u:string,label:string)=>safeUrl(u)?`[${md(label)}](<${safeUrl(u).replace(/>/g,'%3E')}>)`:md(label);
const sentimentKeys:Sent[]=['neg','neu','pos'];
const sentimentLabels:Record<Sent,string>={neg:'负面',neu:'中性',pos:'正面'};
const sentimentColor:Record<Sent,string>={neg:'#b4534a',neu:'#a7b2a9',pos:'#34724f'};
const layoutCSS=`
:root{color-scheme:light;font-family:"Microsoft YaHei","PingFang SC","Noto Sans SC",system-ui,sans-serif;color:#233b30;background:#edf1eb}
*{box-sizing:border-box}body{margin:0;padding:24px;line-height:1.65;font-size:14px;font-variant-numeric:tabular-nums}
.ebr{max-width:900px;margin:auto;background:white;border:1px solid #dae3d9;border-radius:12px;overflow:hidden;box-shadow:0 10px 36px #17392a10}
.ebr-header{padding:32px 36px;background:#173f31;color:white;border-top:5px solid #b8cdb4}
.ebr-kicker{font-size:12px;color:#d3e3d7;letter-spacing:1px;margin:0 0 9px}.ebr h1{font-size:30px;line-height:1.32;margin:0 0 12px;overflow-wrap:anywhere}
.ebr-meta{display:flex;flex-wrap:wrap;gap:6px 15px;font-size:12px;color:#dce8de}.ebr-badge{display:inline-block;color:#1a4635;background:#dce9d8;border-radius:4px;padding:2px 7px;font-weight:600}
.ebr-content{padding:26px 34px 34px}.ebr h2{font-size:19px;line-height:1.4;color:#173f31;margin:0 0 14px;padding-bottom:8px;border-bottom:1px solid #dbe4da}
.ebr-section{margin-bottom:26px}.ebr-section:last-child{margin-bottom:0}.ebr p{margin:0 0 10px;overflow-wrap:anywhere}.ebr-muted{font-size:12px;color:#57685d}
.ebr-scope-list{margin:0;padding-left:19px;color:#57685d;font-size:12px;line-height:1.7;list-style-type:disc}.ebr-scope-list li{padding-left:3px;margin:0 0 7px;overflow-wrap:anywhere;break-inside:avoid}.ebr-scope-list li:last-child{margin-bottom:0}.ebr-scope-list li::marker{color:#477258}.ebr-scope-list strong{color:#294d3a;font-weight:700}
.ebr-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px;margin-top:16px}
.ebr-kpi{background:#f2f5ef;border:1px solid #e0e7dd;border-radius:7px;padding:13px 12px;min-width:0}.ebr-kpi small{display:block;color:#5c6d61;font-size:12px}.ebr-kpi b{display:block;color:#174731;font-size:25px;line-height:1.3;margin:4px 0;overflow-wrap:anywhere}
.ebr-note{font-size:12px;line-height:1.55;color:#53645a;margin-top:10px!important}
.ebr-timeline{list-style:none;margin:0;padding:0 0 0 19px;position:relative}.ebr-timeline:before{content:"";position:absolute;top:4px;bottom:1px;left:5px;width:2px;background:#c1d2c3}
.ebr-timeline li{position:relative;padding:0 0 13px 5px;break-inside:avoid}.ebr-timeline li:last-child{padding-bottom:0}.ebr-timeline li:before{content:"";position:absolute;width:10px;height:10px;background:#58816a;border-radius:50%;left:-18px;top:7px;border:2px solid white;box-shadow:0 0 0 1px #b6cbb8}
.ebr-timeline time{font-size:12px;font-weight:700;color:#356149}.ebr-timeline h3{font-size:14px;margin:3px 0 5px}.ebr-timeline .ebr-muted{margin-bottom:0}
.ebr-fact{background:#f6f8f4;border-radius:6px;border:1px solid #e0e7dc;padding:11px 14px;margin-top:6px}.ebr a{color:#225c43;text-underline-offset:3px;overflow-wrap:anywhere}
.ebr-evidence{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.ebr-metric{padding:12px;border:1px solid #dbe4d9;border-radius:7px;break-inside:avoid;min-width:0}.ebr-metric h3{font-size:13px;margin:0 0 3px;color:#415348}.ebr-metric-value{display:block;color:#174731;font-size:19px;font-weight:700;margin:3px 0;overflow-wrap:anywhere}.ebr-metric .ebr-muted{margin:4px 0}
.ebr-two{display:grid;grid-template-columns:1.2fr 1fr;gap:14px}.ebr-panel{min-width:0;border:1px solid #dbe4d9;border-radius:7px;padding:13px}.ebr-panel h3{font-size:14px;margin:0 0 10px;color:#294d3a}
.ebr-bar{display:grid;grid-template-columns:minmax(92px,1.1fr) minmax(30px,1fr) auto;gap:8px;align-items:center;margin:8px 0;font-size:12px}.ebr-track{height:9px;background:#e5ede2;border-radius:5px;overflow:hidden}.ebr-track span{display:block;height:100%;background:#4d795d;border-radius:5px}.ebr-bar strong{text-align:right;white-space:nowrap;font-size:12px}.ebr-sent-stack{display:flex;height:12px;border-radius:6px;overflow:hidden;background:#e6ede4;margin:11px 0 14px}.ebr-sent-row{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px;margin:6px 0}.ebr-sent-row i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}.ebr-sent-row strong{color:#244c36}
.ebr-action{background:#eef4ec;border-left:4px solid #366c4e;padding:14px 15px;border-radius:4px;break-inside:avoid}.ebr-action p:last-child{margin:0}.ebr-footer{padding:14px 34px;border-top:1px solid #dbe4da;color:#637469;font-size:11px}
@media(max-width:640px){body{padding:9px;font-size:13px}.ebr-header{padding:24px 17px}.ebr h1{font-size:23px}.ebr-content{padding:20px 15px}.ebr-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.ebr-kpi b{font-size:22px}.ebr-evidence,.ebr-two{grid-template-columns:1fr}.ebr-footer{padding:13px 15px}}
@media print{@page{size:A4;margin:12mm}html,body{background:white;margin:0;padding:0}.ebr{max-width:none;border:0;box-shadow:none;border-radius:0}.ebr-header{print-color-adjust:exact;-webkit-print-color-adjust:exact;padding:16px 18px}.ebr h1{font-size:23px}.ebr-content{padding:16px 0}.ebr-footer{padding:12px 0}.ebr-kpi,.ebr-fact,.ebr-metric,.ebr-panel,.ebr-action,.ebr-sent-stack,.ebr-track{print-color-adjust:exact;-webkit-print-color-adjust:exact}.ebr h2,.ebr h3{break-after:avoid}.ebr-kpi,.ebr-metric,.ebr-timeline li,.ebr-panel,.ebr-action{break-inside:avoid}}
`;
export function briefFilename(e:BriefEvent){return `${e.brand}_${e.title}_舆情事件简报`.replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').slice(0,100)}
function summary(e:BriefEvent){
 const observed=e.days.filter(d=>d.comments!==null||d.notes!==null);
 const comments=e.days.filter(d=>(d.comments??0)>0);
 const peak=[...comments].sort((a,b)=>(b.comments??0)-(a.comments??0))[0];
 const recent=comments.at(-1);
 const topics=[...e.topics].sort((a,b)=>b.count-a.count);
 return {observed,comments,peak,recent,topics};
}
function reportKpis(e:BriefEvent){
 const {peak}=summary(e);
 return [{label:'相关笔记',value:num(e.notes)+' 篇',note:'去重样本'},{label:'有效评论',value:num(e.comments)+' 条',note:'按发表日期统计'},{label:'负面文本比例',value:ratio(e.sentiment.neg,e.comments),note:'模型预测，非品牌立场'},{label:'单日评论峰值',value:peak?num(peak.comments??0)+' 条':'—',note:peak?.date??'暂无评论样本'}];
}
function trend(e:BriefEvent){
 const {observed,comments,peak,recent}=summary(e);
 if(!observed.length)return '当前观察窗口内暂无有效笔记或评论样本。';
 return `有样本日期为 ${observed[0].date} 至 ${observed.at(-1)!.date}（${observed.length} 个有样本日期）；${comments.length} 个日期有评论。${peak?`评论样本峰值为 ${peak.date} 的 ${num(peak.comments??0)} 条；`:''}${recent?`最晚评论样本日期为 ${recent.date}。`:''} 最晚样本日期不代表舆情结束，缺采日不能视作零讨论。`;
}
function topicBars(e:BriefEvent){return summary(e).topics.map(t=>`<div class="ebr-bar"><span>${esc(t.name)}</span><div class="ebr-track"><span style="width:${e.comments?Math.min(100,t.count/e.comments*100):0}%"></span></div><strong>${num(t.count)} 条</strong></div>`).join('')}
function facts(e:BriefEvent){
 const dates=[...new Set(e.timeline.map(n=>n[0]))].sort();
 return dates.map(date=>`<li><time>${esc(date)}${date===e.anchor?' · 参考日':''}</time>${e.timeline.filter(n=>n[0]===date).map(n=>`<div class="ebr-fact"><div class="ebr-muted">${esc(n[2])}</div><h3>${esc(n[1])}</h3><p>${esc(n[3])}</p><p class="ebr-muted">${esc(n[6])} · ${link(n[5],n[4])}</p></div>`).join('')}</li>`).join('');
}
function dataScope(e:BriefEvent,s:BriefSnapshot){
 return [
  {label:'数据来源',text:Object.entries(e.sourceCounts).map(([k,v])=>k+' '+num(v)+' 条').join('、')+'。'},
  {label:'样本去重',text:`跨来源去重 ${num(e.deduplicatedCount)} 条。`},
  {label:'事件关联',text:`直接关联 ${num(e.direct)} 条，上下文关联 ${num(e.context)} 条。`},
  {label:'情感模型',text:`${s.model.name}；训练标签 ${num(s.model.labelCount)} 条；版本 ${s.model.labelVersion}。`},
  {label:'模型局限',text:`低置信度 ${num(e.lowConfidence)} 条，训练标签重合 ${num(e.trainingOverlap)} 条；事件域准确率未单独验证。`},
  {label:'情绪口径',text:'情绪为文本预测，不等于品牌态度。'},
  {label:'主题口径',text:'主题采用多标签规则匹配。'},
  {label:'外部证据',text:'外部证据不与小红书声量合并，也不推断未公开的营收损失或因果效应。'},
  ...(e.note.trim()?[{label:'事件说明',text:e.note}]:[]),
 ];
}
export function buildBriefHtml(e:BriefEvent,s:BriefSnapshot){
 const kpis=reportKpis(e), title=e.brand+'｜'+e.title;
 const metricCards=e.metrics.map(m=>`<article class="ebr-metric"><div class="ebr-muted">${esc(m.category)} · ${esc(m.date)}</div><h3>${esc(m.name)}</h3><span class="ebr-metric-value">${esc(m.value)}</span><p class="ebr-muted">${esc(m.scope)} · ${esc(m.status)}</p><p>${esc(m.limitation)}</p><p class="ebr-muted">${link(m.url,m.publisher+'｜'+m.sourceTitle)} · 核验 ${esc(m.verifiedOn)}</p></article>`).join('');
 return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>${esc(title)}｜舆情事件简报</title><style>${layoutCSS}</style></head><body><main class="ebr"><header class="ebr-header"><p class="ebr-kicker">新茶饮品牌 · 舆情事件简报</p><h1>${esc(title)}</h1><div class="ebr-meta"><span class="ebr-badge">${esc(e.type)}</span><span>参考日 ${esc(e.anchor)}</span><span>观察窗口 ${esc(e.start)} 至 ${esc(e.end)}</span><span>数据截至 ${esc(s.asOf)}</span></div></header><div class="ebr-content">
 <section class="ebr-section"><h2>事件概况</h2><p>${esc(e.description)}</p><div class="ebr-grid">${kpis.map(k=>`<div class="ebr-kpi"><small>${esc(k.label)}</small><b>${esc(k.value)}</b><small>${esc(k.note)}</small></div>`).join('')}</div><p class="ebr-note">${esc(trend(e))}</p></section>
 <section class="ebr-section"><h2>事件时间轴</h2>${e.timeline.length?`<ol class="ebr-timeline">${facts(e)}</ol>`:'<p class="ebr-muted">暂无事实节点。</p>'}</section>
 <section class="ebr-section"><h2>经营影响与外部证据</h2>${e.metrics.length?`<div class="ebr-evidence">${metricCards}</div>`:'<p class="ebr-muted">暂无可核验的外部指标。</p>'}<p class="ebr-note">${esc(e.gap)}</p></section>
 <section class="ebr-section"><h2>公众舆情分析</h2><div class="ebr-two"><div class="ebr-panel"><h3>公众讨论焦点</h3>${topicBars(e)||'<p class="ebr-muted">暂无主题统计。</p>'}<p class="ebr-note">按有效评论数计，同一评论可命中多个主题。</p></div><div class="ebr-panel"><h3>文本情绪分布</h3><div class="ebr-sent-stack">${sentimentKeys.map(k=>`<span style="width:${e.comments?(e.sentiment[k]??0)/e.comments*100:0}%;background:${sentimentColor[k]}"></span>`).join('')}</div>${sentimentKeys.map(k=>`<div class="ebr-sent-row"><span><i style="background:${sentimentColor[k]}"></i>${sentimentLabels[k]}</span><strong>${ratio(e.sentiment[k],e.comments)} · ${num(e.sentiment[k])} 条</strong></div>`).join('')}<p class="ebr-note">情绪预测不直接等同于对品牌的态度。</p></div></div></section>
 <section class="ebr-section"><h2>复盘建议</h2><div class="ebr-action"><p>${esc(e.action||'暂无复盘建议。')}</p></div></section>
 <section class="ebr-section"><h2>数据来源与口径</h2><ul class="ebr-scope-list">${dataScope(e,s).map(item=>`<li><strong>${esc(item.label)}：</strong>${esc(item.text)}</li>`).join('')}</ul></section></div><footer class="ebr-footer">基于系统事件快照自动生成 · 数据截至 ${esc(s.asOf)} · ${esc(e.status)}</footer></main></body></html>`;
}
export function buildBriefMarkdown(e:BriefEvent,s:BriefSnapshot){
 const kpis=reportKpis(e), lines=[
 `# ${md(e.brand)}｜${md(e.title)}`, '新茶饮品牌舆情事件简报',
 `> **事件类型：** ${md(e.type)}　 **参考日：** ${md(e.anchor)}  `, `> **观察窗口：** ${md(e.start)} 至 ${md(e.end)}　 **数据截至：** ${md(s.asOf)}`,
 '## 事件概况',md(e.description),'| 核心指标 | 数值 | 说明 |','| --- | ---: | --- |',...kpis.map(k=>`| ${md(k.label)} | ${md(k.value)} | ${md(k.note)} |`),md(trend(e)),
 '## 事件时间轴',...([...e.timeline].sort((a,b)=>a[0].localeCompare(b[0])).flatMap(n=>[`### ${md(n[0])} · ${md(n[1])}`,`**${md(n[2])}**　${md(n[3])}`,`来源：${mdLink(n[5],n[4])}；${md(n[6])}`])),
 '## 经营影响与外部证据',...e.metrics.flatMap(m=>[`### ${md(m.name)}`,`**${md(m.value)}** · ${md(m.date)} · ${md(m.category)}`,`适用范围：${md(m.scope)} · ${md(m.status)}。 ${md(m.limitation)}`,`来源：${mdLink(m.url,m.publisher+'｜'+m.sourceTitle)} · 核验 ${md(m.verifiedOn)}`]),md(e.gap),
 '## 公众舆情分析','### 公众讨论焦点','| 讨论焦点 | 命中评论数 | 占有效评论 |','| --- | ---: | ---: |',...summary(e).topics.map(t=>`| ${md(t.name)} | ${num(t.count)} | ${ratio(t.count,e.comments)} |`),'同一评论可命中多个主题。','### 文本情绪分布','| 情绪 | 评论数 | 占比 |','| --- | ---: | ---: |',...sentimentKeys.map(k=>`| ${sentimentLabels[k]} | ${num(e.sentiment[k])} | ${ratio(e.sentiment[k],e.comments)} |`),'## 复盘建议',md(e.action),'## 数据来源与口径',dataScope(e,s).map(item=>`- **${md(item.label)}：** ${md(item.text)}`).join('\n'),`---\n基于系统事件快照自动生成 · 数据截至 ${md(s.asOf)} · ${md(e.status)}`];
 // Keep consecutive table rows adjacent, with paragraph spacing around each table.
 return lines.map((l,i)=>l.startsWith('|')&&lines[i+1]?.startsWith('|')?l+'\n':l+'\n\n').join('');
}
