import React, {useEffect,useMemo,useState} from 'react';
import {Download,ExternalLink,RefreshCw,FileText} from 'lucide-react';
import {FilterState} from '../types';
import {PlotlyChart} from './PlotlyChart';
import {eventChartWindow,eventTypeClass,selectedEventBrands} from './eventPresentation';
import {EventBriefModal} from './EventBriefModal';
import './EventTracker.css';

type Sent='neg'|'neu'|'pos';
type Metric={date:string;category:string;name:string;value:string;scope:string;status:string;publisher:string;sourceTitle:string;url:string;limitation:string;verifiedOn:string};
type Sample={id:string;date:string;source:string;note:string;noteTitle:string;text:string;sentiment:Sent;confidence:number;relevance:string;topics:string[];likes:number;trainingOverlap:boolean};
type Day={date:string;offset:number;notes:number|null;comments:number|null;negative:number;positive:number;neutral:number};
type EventItem={id:string;brand:string;title:string;type:string;anchor:string;start:string;end:string;note:string;status:string;description:string;timeline:string[][];impact:string[][];metrics:Metric[];gap:string;action:string;topics:{name:string;count:number}[];days:Day[];notes:number;comments:number;sentiment:Partial<Record<Sent,number>>;direct:number;context:number;lowConfidence:number;trainingOverlap:number;sourceCounts:Record<string,number>;rawCount:number;deduplicatedCount:number;excluded:Record<string,number>;samples:Sample[]};
type Snapshot={asOf:string;model:{name:string;labelCount:number;labelVersion:string;threshold:number};events:EventItem[]};
const colors=['#144030','#bd8043','#577f91','#895b82'];
const labels:Record<Sent,string>={neg:'负面',neu:'中性',pos:'正面'};
const fmt=(n:number|undefined)=>Number(n||0).toLocaleString('zh-CN');
const pct=(n:number|undefined,t:number)=>t?((n||0)/t*100).toFixed(1)+'%':'—';
const peak=(e:EventItem)=>[...e.days].filter(d=>d.comments!==null).sort((a,b)=>(b.comments||0)-(a.comments||0))[0];
const chartLayout={height:310,margin:{l:48,r:20,t:30,b:52},paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',font:{family:'Noto Sans SC, Microsoft YaHei, sans-serif',size:12,color:'#404f47'},legend:{orientation:'h',y:-.22},xaxis:{showgrid:false},yaxis:{rangemode:'tozero',gridcolor:'#e4e9e1'},hovermode:'x unified'};
function save(name:string,txt:string,mime='text/markdown;charset=utf-8'){const url=URL.createObjectURL(new Blob([txt],{type:mime}));const a=document.createElement('a');a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function cite(url:string,source:string){return <a className="evt-source-link" href={url} target="_blank" rel="noreferrer">{source}<ExternalLink size={12}/></a>;}
function Stat({label,value,hint}:{label:string;value:string;hint?:string}){return <div className="evt-stat"><span>{label}</span><strong>{value}</strong>{hint&&<small>{hint}</small>}</div>;}
function Section({title,extra,children}:{title:string;extra?:React.ReactNode;children:React.ReactNode}){return <section className="evt-card"><div className="evt-section-head"><h3>{title}</h3>{extra}</div>{children}</section>;}
export const EventTracker:React.FC<{filters:FilterState}>=({filters})=>{
 const [snapshot,setSnapshot]=useState<Snapshot|null>(null),[error,setError]=useState('');
 const [rangeMode,setRangeMode]=useState<'global'|'all'|'custom'>('all'),[customStart,setCustomStart]=useState('2026-01-01'),[customEnd,setCustomEnd]=useState('2026-12-19'),[type,setType]=useState(''),[current,setCurrent]=useState('');
 const [compare,setCompare]=useState(false),[selected,setSelected]=useState<string[]>([]);
 const [briefOpen,setBriefOpen]=useState(false);
 const [metric,setMetric]=useState<'volume'|'negative'>('volume'),[topic,setTopic]=useState(''),[sent,setSent]=useState(''),[query,setQuery]=useState(''),[direct,setDirect]=useState(false),[page,setPage]=useState(0);
 const load=()=>{setError('');fetch('/api/events/snapshot').then(r=>{if(!r.ok)throw Error('加载失败');return r.json()}).then(d=>setSnapshot(d)).catch(()=>setError('事件数据无法加载，请检查模块快照。'));};
 useEffect(load,[]);
 const all=useMemo(()=>snapshot?.events||[],[snapshot]);
 const start=rangeMode==='custom'?customStart:filters.dateRange[0],end=rangeMode==='custom'?customEnd:filters.dateRange[1];
 const brands=useMemo(()=>selectedEventBrands(filters.mainBrand,filters.competitors),[filters.mainBrand,filters.competitors]);
 const available=useMemo(()=>all.filter(e=>brands.includes(e.brand)&&(!type||e.type===type)&&(rangeMode==='all'||(start<=end&&e.end>=start&&e.start<=end))).sort((a,b)=>b.anchor.localeCompare(a.anchor)),[all,brands,start,end,type,rangeMode]);
 const e=available.find(v=>v.id===current)||available[0];
 useEffect(()=>{setTopic('');setSent('');setQuery('');setDirect(false);setPage(0);setBriefOpen(false);},[e?.id]);
 useEffect(()=>setSelected(old=>old.filter(id=>available.some(v=>v.id===id))),[available]);
 const compared=available.filter(v=>selected.includes(v.id));
 const matching=useMemo(()=>e?.samples.filter(s=>(!topic||s.topics.includes(topic))&&(!sent||s.sentiment===sent)&&(!direct||s.relevance==='direct')&&(!query||[s.text,s.noteTitle].some(t=>t.toLowerCase().includes(query.toLowerCase()))))||[],[e,topic,sent,direct,query]);
 useEffect(()=>setPage(0),[topic,sent,direct,query]);
 const selectCompare=(id:string)=>setSelected(old=>old.includes(id)?old.filter(k=>k!==id):old.length<3?[...old,id]:old);
 const showCompare=()=>{if(!compare&&selected.length<2)setSelected(available.slice(0,3).map(v=>v.id));setCompare(!compare)};
 if(error)return <div className="evt-card">{error} <button className="btn btn-ghost" onClick={load}>重新加载</button></div>;
 if(!snapshot)return <div className="evt-card">正在读取事件数据…</div>;
 const totalPages=Math.max(1,Math.ceil(matching.length/8));
 const view=e?eventChartWindow(e):null;
 const chartDays=view?.days||[];
 const chart=e?(metric==='volume'?[{name:'评论样本',type:'scatter',mode:'lines+markers',x:chartDays.map(d=>d.date),y:chartDays.map(d=>d.comments),connectgaps:false,line:{color:colors[0],width:3},marker:{size:5}},{name:'笔记样本',type:'scatter',mode:'lines+markers',x:chartDays.map(d=>d.date),y:chartDays.map(d=>d.notes),connectgaps:false,line:{color:colors[1],width:2},marker:{size:5}}]:[{name:'负面文本比例',type:'scatter',mode:'lines+markers',x:chartDays.map(d=>d.date),y:chartDays.map(d=>d.comments!=null&&d.comments>=5?d.negative/d.comments*100:null),connectgaps:false,line:{color:'#b91c1c',width:2},marker:{size:5},hovertemplate:'%{x}: %{y:.1f}%<extra></extra>'}]):[];
 const timelineDates=e?[...new Set(e.timeline.map(n=>n[0]))].sort():[];
 const mk=timelineDates.filter(date=>view&&date>=view.start&&date<=view.end);
 return <div className="evt-root">
  <header className="evt-hero"><div><h2>舆情追踪</h2><p>追踪关键事实、用户反馈与经营证据，复盘品牌事件的发展过程</p></div><div className="evt-hero-meta">离线样本 · {snapshot.asOf}<button className="evt-reload" onClick={load} title="重新加载事件数据"><RefreshCw size={14}/></button></div></header>
  <Section title="事件检索" extra={<div className="evt-actions"><button className="btn btn-ghost" onClick={showCompare}>{compare?'关闭对比':'多事件对比'}</button></div>}>
   <div className="evt-brand-scope"><span>当前品牌</span><div>{brands.map(brand=><span key={brand} className={'evt-brand-chip'+(brand===filters.mainBrand?' evt-brand-main':'')}>{brand}</span>)}</div></div>
   <div className="evt-filter"><label>时间范围<select aria-label="时间范围" value={rangeMode} onChange={z=>setRangeMode(z.target.value as typeof rangeMode)}><option value="all">全部事件时间</option><option value="custom">自定义时间</option><option value="global">跟随顶部 {filters.dateRange[0]} 至 {filters.dateRange[1]}</option></select></label>{rangeMode==='custom'&&<><label>开始日期<input aria-label="事件开始日期" type="date" value={customStart} max={customEnd} onChange={z=>{if(z.target.value)setCustomStart(z.target.value)}}/></label><label>结束日期<input aria-label="事件结束日期" type="date" value={customEnd} min={customStart} onChange={z=>{if(z.target.value)setCustomEnd(z.target.value)}}/></label></>}<label>事件类型<select aria-label="事件类型" value={type} onChange={z=>setType(z.target.value)}><option value="">全部类型</option>{[...new Set(all.map(v=>v.type))].map(t=><option key={t}>{t}</option>)}</select></label></div>
   <p className="evt-caption">共 {available.length} 个事件。品牌跟随顶部主品牌及已选竞品；时间筛选按观察窗口相交，商品品类不截断独立事件样本。</p>
   <div className="evt-list">{available.map(v=><button key={v.id} className={'evt-event '+(v.id===e?.id?'evt-active':'')} aria-pressed={v.id===e?.id} onClick={()=>setCurrent(v.id)}><span className="evt-event-top"><span>{v.brand} · {v.anchor}</span><span className={'evt-pill '+eventTypeClass(v.type)}>{v.type}</span></span><strong>{v.title}</strong><span className="evt-event-foot">{fmt(v.notes)} 篇笔记 · {fmt(v.comments)} 条评论 <span>查看详情 →</span></span></button>)}</div>
   {!available.length&&<p className="evt-empty">当前所选品牌、时间和类型下没有已收录事件。<button className="btn btn-ghost" onClick={()=>{setRangeMode('all');setType('')}}>重置时间与类型</button></p>}
  </Section>
  {compare&&<Section title="事件横向比较"><div className="evt-checks">{available.map(v=><label key={v.id}><input type="checkbox" checked={selected.includes(v.id)} disabled={selected.length>=3&&!selected.includes(v.id)} onChange={()=>selectCompare(v.id)}/>{v.brand} · {v.title}</label>)}</div>{compared.length>=2?<><p className="evt-caption">以事件参考日为 D0 对齐，单日评论占该事件全部有效评论的比例；缺采日留空，不能据此比较全平台传播规模。</p><PlotlyChart data={compared.map((v,i)=>({name:v.brand+'·'+v.title,type:'scatter',mode:'lines+markers',x:v.days.map(d=>d.offset),y:v.days.map(d=>d.comments===null||!v.comments?null:d.comments/v.comments*100),connectgaps:false,line:{color:colors[i],width:2}}))} layout={{...chartLayout,xaxis:{title:'距离参考日（天）',zeroline:true,zerolinecolor:'#81968b'},yaxis:{...chartLayout.yaxis,ticksuffix:'%'}}}/><div className="data-table-wrap"><table className="data-table"><thead><tr><th>事件</th><th>有效评论</th><th>负面文本比例</th><th>样本峰值</th><th>有评论日期</th></tr></thead><tbody>{compared.map(v=><tr key={v.id}><td>{v.brand} · {v.title}</td><td>{fmt(v.comments)}</td><td>{pct(v.sentiment.neg,v.comments)}</td><td>{peak(v)?.date||'—'} · {fmt(peak(v)?.comments||0)}条</td><td>{v.days.filter(d=>(d.comments||0)>0).length}天</td></tr>)}</tbody></table></div></>:<p className="evt-caption">请选择2—3个事件。</p>}</Section>}
  {e&&<>
  <Section title={e.brand+' · '+e.title} extra={<button className="btn btn-primary" onClick={()=>setBriefOpen(true)}><FileText size={14}/> 生成事件简报</button>}>
    <p className="evt-desc">{e.description}</p><p className="evt-caption">参考日 {e.anchor} · 观察窗口 {e.start} 至 {e.end} · {e.status}</p>
    <div className="evt-stats"><Stat label="相关笔记" value={fmt(e.notes)} hint="篇，样本去重"/><Stat label="有效评论" value={fmt(e.comments)} hint="条，按单独发布日期"/><Stat label="负面文本比例" value={pct(e.sentiment.neg,e.comments)} hint="模型预测，非品牌立场"/><Stat label="样本评论峰值" value={fmt(peak(e)?.comments||0)} hint={peak(e)?.date||'暂无'}/></div>
  </Section>
  <Section title="舆情发展曲线" extra={<div className="evt-toggle"><button className={metric==='volume'?'evt-on':''} onClick={()=>setMetric('volume')}>讨论量</button><button className={metric==='negative'?'evt-on':''} onClick={()=>setMetric('negative')}>负面文本比例</button></div>}>
    <div className="evt-chart-summary"><span>绘图范围 <strong>{view?.start} 至 {view?.end}</strong></span><span>参考日 <strong>{e.anchor}</strong></span>{view?.lastComment&&<span>最晚评论样本 <strong>{view.lastComment.date}</strong>{view.lastComment.offset>=0&&`（参考日后 ${view.lastComment.offset} 天）`}</span>}</div>
    <p className="evt-caption">参考日前最多展示3天，之后展示至最后一个有样本的日期。缺采日保留断点，不代表没有讨论；最晚样本日期不等于舆情结束日期。负面比例仅显示当日至少5条评论的日期。</p>
    <PlotlyChart data={chart} layout={{...chartLayout,height:340,xaxis:{type:'date',tickformat:'%m/%d',range:[view?.start,view?.end]},yaxis:{...chartLayout.yaxis,...(metric==='negative'?{range:[0,100],ticksuffix:'%'}:{})},shapes:mk.map(date=>({type:'line',xref:'x',yref:'paper',x0:date,x1:date,y0:0,y1:1,line:{color:date===e.anchor?'#638c77':'#a8b5ab',dash:'dot',width:date===e.anchor?2:1.5}}))}}/>
    <div className="evt-timeline-heading"><h4>事件时间轴</h4><span className="evt-caption">图中虚线对应日期节点；更早的事实仍保留在下方。</span></div>
    <ol className="evt-timeline">{timelineDates.map(date=><li className={'evt-node'+(date===e.anchor?' evt-node-anchor':'')} key={date}><div className="evt-node-date"><time dateTime={date}>{date}</time>{date===e.anchor&&<span>参考日</span>}</div><div className="evt-node-body">{e.timeline.filter(n=>n[0]===date).map((n,i)=><article key={i} className="evt-node-fact"><span className="evt-pill evt-muted">{n[2]}</span><h4>{n[1]}</h4><p>{n[3]}</p><p className="evt-caption">{n[6]} · {cite(n[5],n[4])}</p></article>)}</div></li>)}</ol>
  </Section>
  <Section title="经营影响与外部证据" extra={<span className="evt-caption">{e.metrics?.length||0} 项指标 · 附来源与适用范围</span>}>
   <p className="evt-caption">区分已观察现象、风险或计划、传播指标及事件前财务背景。不同证据不可直接相加，不将同时发生解释为因果关系。</p>
   {['观察到的经营状态','个案成本','法律风险','回应与计划','价格与供给','传播指标','经营背景'].map(cat=>{const rows=(e.metrics||[]).filter(m=>m.category===cat);return rows.length>0&&<div className="evt-evidence-group" key={cat}><h4>{cat}</h4><div className="evt-metrics">{rows.map((m,i)=><div className="evt-metric" key={i}><div className="evt-metric-label">{m.name} <span>{m.date}</span></div><strong>{m.value}</strong><div className="evt-caption">{m.scope} · {m.status}</div><p>{m.limitation}</p><div className="evt-caption">{cite(m.url,m.publisher+'｜'+m.sourceTitle)} · 核验 {m.verifiedOn}</div></div>)}</div></div>})}
  </Section>
  <Section title="公众舆情分析"><div className="evt-feedback"><div className="evt-two"><Section title="公众讨论焦点"><p className="evt-caption">点击焦点筛选下方评论，同一条评论可以包含多个焦点。</p>{[...e.topics].sort((a,b)=>b.count-a.count).map(t=><button key={t.name} className={'evt-bar'+(topic===t.name?' evt-bar-active':'')} aria-pressed={topic===t.name} onClick={()=>setTopic(old=>old===t.name?'':t.name)}><span>{t.name}</span><div><i style={{width:pct(t.count,e.comments)==='—'?'0%':pct(t.count,e.comments)}}/></div><b>{fmt(t.count)}</b></button>)}</Section><Section title="文本情绪分布"><div className="evt-stack">{(['neg','neu','pos'] as Sent[]).map(s=><span key={s} style={{width:pct(e.sentiment[s],e.comments),background:s==='neg'?'#b91c1c':s==='neu'?'#9aa69a':'#15803d'}}/>)}</div>{(['neg','neu','pos'] as Sent[]).map(s=><div className="evt-sent-row" key={s}><button className={'btn btn-ghost'+(sent===s?' evt-sent-active':'')} aria-pressed={sent===s} onClick={()=>setSent(old=>old===s?'':s)}>{labels[s]}</button><strong>{pct(e.sentiment[s],e.comments)}</strong><span>{fmt(e.sentiment[s])}条</span></div>)}<p className="evt-caption">低置信度（&lt;0.50）{fmt(e.lowConfidence)}条；训练标签重合{fmt(e.trainingOverlap)}条。情感预测为探索性结果，未单独验证事件域准确率。</p></Section></div>
  <Section title="公众反馈与文本证据" extra={<button className="btn btn-ghost" onClick={()=>{const rows=[['样本ID','日期','来源','笔记','文本摘要','预测情绪','置信度','主题','关联类型','点赞'],...matching.map(s=>[s.id,s.date,s.source,s.noteTitle,s.text,labels[s.sentiment],s.confidence,s.topics.join('；'),s.relevance,s.likes])];const esc=(v:any)=>'"'+String(v??'').replace(/^[=+@-]/,"'$&").replace(/"/g,'""')+'"';save(e.id+'_评论.csv','\ufeff'+rows.map(r=>r.map(esc).join(',')).join('\r\n'),'text/csv;charset=utf-8')}}><Download size={14}/> 导出筛选评论</button>}>
   <div className="evt-filter"><label>讨论主题<select aria-label="讨论主题" value={topic} onChange={z=>setTopic(z.target.value)}><option value="">全部</option>{e.topics.map(t=><option key={t.name}>{t.name}</option>)}</select></label><label>情绪<select aria-label="情绪" value={sent} onChange={z=>setSent(z.target.value)}><option value="">全部</option>{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><label>评论检索<input aria-label="评论检索" placeholder="检索文本或笔记" value={query} onChange={z=>setQuery(z.target.value)}/></label><label className="evt-inline"><input type="checkbox" checked={direct} onChange={z=>setDirect(z.target.checked)}/>仅直接关联</label></div>
   <div className="evt-result-head"><p className="evt-caption">匹配 {fmt(matching.length)} 条，按点赞降序，已隐去可见联系方式和@提及。样本 ID 为匿名回查编号。</p>{(topic||sent||query||direct)&&<button className="btn btn-ghost" onClick={()=>{setTopic('');setSent('');setQuery('');setDirect(false)}}>清除评论筛选</button>}</div>
   {matching.slice(page*8,page*8+8).map(s=><div className="evt-sample" key={s.id}><div className="evt-sample-meta"><span>{s.date}</span><span className={'evt-pill evt-'+s.sentiment}>{labels[s.sentiment]}</span><span className="evt-pill evt-muted">{s.relevance==='direct'?'直接命中':'上下文关联'}</span><span>{s.source} · 点赞 {fmt(s.likes)}</span>{s.confidence<.5&&<span className="evt-pill evt-warn">建议复核</span>}</div><p>{s.text}</p><small>关联笔记：{s.noteTitle} · {s.id} · {s.topics.join(' / ')}</small></div>)}
   {!matching.length&&<p className="evt-empty">无符合当前条件的评论。</p>}
   <div className="evt-pagination"><button disabled={page===0} className="btn btn-ghost" onClick={()=>setPage(p=>p-1)}>上一页</button><span>{page+1} / {totalPages}</span><button disabled={page+1>=totalPages} className="btn btn-ghost" onClick={()=>setPage(p=>p+1)}>下一页</button></div>
  </Section></div></Section>
  <Section title="复盘建议与数据口径"><p>{e.action}</p><p className="evt-caption">来源：{Object.entries(e.sourceCounts).map(([k,v])=>k+' '+fmt(v)+'条').join(' · ')}；跨来源重复记录 {fmt(e.deduplicatedCount)} 条；直接命中 {fmt(e.direct)} 条，上下文关联 {fmt(e.context)} 条。</p><details><summary>清洗与模型说明</summary><p className="evt-caption">{e.note}；{Object.entries(e.excluded).map(([k,v])=>k+' '+v).join('；')}。模型：{snapshot.model.name}，训练标签 {snapshot.model.labelCount} 条，版本 {snapshot.model.labelVersion}。不混入其他事件或外部资料，不假设全平台代表性，不构造缺失经营数据。</p></details></Section>
  </>}
  {briefOpen&&e&&<EventBriefModal event={e} snapshot={snapshot} onClose={()=>setBriefOpen(false)}/>}
 </div>
};
