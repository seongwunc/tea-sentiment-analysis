// Scoped chart presentation only. The historical HTML, labels and evidence adapters remain intact.
export const NEEDS_CHARTS_CSS = `
:is(#types,#brands,#opportunity){position:relative;font-variant-numeric:tabular-nums}
:is(#types,#brands,#opportunity,#trend)>.sec-label{color:#2f6b4f;font:700 17px/1.6 system-ui,sans-serif;letter-spacing:.04em;display:flex;align-items:center;gap:12px;margin-bottom:12px}
:is(#types,#brands,#opportunity,#trend)>.sec-label:before{content:'';width:32px;height:3px;background:#2f6b4f;flex:none}
:is(#types,#brands,#opportunity)>.sec-desc{margin-bottom:22px;max-width:none}
:is(#types,#brands) .panel,#opportunity .chart-refine-panel{padding:20px}
:is(#types,#brands,#opportunity,#trend) .panel-title{font-size:20px;font-weight:700;color:#2f6b4f;line-height:1.6;margin-bottom:16px}
:is(#types,#brands,#opportunity) .chart-svg text{font:12px system-ui,sans-serif;fill:var(--muted)}
:is(#types,#brands,#opportunity) .chart-svg .direct-label{font-weight:600;fill:var(--ink)}
#typesChart .rowbar{margin:10px 0;min-height:28px}#types #takeaways{margin-top:0;gap:10px}#types #takeaways .finding{padding:13px 16px}#types #takeaways .finding-n{font:600 23px/1.2 system-ui,sans-serif}#types #takeaways .finding-h{font-size:13px}
#types .cols{align-items:start}#types #topicChart .rowbar{margin:9px 0}
.chart-scope-button,.heat-toggle button{border:1px solid var(--line);background:var(--surface);border-radius:5px;color:#2f6b4f;padding:7px 11px;font-size:12px;cursor:pointer}
.chart-scope-button{display:block;margin:0 0 14px auto}.heat-toggle{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px}.heat-toggle button[aria-pressed="true"]{background:#2f6b4f;color:#fff;border-color:#2f6b4f}
.chart-visible-note{font-size:12px;color:var(--muted);line-height:1.8;margin:10px 0}
#heatmap .hm-t{min-width:660px}#heatmap .hm-t th:first-child{width:22%;text-align:left}#heatmap .hm-t td:first-child{padding:7px 8px;text-align:left;font-size:12px}
#heatmap .heat-cell{width:100%;height:42px;border:1px solid var(--surface);border-radius:3px;font:500 12px system-ui,sans-serif;cursor:pointer}#heatmap .heat-cell[data-top="true"]{font-weight:750;box-shadow:inset 0 -2px #2f6b4f}
#heatmap .brand-head{border:0;background:none;font:600 12px system-ui,sans-serif;color:#2f6b4f;cursor:pointer;padding:8px 0}#heatmap button:focus-visible,.heat-toggle button:focus-visible{outline:2px solid #a07828;outline-offset:2px}
.heat-scale{display:flex;gap:12px;align-items:center;font-size:12px;color:var(--muted);margin:12px 0}.heat-scale i{width:20px;height:10px;display:inline-block;border-radius:2px}.heat-detail{font-size:13px;line-height:1.85;background:var(--mint);padding:12px 16px;margin:12px 0;border-radius:5px}.heat-detail:empty{display:none}
.chart-dialog{max-width:min(620px,calc(100vw - 32px));width:100%;max-height:80vh;overflow:auto;margin:auto;padding:24px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);font:14px/1.9 system-ui,sans-serif}.chart-dialog::backdrop{background:rgba(20,40,30,.35)}.chart-dialog h3{font-size:18px;margin:0 0 12px}.chart-dialog p{margin:10px 0}.chart-dialog button{float:right;background:var(--mint);border:1px solid var(--line);color:#2f6b4f;padding:5px 12px;border-radius:4px;cursor:pointer}
@media(max-width:700px){:is(#types,#brands) .panel,#opportunity .chart-refine-panel{padding:14px}#heatmap .hm-t{min-width:600px}}

/* D-only final business hierarchy */
#types .rowbar{cursor:pointer;border-radius:4px;padding:5px 0}#types .rowbar:hover{background:var(--mint)}#types .rowbar:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
#types .rowbar .value{font-variant-numeric:tabular-nums}.need-summary{display:flex;gap:24px;flex-wrap:wrap;margin:0 0 24px;padding:16px 0;border-bottom:1px solid var(--line)}.need-summary strong{font-size:25px;color:var(--accent);font-variant-numeric:tabular-nums}.need-summary span{font-size:13px;color:var(--muted)}
.need-actions{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.need-actions button,.topic-expand{background:var(--mint);border:1px solid var(--line);color:var(--accent);border-radius:5px;padding:8px 12px;font-size:13px;cursor:pointer}
#types .cols{grid-template-columns:minmax(0,1.45fr) minmax(0,1fr)}#typesChart .rowbar{margin:9px 0}.history-trend{grid-column:1/-1;border:1px solid var(--line);padding:16px;border-radius:8px;background:var(--surface)}.history-trend>summary{color:var(--accent);font-weight:600;cursor:pointer}.history-trend .panel{margin-top:16px}
.need-explorer-layout{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr);gap:22px;align-items:start}#needClues{max-height:530px;overflow:auto}#clueDetail{margin:0;padding:18px;border:1px solid var(--line);border-radius:7px;background:var(--surface);min-width:0}#clueDetail h4{font-size:21px;color:var(--accent);margin:0 0 12px}#clueDetail .clue-boundary{font-size:13px;padding:10px;border-left:3px solid #a07828;background:#f7f3e9}#clueDetail blockquote{font-size:14px;max-height:180px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.need-reader{margin:0 auto;bottom:auto;left:0;right:0;width:min(960px,calc(100vw - 32px));max-width:960px;max-height:86vh;padding:24px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);overflow:auto}.need-reader::backdrop{background:rgba(15,40,29,.4)}.need-reader .panel{padding:8px;border:0}.reader-close{float:right;padding:8px 13px;border:1px solid var(--line);border-radius:5px;background:var(--mint);color:var(--accent);cursor:pointer}.need-reader .business-controls{grid-template-columns:repeat(2,minmax(0,1fr))}.need-reader .business-controls input{min-width:0}.need-reader #evidence .quote>p{max-height:240px;overflow:auto}
@media(max-width:1000px){.need-explorer-layout,#types .cols{grid-template-columns:1fr}.need-reader .business-controls{grid-template-columns:1fr}#needClues{max-height:320px}}
`;
export const NEEDS_CHARTS_JS = String.raw`
(function(){
 const d=document,$=id=>d.getElementById(id),sections=['types','brands','opportunity'];
 // Historical aggregate ranking is redundant and unvalidated. Preserve its original source on disk.
 const legacyList=$('opportunityList');if(legacyList)legacyList.closest('.panel').remove();
 const pain=$('brandPain');if(pain){const retained=d.createElement('div');retained.id='brandPain';retained.hidden=true;pain.closest('.panel').replaceWith(retained);}
 const scatterPanel=$('opportunityChart').closest('.panel');scatterPanel.classList.add('wide','chart-refine-panel');scatterPanel.querySelector('.panel-title').textContent='主题频次与痛点标签 · 历史探索';
 const legend=scatterPanel.querySelector('.legend');legend.textContent='占比基于当前样本内的需求摘录计算，不代表市场整体消费者比例；纵轴为历史标签占比，无新版机会评分。';
 const overview=$('types'),brands=$('brands'),change=$('opportunity');
 ['01 需求概览','02 品牌差异','03 需求变化与机会'].forEach((t,i)=>$(sections[i]).querySelector('.sec-label').textContent=t);
 overview.querySelector('.sec-desc').textContent='选择报告内品牌，查看主要反馈、真实原句和可进一步验证的方向。';
 brands.querySelector('.sec-desc').textContent='横向比较五品牌；可切换品牌内占比与文档数，点击单元格查看明细。';
 change.querySelector('.sec-desc').textContent='结合历史样本变化与补充原句理解需求线索，不能据此判断市场需求增长。';
 const globalNote=d.querySelector('.business-note');globalNote.textContent='历史正式需求样本：400段原句 · 391篇来源文档 · 26类人工主题。本报告品牌按钮控制历史统计；顶部主品牌、竞品、日期和品类控制细分线索及其补充证据，两套筛选独立。';
 const info={
 types:{title:'需求概览 · 数据口径',text:['类型分布统计当前报告品牌范围内的历史摘录段数；四类原标签不变。同一文档可有多段摘录。','主题频次按同主题唯一来源文档ID去重；跨主题文档可重叠。400段历史摘录合并后形成399条标准记录，本图沿用原400段摘录，不与310段探索语料相加。','样本经候选线索筛选，不代表所有消费者或市场总体；原标签不等同每段都含明确改进请求。']},
 brands:{title:'品牌差异 · 数据口径',text:['每个单元格为同品牌、同正式主题的唯一来源文档数；分母为该品牌在历史400段范围内所有唯一需求来源文档数。','全表对照相同历史样本范围的五品牌；报告内单品牌按钮只改变优先显示的主题行，不把其他品牌分母变成零。顶部日期、品类条件不筛选本历史表。','品牌内占比＝主题命中文档数÷该品牌纳入文档数。同文档可含多个主题，占比不要求合计100%；不代表市场份额、投诉率或品牌质量。','下划线加粗标出各品牌在全部历史需求范围内占比最高的前三主题；同品牌分母相同，因此与文档数前三一致。点击品牌查看数量与占比，点击单元格查对应原句。']},
 opportunity:{title:'具体需求与历史变化 · 数据口径',text:['细分需求仅使用310段探索摘录中的明确成员；左侧方向依据已审阅原句ID配置，不按关键词自动归类，不替代26类正式主题。','原句代表当前筛选内的具体反馈。混杂组不能整体视为单一需求，主观体验不证明卫生、制作或医学因果。','历史趋势按主题和月份对来源文档ID去重；仅随报告内品牌按钮变化，不随顶部日期或品类筛选。2026年11月仅截至22日，样本分布受采样方式影响。','当前证据不足以验证满足度、行业空白或竞品产品短板；本页不提供正式机会评分。']}
 };
 const dialog=d.createElement('dialog');dialog.className='chart-dialog';dialog.innerHTML='<button type="button" aria-label="关闭数据口径">关闭</button><h3></h3><div></div>';d.body.appendChild(dialog);dialog.querySelector('button').onclick=()=>dialog.close();dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close();}});
 sections.forEach(id=>{const button=d.createElement('button');button.className='chart-scope-button';button.type='button';button.textContent='ⓘ 数据口径';button.onclick=()=>{dialog.querySelector('h3').textContent=info[id].title;dialog.querySelector('div').innerHTML=info[id].text.map(t=>'<p>'+esc(t)+'</p>').join('');dialog.showModal();};$(id).querySelector('.cols').before(button);});
 const palette=['#2f6b4f','#a07828','#617dad','#985f70','#597e7a','#9c743d','#766490','#4a768c'];
 const allTopics=topicStats(ROWS).map(t=>t.topic),color=topic=>palette[Math.max(0,allTopics.indexOf(topic))%palette.length];
 $('typesChart').closest('.panel').querySelector('.panel-title').textContent='需求类型分布 · 摘录段数';
 const topicPanel=$('topicChart').closest('.panel');topicPanel.querySelector('.panel-title').textContent='高频需求主题 · 来源文档数';
 $('heatmap').closest('.panel').querySelector('.panel-title').textContent='五品牌需求主题对照';
 let heatMode='share';
 const heatControls=d.createElement('div');heatControls.className='heat-toggle';heatControls.innerHTML='<button type="button" data-heat-mode="share" aria-pressed="true">品牌内占比</button><button type="button" data-heat-mode="count" aria-pressed="false">来源文档数</button>';$('heatmap').before(heatControls);
 const heatScale=d.createElement('div');heatScale.className='heat-scale';$('heatmap').after(heatScale);
 const heatDetail=d.createElement('div');heatDetail.className='heat-detail';heatDetail.setAttribute('aria-live','polite');heatScale.after(heatDetail);
 const brandDen=b=>uniqueDocs(ROWS.filter(r=>r.brand===b));
 const brandPainStats=b=>topicStats(ROWS.filter(r=>r.brand===b)).slice(0,3);
 function heatCaption(b){const top=brandPainStats(b);return esc(b)+' · 历史需求来源 '+brandDen(b)+' 篇；样本内占比前三主题：'+top.map(t=>esc(t.topic)+' '+t.docs+'篇（'+(100*t.docs/brandDen(b)).toFixed(1)+'%）').join('；')+'。';}
 renderHeatmap=function(stats){
  const topicSet=new Set(stats.slice(0,8).map(t=>t.topic));BRANDS.forEach(b=>brandPainStats(b).forEach(t=>topicSet.add(t.topic)));
  const topics=[...topicSet],cells=topics.flatMap(t=>BRANDS.map(b=>{const n=uniqueDocs(ROWS.filter(r=>r.brand===b&&r.topic===t)),den=brandDen(b);return {t,b,n,den,share:den?n/den:0};}));
  const max=Math.max(1e-9,...cells.map(c=>heatMode==='share'?c.share:c.n));
  $('heatmap').innerHTML='<table class="hm-t"><thead><tr><th>正式需求主题</th>'+BRANDS.map(b=>'<th><button type="button" class="brand-head" data-heat-brand="'+esc(b)+'" title="查看'+esc(b)+'需求前三主题">'+esc(b)+'<br><small>纳入 '+brandDen(b)+' 篇</small></button></th>').join('')+'</tr></thead><tbody>'+topics.map(t=>'<tr><td>'+esc(t)+'</td>'+BRANDS.map(b=>{const c=cells.find(c=>c.t===t&&c.b===b),v=heatMode==='share'?c.share:c.n,ratio=v/max,top=topicStats(ROWS.filter(r=>r.brand===b)).slice(0,3).some(x=>x.topic===t),label=c.n?(heatMode==='share'?(c.share*100).toFixed(1)+'%':c.n+''):'—',tip=t+' · '+b+'：命中 '+c.n+'篇 / 品牌纳入 '+c.den+'篇，品牌内占比 '+(c.share*100).toFixed(1)+'%'+(top?'；品牌内占比前三主题':'');return '<td><button type="button" class="heat-cell" data-brand="'+esc(b)+'" data-topic="'+esc(t)+'" data-count="'+c.n+'" data-den="'+c.den+'" data-share="'+c.share+'" data-value="'+v+'" data-top="'+top+'" style="background:'+(c.n?'rgba(47,107,79,'+(.08+.72*ratio).toFixed(3)+')':'#f3f4ef')+';color:'+(ratio>.65&&c.n?'#fff':'var(--ink)')+'" title="'+esc(tip)+'" aria-label="'+esc(tip)+'">'+label+'</button></td>';}).join('')+'</tr>').join('')+'</tbody></table>';
  heatControls.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.heatMode===heatMode)));
  heatScale.innerHTML='<span>全表统一色阶 · '+(heatMode==='share'?'占比':'文档数')+'</span>'+[.08,.32,.56,.8].map(a=>'<i style="background:rgba(47,107,79,'+a+')"></i>').join('')+'<span>0 → '+(heatMode==='share'?(max*100).toFixed(1)+'%':max+'篇')+'</span><span>加粗下划线＝品牌内占比前三主题</span>';
  heatDetail.textContent='点击品牌查看前三主题，或点击单元格查看实际数量。';
  $('heatmap').querySelectorAll('.heat-cell').forEach(b=>b.onclick=()=>openFormalTopic(b.dataset.topic,b.dataset.brand));
  $('heatmap').querySelectorAll('.brand-head').forEach(b=>b.onclick=()=>{const brand=b.dataset.heatBrand;openFormalTopic('',brand);heatDetail.innerHTML=heatCaption(brand);});
 };
 heatControls.querySelectorAll('button').forEach(b=>b.onclick=()=>{heatMode=b.dataset.heatMode;renderHeatmap(topicStats(getRows()));});
 renderOpportunity=function(stats,max){
  const w=940,h=330,L=94,R=28,T=35,B=257,pw=w-L-R,ph=B-T;
  let svg='<svg class="chart-svg" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="历史主题相对频次与痛点未满足摘录占比散点图">';
  for(let i=0;i<=4;i++){const f=i/4,x=L+f*pw,y=B-f*ph;svg+='<line x1="'+L+'" x2="'+(w-R)+'" y1="'+y+'" y2="'+y+'" stroke="#e0e7df"/><text x="'+(L-12)+'" y="'+(y+4)+'" text-anchor="end">'+i*25+'%</text><text x="'+x+'" y="'+(B+23)+'" text-anchor="middle">'+i*25+'%</text>';}
  svg+='<line class="axis" x1="'+L+'" y1="'+B+'" x2="'+(w-R)+'" y2="'+B+'"/><text x="'+L+'" y="18">痛点/未满足摘录占比</text><text x="'+(L+pw/2)+'" y="'+(h-16)+'" text-anchor="middle">相对主题文档频次（当前最大主题＝'+max+'篇）</text>';
  const labelYs=[];
  stats.slice(0,14).forEach((t,i)=>{const x=L+t.docs/max*pw,y=B-t.dissatisfaction*ph,r=5+Math.sqrt(t.docs/max)*12,rs=getRows().filter(r=>r.topic===t.topic),pain=rs.filter(r=>r.type==='痛点'||r.type==='未满足').length,tip='主题：'+t.topic+'\n需求摘录：'+rs.length+'段\n其中痛点／未满足：'+pain+'段\n痛点／未满足摘录占比：'+(t.dissatisfaction*100).toFixed(1)+'%（'+pain+'÷'+rs.length+'）\n来源文档：'+t.docs+'篇（按文档ID去重）\n横轴：相对主题文档频次 '+(t.docs/max*100).toFixed(1)+'%（'+t.docs+'篇÷当前最大主题'+max+'篇）\n占比仅基于当前样本，不代表市场整体消费者比例；小样本100%不表示普遍问题。';
   svg+='<circle tabindex="0" data-scatter-topic="'+esc(t.topic)+'" data-docs="'+t.docs+'" data-excerpts="'+rs.length+'" data-pain="'+pain+'" data-share="'+t.dissatisfaction+'" data-relative="'+t.docs/max+'" cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+color(t.topic)+'" fill-opacity=".55" stroke="'+color(t.topic)+'" aria-label="'+esc(tip)+'"><title>'+esc(tip)+'</title></circle>';
   if(i<4){let ly=Math.max(T+12,y-20);while(labelYs.some(v=>Math.abs(v-ly)<20))ly+=22;labelYs.push(ly);const right=x>700,lx=right?x-24:x+24;svg+='<line x1="'+x+'" y1="'+y+'" x2="'+lx+'" y2="'+ly+'" stroke="'+color(t.topic)+'" stroke-opacity=".55"/><text class="direct-label" x="'+lx+'" y="'+(ly-3)+'" text-anchor="'+(right?'end':'start')+'">'+esc(t.topic)+'</text>';}
  });$('opportunityChart').innerHTML=svg+'</svg>';
 };
 const trendPanel=$('trendChart').closest('.panel');trendPanel.classList.add('chart-refine-panel');trendPanel.querySelector('.panel-title').textContent='主要需求主题 · 月度来源文档数';
 const trendNote=d.createElement('p');trendNote.className='chart-visible-note';trendNote.id='chartTrendNote';trendNote.textContent='历史样本趋势，不随顶部时间筛选变化。2026年11月仅覆盖至11月22日，为不完整月份。月度样本量受采样方式影响，趋势仅反映当前样本分布。';$('trendChart').after(trendNote);
 renderTrend=function(data,stats){
  const months=[...new Set(data.map(r=>r.month).filter(m=>/^\d{4}-\d{2}$/.test(m)))].sort().slice(-12),chosen=stats.slice(0,3),top=Math.max(1,...chosen.flatMap(t=>months.map(m=>uniqueDocs(data.filter(r=>r.topic===t.topic&&r.month===m))))),ceiling=Math.ceil(top/4)*4;
  const w=1040,h=320,L=62,R=220,T=32,B=245,pw=w-L-R,ph=B-T;
  let svg='<svg class="chart-svg" viewBox="0 0 '+w+' '+h+'" role="img" aria-label="历史样本主要主题月度来源文档数"><text x="'+L+'" y="17">来源文档数（篇）</text>';
  for(let i=0;i<=4;i++){const n=ceiling*i/4,y=B-n/ceiling*ph;svg+='<line x1="'+L+'" x2="'+(w-R)+'" y1="'+y+'" y2="'+y+'" stroke="#e0e7df"/><text x="'+(L-10)+'" y="'+(y+4)+'" text-anchor="end">'+n+'</text>';}
  const ends=[];
  chosen.forEach(t=>{const points=months.map((m,j)=>{const n=uniqueDocs(data.filter(r=>r.topic===t.topic&&r.month===m));return {m,n,x:L+j*pw/Math.max(1,months.length-1),y:B-n/ceiling*ph};});
   svg+='<polyline data-trend-topic="'+esc(t.topic)+'" points="'+points.map(p=>p.x+','+p.y).join(' ')+'" fill="none" stroke="'+color(t.topic)+'" stroke-width="2.6"/>';
   points.forEach(p=>{const tip=p.m+' · '+t.topic+'：'+p.n+'篇来源文档';svg+='<circle tabindex="0" data-month="'+p.m+'" data-topic="'+esc(t.topic)+'" data-count="'+p.n+'" cx="'+p.x+'" cy="'+p.y+'" r="4" fill="'+color(t.topic)+'" aria-label="'+esc(tip)+'"><title>'+esc(tip)+'</title></circle>';});
   if(points.length)ends.push({topic:t.topic,...points[points.length-1]});
  });
  ends.sort((a,b)=>a.y-b.y);let last=T-23;ends.forEach(e=>{const ly=Math.max(e.y,last+23);last=ly;svg+='<line x1="'+e.x+'" y1="'+e.y+'" x2="'+(w-R+20)+'" y2="'+ly+'" stroke="'+color(e.topic)+'"/><text class="direct-label" x="'+(w-R+26)+'" y="'+(ly+4)+'">'+esc(e.topic)+' · '+e.n+'篇</text>';});
  months.forEach((m,i)=>{if(i%2===0||i===months.length-1)svg+='<text x="'+(L+i*pw/Math.max(1,months.length-1))+'" y="'+(B+25)+'" text-anchor="middle">'+esc(m)+'</text>';});
  $('trendChart').innerHTML=svg+'</svg>';$('trendLegend').innerHTML='';
 };


 // Final business structure; no source labels, model assignments or chart coordinates are changed.
 d.querySelector('.hero-tag').textContent='消费者需求洞察';d.querySelectorAll('.hero-stat')[3]?.setAttribute('hidden','');d.querySelector('.hero-sub').textContent='从真实反馈理解主要需求，比较品牌差异，探索值得进一步验证的产品体验。';
 const summary=d.createElement('div');summary.id='needSummary';summary.className='need-summary';overview.querySelector('.cols').before(summary);
 const actions=d.createElement('div');actions.className='need-actions';actions.innerHTML='<button id="openFormalEvidence" type="button">查询全部正式需求原句</button>';summary.after(actions);
 const typePanel=$('typesChart').closest('.panel');$('takeaways').closest('.panel').hidden=true;
 $('topicChart').closest('.panel').before(typePanel); // establish final order explicitly below
 overview.querySelector('.cols').prepend(topicPanel);topicPanel.querySelector('.panel-title').textContent='消费者反复提及的需求方向';typePanel.querySelector('.panel-title').textContent='需求类型构成';
 const expand=d.createElement('button');expand.className='topic-expand';expand.id='expandFormalTopics';expand.type='button';expand.setAttribute('aria-expanded','false');topicPanel.appendChild(expand);
 let showAllTopics=false;expand.onclick=()=>{showAllTopics=!showAllTopics;render();};
 const scatterArchive=d.createDocumentFragment();scatterArchive.appendChild(scatterPanel); renderOpportunity=function(){}; // historical renderer source is preserved; no business scatter DOM
 const history=d.createElement('details');history.className='history-trend';history.id='historyNeedsTrend';history.innerHTML='<summary>历史需求变化（探索性）</summary>';trendPanel.before(history);history.appendChild(trendPanel);change.querySelector('.cols').appendChild(history);
 const cluePanel=$('needClues').closest('.panel');change.querySelector('.cols').prepend(cluePanel);cluePanel.querySelector('.panel-title').textContent='具体消费体验与需求探索';
 const navLabels=['01 主要需求','02 品牌差异','03 具体需求','04 验证行动'];d.querySelectorAll('.nav-inner a').forEach((a,i)=>a.textContent=navLabels[i]);
 const originalNote=cluePanel.querySelector('p:not(#supplementScope)');if(originalNote)originalNote.textContent='以下细分线索来自310段探索摘录、302篇来源文档；与400段正式原句分开统计，不新增正式需求类别。';
 const layout=d.createElement('div');layout.className='need-explorer-layout';$('needClues').before(layout);layout.append($('needClues'),$('clueDetail'));
 const reader=$('needsEvidenceDialog');$('openFormalEvidence').onclick=()=>{if(!reader.open)reader.showModal();};
 function openFormalTopic(topic,brand){
  if(brand&&selected!==brand){const button=[...$('brandSwitch').querySelectorAll('button')].find(b=>b.dataset.brand===brand);if(button)button.click();}
  $('evidenceSource').value='historical';$('evidenceSource').dispatchEvent(new Event('change'));
  $('evidenceSearch').value='';$('evidenceSearch').dispatchEvent(new Event('input'));
  $('evidenceTopic').value=topic;$('evidenceTopic').dispatchEvent(new Event('change'));
  if(!reader.open)reader.showModal();
 }
 function renderBusinessOverview(stats,data){
  summary.hidden=true;
  const shown=showAllTopics?stats:stats.slice(0,8),max=stats[0]?.docs||1;
  $('topicChart').innerHTML=shown.map((t,i)=>bar(t.topic,t.docs,max)).join('');
  $('topicChart').querySelectorAll('.rowbar').forEach((row,i)=>{const topic=shown[i].topic;row.dataset.formalTopic=topic;row.setAttribute('role','button');row.tabIndex=0;row.setAttribute('aria-label',topic+'，'+shown[i].docs+'篇来源文档，查看原句');row.querySelector('.rail i').style.background=color(topic);row.onclick=()=>openFormalTopic(topic);row.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();row.click();}};});
  expand.textContent=showAllTopics?'收起，仅显示前8类':'查看当前范围全部'+stats.length+'类';expand.setAttribute('aria-expanded',String(showAllTopics));expand.hidden=stats.length<=8;
  $('heatmap').querySelectorAll('.heat-cell').forEach(cell=>cell.onclick=()=>openFormalTopic(cell.dataset.topic,cell.dataset.brand));
 }
 const previousRender=render;
 render=function(){previousRender();
  const data=getRows(),stats=topicStats(data),top=stats[0];
  overview.querySelector('.sec-label').textContent='01 · 主要需求';overview.querySelector('.sec-title').textContent='消费者最关注什么？';
  brands.querySelector('.sec-label').textContent='02 · 品牌差异';brands.querySelector('.sec-title').textContent='不同品牌的需求有什么区别？';
  change.querySelector('.sec-label').textContent='03 · 具体需求';change.querySelector('.sec-title').textContent='消费者具体希望改善什么？';
  $('trend').querySelector('.sec-label').textContent='04 · 验证行动';$('trend').querySelector('.sec-title').textContent='品牌下一步可以验证什么？';
  overview.querySelector('.sec-desc').textContent='按来源文档数查看需求方向；点击主题查原句。当前报告品牌：'+selected+'。';
  change.querySelector('.sec-desc').textContent='选择左侧线索，查看具体体验、原句与解读边界。';
  $('trend').querySelector('.sec-desc').textContent='从真实反馈提出待验证方向，不代表改款效果已经得到证明。';
  renderBusinessOverview(stats,data);
  const p=$('brandPain');if(p)p.innerHTML='';

 };
 render();
})();
`;
