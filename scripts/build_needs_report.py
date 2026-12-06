"""Create the needs HTML report using the established page style and 400 reviewed rows."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'annotation'/'need_sentences_400_confirmed.csv'
DOCS=ROOT/'dataset'/'processed'/'documents.csv'
OUT=ROOT/'modules'/'needs'/'output'
ASSETS=OUT/'assets'
with DATA.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
with DOCS.open(encoding='utf-8-sig',newline='') as f:docs={r['doc_id']:r for r in csv.DictReader(f)}
assert len(rows)==400 and len({r['sentence_id'] for r in rows})==400
items=[]
for r in rows:
    d=docs[r['doc_id']]
    assert r['brand_primary']==d['brand_primary'] and r['need_sentence'] in r['text']
    items.append({'id':r['sentence_id'],'doc':r['doc_id'],'brand':r['brand_primary'],
                  'month':d['month'],'topic':r['topic_label_gold'],'type':r['need_type_gold'],
                  'sentence':r['need_sentence']})
style=(ASSETS/'needs_report_style.css').read_text(encoding='utf-8')
style+='''
body{padding:0;background:var(--page)}
#hero{padding:52px clamp(20px,5vw,64px) 46px}
.nav{position:sticky;top:0;z-index:10;border-bottom:1px solid var(--line);background:var(--surface);overflow-x:auto}
.nav-inner{max-width:1130px;margin:auto;display:flex;align-items:center;gap:24px;padding:0 18px;white-space:nowrap}
.nav a{text-decoration:none;color:var(--muted);font-size:12px;padding:14px 0}.nav a:hover{color:var(--accent)}
.nav .cap{font-family:'Noto Serif SC',serif;font-size:12px;color:var(--accent);font-weight:600;margin-right:auto}
.section{padding:54px max(18px,calc((100vw - 1130px)/2)) 56px;max-width:none;scroll-margin-top:48px}
.brand-switch{display:flex;flex-wrap:wrap;gap:8px;margin-top:28px}
.brand-switch button{border:1px solid rgba(175,225,188,.34);background:rgba(255,255,255,.06);color:#d6eadb;
  border-radius:999px;font:inherit;font-size:12px;padding:6px 15px;cursor:pointer}
.brand-switch button.active,.brand-switch button:hover{background:#8bd9a5;color:#173f2c;border-color:#8bd9a5}
.panel{background:var(--card);border:1px solid var(--line);padding:24px;border-radius:5px;min-width:0}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:18px}.wide{grid-column:1/-1}
.panel-title{font-family:'Noto Serif SC',serif;font-weight:600;font-size:16px;margin-bottom:16px}
.rowbar{display:grid;grid-template-columns:minmax(88px,130px) 1fr 56px;gap:12px;align-items:center;margin:12px 0;font-size:12px}
.rowbar .value{text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)}
.rail{height:9px;border-radius:999px;background:var(--mint);overflow:hidden}
.rail i{display:block;height:100%;background:linear-gradient(90deg,#1e6749,#6eba84);border-radius:999px}
.chart-svg{display:block;width:100%;height:auto;overflow:visible}
.chart-svg text{font:11px 'Noto Sans SC',sans-serif;fill:var(--muted)}
.chart-svg .axis{stroke:var(--line)}.chart-svg .dot{fill:#1e6749;fill-opacity:.7;stroke:#fff;stroke-width:2}
.legend{display:flex;gap:15px;flex-wrap:wrap;font-size:11px;color:var(--muted);margin-top:12px}
.legend span::before{content:'●';color:var(--accent);margin-right:5px}
.table-scroll{overflow:auto}.hm-t{min-width:680px;width:100%}.hm-t td{border-bottom:1px solid var(--line);padding:8px 6px;text-align:center}
.hm-t td:first-child{text-align:left;font-weight:500}.hm-t td span{display:block;border-radius:3px;padding:5px}
.quotes{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.quote{border-left:2px solid var(--accent);padding:10px 16px;background:var(--surface);min-width:0}
.quote p{font-size:12px;line-height:1.8;overflow-wrap:anywhere}.quote small{font-size:10px;color:var(--muted)}
.method{font-size:12px;line-height:2;color:var(--muted)}.method p+p{margin-top:8px}
#empty{display:none;padding:14px;background:var(--gold-bg);color:var(--muted);margin-top:16px}
@media(max-width:690px){.cols,.quotes{grid-template-columns:1fr}.wide{grid-column:auto}
 .nav-inner{gap:15px}.section{padding:40px 18px}.rowbar{grid-template-columns:85px 1fr 44px;gap:6px}}
'''
html=r'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>消费者需求洞察 · 五品牌</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@300;400;600;700&family=Noto+Sans+SC:wght@300;400;500&display=swap">
<style>__STYLE__</style></head><body>
<header id="hero"><div class="hero-inner"><div class="hero-tag">Module 03 · 消费者需求洞察</div>
<h1>奶茶消费者<em>需求洞察</em></h1>
<p class="hero-sub">从已确认的原句出发，比较五个品牌的需求类型、主题、机会与月度变化。选择品牌即可查看对应证据。</p>
<div class="hero-stats"><div class="hero-stat"><b id="stat-sentences">400</b><span>需求句</span></div>
<div class="hero-stat"><b id="stat-docs">391</b><span>来源文档</span></div>
<div class="hero-stat"><b id="stat-topics">26</b><span>需求主题</span></div>
<div class="hero-stat"><b id="stat-brands">5</b><span>品牌覆盖</span></div></div>
<div class="brand-switch" id="brandSwitch" aria-label="筛选品牌"></div></div></header>
<nav class="nav"><div class="nav-inner"><span class="cap">需求洞察 / 03</span>
<a href="#types">01 需求类型</a><a href="#topics">02 主题分布</a>
<a href="#opportunity">03 机会与品牌</a><a href="#trend">04 时间与证据</a></div></nav>
<div class="section" id="types"><p class="sec-label">01 · Need Types</p><h2 class="sec-title">先看消费者遇到了什么</h2>
<p class="sec-desc">痛点、未满足、期望和建议均来自这批已确认的需求句；切换品牌后统计同步更新。</p>
<div id="empty">当前品牌没有可展示的需求句。</div><div class="cols"><div class="panel"><h3 class="panel-title">需求类型分布</h3><div id="typesChart"></div></div>
<div class="panel"><h3 class="panel-title">本次样本的发现</h3><div id="takeaways" class="finding-row"></div></div></div></div>
<hr class="div"><div class="section" id="topics"><p class="sec-label">02 · Demand Topics</p>
<h2 class="sec-title">哪些需求反复出现</h2>
<p class="sec-desc">同一文档对同一主题只计一次；主题可同时出现在一篇文档中，因此各主题占比不要求相加为 100%。</p>
<div class="cols"><div class="panel wide"><h3 class="panel-title">高频主题 · 命中文档数</h3><div id="topicChart"></div></div></div></div>
<hr class="div"><div class="section" id="opportunity"><p class="sec-label">03 · Opportunity</p>
<h2 class="sec-title">需求频次 × 不满程度</h2>
<p class="sec-desc">频次和不满只用于当前标注样本的相对排序；每个圆点代表一个需求主题，悬停可看数值。</p>
<div class="cols"><div class="panel"><h3 class="panel-title">需求机会分布</h3><div id="opportunityChart"></div><div class="legend"><span>圆越大，命中的文档越多</span></div></div>
<div class="panel"><h3 class="panel-title">前五个值得跟进的主题</h3><div id="opportunityList"></div></div>
<div class="panel wide"><h3 class="panel-title">五品牌主题对照 · 命中文档数</h3><div class="table-scroll" id="heatmap"></div></div></div></div>
<hr class="div"><div class="section" id="trend"><p class="sec-label">04 · Evidence & Time</p>
<h2 class="sec-title">变化与原句</h2><p class="sec-desc">月度趋势按已标注文档统计。下方保留原句及来源 ID，便于回查。</p>
<div class="cols"><div class="panel wide"><h3 class="panel-title">高频主题月度变化</h3><div id="trendChart"></div><div class="legend" id="trendLegend"></div></div>
<div class="panel wide"><h3 class="panel-title">代表性原句</h3><div class="quotes" id="evidence"></div></div>
<div class="panel wide"><h3 class="panel-title">可继续验证的改款方向</h3><div id="ideas" class="finding-row"></div></div>
<div class="panel wide method"><h3 class="panel-title">统计口径</h3>
<p>数据来自 400 条已确认需求句，涉及 391 篇来源文档。同文档同主题同类型的两句在看板标准表合并，原始标注仍保留 400 条。</p>
<p>机会分 = 主题命中文档数 / 样本内主题最大文档数 ×（1 + 痛点或未满足句占比）。此分数仅帮助确定本批样本的跟进顺序。</p>
<p>这些句子按候选线索选取，不能外推到全部评论；没有独立的无需求样本，因此不报告需求识别准确率或 F1。少数评论未直接写出品牌，品牌依据原始文档字段。</p>
</div></div></div>
<script>
'use strict';
const ROWS=__DATA__;
const BRANDS=['喜茶','蜜雪冰城','霸王茶姬','茉莉奶白','一点点'];
const TYPES=['痛点','未满足','期望','建议'];
const COLORS=['#1e6749','#4aa374','#a07828','#89bb98','#7196ac'];
let selected='全部品牌';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>Number(n).toLocaleString('zh-CN');
const uniqueDocs=rs=>new Set(rs.map(r=>r.doc)).size;
function topicStats(rs){
 const map=new Map();for(const r of rs){if(!map.has(r.topic))map.set(r.topic,{name:r.topic,docs:new Set(),types:[]});
  const a=map.get(r.topic);a.docs.add(r.doc);a.types.push(r.type)}
 return [...map.values()].map(a=>({topic:a.name,docs:a.docs.size,
  dissatisfaction:a.types.filter(t=>t==='痛点'||t==='未满足').length/a.types.length}))
  .sort((a,b)=>b.docs-a.docs||a.topic.localeCompare(b.topic,'zh-CN'));
}
function bar(label,value,max){return `<div class="rowbar"><span>${esc(label)}</span><div class="rail"><i style="width:${Math.max(2,value/Math.max(1,max)*100)}%"></i></div><span class="value">${fmt(value)}</span></div>`}
function getRows(){return selected==='全部品牌'?ROWS:ROWS.filter(r=>r.brand===selected)}
function render(){
 const data=getRows(),stats=topicStats(data),max=stats[0]?.docs||1;
 $('empty').style.display=data.length?'none':'block';
 $('stat-sentences').textContent=fmt(data.length);$('stat-docs').textContent=fmt(uniqueDocs(data));
 $('stat-topics').textContent=fmt(stats.length);$('stat-brands').textContent=fmt(new Set(data.map(r=>r.brand)).size);
 const typeCounts=Object.fromEntries(TYPES.map(t=>[t,data.filter(r=>r.type===t).length]));
 $('typesChart').innerHTML=TYPES.map(t=>bar(t,typeCounts[t],Math.max(1,...Object.values(typeCounts)))).join('');
 const top=stats[0],pain=data.filter(r=>r.type==='痛点'||r.type==='未满足').length;
 const info=[{v:fmt(uniqueDocs(data)),h:'有需求的文档',b:'一篇来源文档可提出多个需求'},
  {v:data.length?Math.round(pain/data.length*100)+'%':'0%',h:'痛点与未满足占比',b:'按本批需求句计数'},
  {v:top?esc(top.topic):'—',h:'最常见主题',b:top?`${top.docs} 篇来源文档命中`:'暂无主题'}];
 $('takeaways').innerHTML=info.map(x=>`<div class="finding"><div class="finding-n">${x.v}</div><div class="finding-h">${x.h}</div><div class="finding-b">${x.b}</div></div>`).join('');
 $('topicChart').innerHTML=stats.slice(0,11).map(x=>bar(x.topic,x.docs,max)).join('')||'<p>暂无主题数据</p>';
 renderOpportunity(stats,max);renderHeatmap(stats);renderTrend(data,stats);renderEvidence(data,stats);renderIdeas(data,stats);
}
function renderOpportunity(stats,max){
 const active=stats.slice(0,14),w=560,h=280,left=44,bottom=238;
 const plot=['<svg class="chart-svg" viewBox="0 0 560 280" role="img" aria-label="各主题频次与不满比例散点图">',
  `<line class="axis" x1="${left}" y1="${bottom}" x2="540" y2="${bottom}"/><line class="axis" x1="${left}" y1="20" x2="${left}" y2="${bottom}"/>`,
  '<text x="246" y="270">主题频次（相对最大主题）</text><text x="8" y="17">不满比例</text>'];
 for(const t of active){let x=left+36+(t.docs/max)*440,y=bottom-t.dissatisfaction*195,r=5+Math.sqrt(t.docs/max)*12;
  plot.push(`<circle class="dot" cx="${x}" cy="${y}" r="${r}"><title>${esc(t.topic)}：${t.docs} 篇文档，不满 ${Math.round(t.dissatisfaction*100)}%</title></circle>`)}
 $('opportunityChart').innerHTML=plot.join('')+'</svg>';
 const scored=stats.map(t=>({...t,score:(t.docs/max)*(1+t.dissatisfaction)})).sort((a,b)=>b.score-a.score);
 $('opportunityList').innerHTML=scored.slice(0,5).map(t=>bar(t.topic,t.score.toFixed(2),scored[0]?.score||1)).join('');
}
function renderHeatmap(stats){
 const top=stats.slice(0,8),mx=Math.max(1,...top.flatMap(t=>BRANDS.map(b=>uniqueDocs(ROWS.filter(r=>r.brand===b&&r.topic===t.topic)))));
 let html='<table class="hm-t"><thead><tr><th class="lbl">主题</th>'+BRANDS.map(b=>`<th>${esc(b)}</th>`).join('')+'</tr></thead><tbody>';
 for(const t of top){html+=`<tr><td>${esc(t.topic)}</td>`;
  for(const b of BRANDS){let n=uniqueDocs(ROWS.filter(r=>r.brand===b&&r.topic===t.topic)),alpha=.07+n/mx*.65;
    html+=`<td><span style="background:rgba(30,103,73,${alpha.toFixed(2)});color:${n/mx>.55?'#fff':'var(--ink)'}">${n||'·'}</span></td>`}
  html+='</tr>'}
 $('heatmap').innerHTML=html+'</tbody></table>';
}
function renderTrend(data,stats){
 const months=[...new Set(data.map(r=>r.month).filter(m=>/^\d{4}-\d{2}$/.test(m)))].sort();
 const latest=months.slice(-12),chosen=stats.slice(0,3),top=Math.max(1,...chosen.flatMap(t=>latest.map(m=>uniqueDocs(data.filter(r=>r.topic===t.topic&&r.month===m)))));
 let s='<svg class="chart-svg" viewBox="0 0 760 235" role="img" aria-label="前三主题月度文档趋势"><line class="axis" x1="42" y1="190" x2="735" y2="190"/>';
 chosen.forEach((t,i)=>{let points=latest.map((m,j)=>{let x=44+j*690/Math.max(1,latest.length-1),n=uniqueDocs(data.filter(r=>r.topic===t.topic&&r.month===m));return [x,190-n/top*155,n,m]});
  s+=`<polyline points="${points.map(p=>p[0]+','+p[1]).join(' ')}" fill="none" stroke="${COLORS[i]}" stroke-width="2.6"/>`;
  s+=points.map(p=>`<circle cx="${p[0]}" cy="${p[1]}" r="3.8" fill="${COLORS[i]}"><title>${esc(t.topic)} · ${p[3]}：${p[2]} 篇</title></circle>`).join('')});
 latest.forEach((m,i)=>{if(i%Math.max(1,Math.ceil(latest.length/6))===0||i===latest.length-1)s+=`<text x="${44+i*690/Math.max(1,latest.length-1)}" y="215" text-anchor="middle">${esc(m)}</text>`});
 $('trendChart').innerHTML=s+'</svg>';$('trendLegend').innerHTML=chosen.map((t,i)=>`<span style="--accent:${COLORS[i]}">${esc(t.topic)}</span>`).join('');
}
function renderEvidence(data,stats){
 const found=[],used=new Set();for(const t of stats.slice(0,8)){
  let row=data.find(r=>r.topic===t.topic&&!used.has(r.doc)&&r.sentence.length>=5);
  if(row){found.push(row);used.add(row.doc)}if(found.length===6)break}
 $('evidence').innerHTML=found.map(r=>`<article class="quote"><p>“${esc(r.sentence)}”</p><small>${esc(r.brand)} · ${esc(r.topic)} / ${esc(r.type)} · ${esc(r.doc)}</small></article>`).join('')||'<p>暂无原句</p>';
}
function renderIdeas(data,stats){
 const plans=[['减少甜度','提供更灵活的低甜度选项，标清甜感'],
              ['回归旧品','核对高呼声旧款，评估限时回归'],
              ['口味改进','针对口味反馈复核配方与制作一致性']];
 const available=plans.filter(([topic])=>stats.some(t=>t.topic===topic));
 $('ideas').innerHTML=available.map(([topic,text])=>{
   const count=uniqueDocs(data.filter(r=>r.topic===topic));
   return `<article class="finding"><div class="finding-n">${count}</div><div class="finding-h">${esc(text)}</div><div class="finding-b">${esc(topic)} · 本批命中文档数，仅作进一步调研方向</div></article>`
 }).join('')||'<p>当前品牌无匹配的改款主题。</p>';
}
function init(){
 $('brandSwitch').innerHTML=['全部品牌',...BRANDS].map(b=>`<button type="button" data-brand="${esc(b)}" class="${b===selected?'active':''}">${esc(b)}</button>`).join('');
 $('brandSwitch').addEventListener('click',e=>{const b=e.target.closest('button[data-brand]');if(!b)return;
  selected=b.dataset.brand;$('brandSwitch').querySelectorAll('button').forEach(x=>x.classList.toggle('active',x.dataset.brand===selected));render()});
 render();
}
init();
</script></body></html>
'''
# Escape every potential script-terminating character in user-authored excerpts.
payload=json.dumps(items,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
html=html.replace('__STYLE__',style).replace('__DATA__',payload)
assert '基于五大品牌 600' not in html and 'AI辅助' not in html and '<script>' in html
(ASSETS/'需求洞察报告.html').write_text(html,encoding='utf-8')
(OUT/'artifacts.json').write_text(json.dumps({'module':'needs','owner':'D','updated_at':'2026-12-04',
    'items':[{'title':'消费者需求洞察报告','type':'html','file':'assets/需求洞察报告.html','caption':'与其他单页一致的深绿编辑式风格，数据来自400条确认需求句','height':4000},
             {'title':'统计口径与结果','type':'markdown','file':'assets/数据口径与结果.md','caption':'字段、计算方法与结果限制'}]},ensure_ascii=False,indent=2),encoding='utf-8')
print('report',ASSETS/'需求洞察报告.html','bytes',len(html.encode('utf-8')),'rows',len(items))
