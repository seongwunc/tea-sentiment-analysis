import { NEEDS_CHARTS_CSS, NEEDS_CHARTS_JS } from './needsChartsView.js';
import { NEEDS_BUSINESS_CSS, NEEDS_BUSINESS_JS } from './needsBusinessView.js';
import { DataStore, readTextFile } from './dataStore.js';
import { buildFilteredMarketing } from './marketingFilters.js';
import type { FilterParams } from './types.js';

function escHtml(s: string): string {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

const HARMONIZE_IFRAME_CSS = `
:root, :root[data-theme="dark"] {
  color-scheme: light !important;
  --ink: #17231d !important;
  --muted: #5e6d65 !important;
  --line: #dfe4dc !important;
  --surface: #ffffff !important;
  --page: #ffffff !important;
  --accent: #164232 !important;
  --mint: #e6efe9 !important;
  --header: #123326 !important;
  --card: #ffffff !important;
}
body { background: #ffffff !important; color: #17231d !important; padding: 0 !important; }
#hero, header { padding: 28px 28px 24px !important; }
#hero h1, header h1 { font-size: clamp(22px, 2.8vw, 32px) !important; }
.section { padding: 40px 24px !important; }
.card, .panel { border-radius: 8px !important; box-shadow: none !important; }
.hero-tag, .enh-kicker { border-radius: 4px !important; letter-spacing: 0.08em !important; }
`;

const VOICE_NAV_CSS = `
${HARMONIZE_IFRAME_CSS}
.voice-nav-shell{position:sticky;top:0;z-index:1000;background:rgba(255,255,255,.96);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);margin-bottom:8px;padding:0 24px}
.voice-enh-nav{display:flex;gap:24px;align-items:center;flex-wrap:nowrap;width:100%;max-width:100%;padding:2px 0 0;overflow-x:auto;box-sizing:border-box}
.voice-enh-nav a{padding:14px 0 11px;font-size:13px;font-weight:500;color:var(--muted);text-decoration:none;white-space:nowrap;flex:0 0 auto;position:relative;font-family:"DM Sans","Noto Sans SC",sans-serif}
.voice-enh-nav a:hover{color:var(--accent)}
.voice-enh-nav a.active{color:var(--accent);font-weight:600}
.voice-enh-nav a.active::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--accent);border-radius:2px 2px 0 0}
`;

const VOICE_NAV_JS = `
(function(){
  if(window.__voiceNavReady)return;
  window.__voiceNavReady=true;
  var main=document.querySelector('main.wrap');
  if(!main)return;
  var header=document.getElementById('hero');
  var items=[['hero','概览'],['s1','方法对比'],['s2','声量趋势'],['s3','健康指数'],['s4','情感构成'],['s5','词云'],['s6','方面口碑'],['s7','变点'],['s8','口径敏感性']];
  var shell=document.createElement('div');
  shell.className='voice-nav-shell';
  var nav=document.createElement('nav');
  nav.className='voice-enh-nav';
  shell.appendChild(nav);
  main.insertBefore(shell,main.firstChild);
  var links=[],sections=[];
  items.forEach(function(it){
    var node=it[0]==='hero'?header:document.getElementById(it[0]);
    if(!node)return;
    var a=document.createElement('a');
    a.textContent=it[1];
    a.href='#'+it[0];
    a.addEventListener('click',function(e){
      e.preventDefault();
      node.scrollIntoView({behavior:'smooth',block:'start'});
    });
    nav.appendChild(a);
    links.push(a);
    sections.push({a:a,node:node});
  });
  function paint(){
    var current=sections[0];
    sections.forEach(function(s){
      if(s.node.getBoundingClientRect().top<=90)current=s;
    });
    links.forEach(function(a){a.classList.toggle('active',a===current.a);});
  }
  window.addEventListener('scroll',paint,{passive:true});
  paint();
})();
`;

export function getEnhancedVoiceHtml(): string {
  const raw = readTextFile('modules/voice/output/dashboard.html') || '<p>口碑报告文件未找到。</p>';
  if (raw.includes('data-voice-enhance="1"')) return raw;
  const payload = `<style data-voice-enhance="1">${VOICE_NAV_CSS}</style><script>document.documentElement.setAttribute('data-theme','light');</script><script>${VOICE_NAV_JS}</script>`;
  return raw.includes('</body>') ? raw.replace('</body>', payload + '</body>') : raw + payload;
}

export function getNeedsReportHtml(): string {
  const raw = readTextFile('modules/needs/output/assets/需求洞察报告.html') || '<p>需求洞察报告文件未找到。</p>';
  if (raw.includes('data-needs-enhance="1"')) return raw;
  const payload = `<style data-needs-enhance="1">${HARMONIZE_IFRAME_CSS}
${NEEDS_BUSINESS_CSS}
${NEEDS_CHARTS_CSS}</style><script>document.documentElement.setAttribute('data-theme','light');</script><script>${NEEDS_BUSINESS_JS}</script><script>${NEEDS_CHARTS_JS}</script>`;
  return raw.includes('</body>') ? raw.replace('</body>', payload + '</body>') : raw + payload;
}

const MK_EVENT_TYPES: Record<string, string> = {
  跨界联名: '联名',
  'IP 联名': '联名',
  联名: '联名',
  品牌周年活动: '周年/促销',
  促销: '促销',
  季节限定回归: '新品',
  新品: '新品',
};

function mkNum(val: unknown): number | null {
  if (val === null || val === undefined || val === '') return null;
  const n = Number(val);
  return Number.isFinite(n) ? n : null;
}

function mkLift(before: number | null, after: number | null): number | null {
  if (before === null || after === null || before <= 0) return null;
  return (after / before - 1) * 100;
}

function mkPct(value: number | null, digits = 1, signed = false): string {
  if (value === null) return '—';
  const sign = signed && value > 0 ? '+' : '';
  return `${sign}${value.toFixed(digits)}%`;
}

function mkPp(value: number | null): string {
  if (value === null) return '—';
  return `${value >= 0 ? '+' : ''}${value.toFixed(1)}pp`;
}

function buildEventMetric(ev: any) {
  const counts = ev.counts || {};
  const periods = ev.periods || {};
  const share7 = ev.note_share_7d || {};
  const before = share7.before || {};
  const after = share7.after || {};

  const avg = (block: string, edge: string) => mkNum((periods[block] || {})[`average_${edge}`]);
  const notesB = avg('notes', 'before');
  const notesA = avg('notes', 'after');
  const commentsB = avg('comments', 'before');
  const commentsA = avg('comments', 'after');
  const directB = avg('direct_comments', 'before');
  const directA = avg('direct_comments', 'after');
  const notesLift = mkLift(notesB, notesA);
  const commentsLift = mkLift(commentsB, commentsA);
  const directLift = mkLift(directB, directA);

  const directComments = mkNum(counts.direct_comments) || 0;
  const comments = mkNum(counts.comments) || 0;
  const directRate = comments ? (directComments / comments) * 100 : null;

  const brandBefore = mkNum(before.brand_notes) || 0;
  const brandAfter = mkNum(after.brand_notes) || 0;
  const eventBefore = mkNum(before.event_notes) || 0;
  const eventAfter = mkNum(after.event_notes) || 0;
  const shareDiff = mkNum(share7.difference_pp);

  const incomparable = eventBefore <= 0;
  const lowSample = Math.min(brandBefore, brandAfter) < 20 || comments < 300;

  let verdict = '混合型';
  let tone = 'none';
  if (incomparable) {
    verdict = '不可比';
    tone = 'none';
  } else if (directRate !== null && directRate >= 4 && directLift !== null && directLift > 0) {
    verdict = '讨论型';
    tone = 'talk';
  } else if ((directLift !== null && directLift <= 0) || (directRate !== null && directRate < 2)) {
    verdict = '曝光型';
    tone = 'expo';
  }
  if (lowSample && !incomparable) verdict += '（样本小）';

  const feedback = ev.feedback || [];
  const outcome = ev.outcome || {};
  return {
    id: ev.id,
    brand: ev.brand || '—',
    title: ev.title || '',
    type: ev.type || '',
    date: ev.date || '',
    counts,
    directRate,
    notesB,
    notesA,
    commentsB,
    commentsA,
    directB,
    directA,
    notesLift,
    commentsLift,
    directLift,
    shareDiff,
    eventBefore,
    eventAfter,
    brandBefore,
    brandAfter,
    topTheme: feedback[0] || null,
    feedback,
    outcomeText: (typeof outcome === 'object' ? outcome.text : '') || '',
    verdict,
    tone,
    incomparable,
    lowSample,
  };
}

function buildEventPoints(m: ReturnType<typeof buildEventMetric>) {
  const counts = m.counts;
  const notes = Math.round(mkNum(counts.notes) || 0);
  const comments = Math.round(mkNum(counts.comments) || 0);
  const direct = Math.round(mkNum(counts.direct_comments) || 0);

  let s1 = `${notes.toLocaleString()} 篇活动笔记、${comments.toLocaleString()} 条关联评论；直接提及 ${direct.toLocaleString()} 条，提及率 ${mkPct(m.directRate)}。`;
  if (m.lowSample && !m.incomparable) s1 += ' 样本量偏小。';

  let s2 = '';
  if (m.incomparable) {
    s2 = `前 7 天活动笔记 0 篇（0/${Math.round(m.brandBefore)}），后 7 天 ${Math.round(m.eventAfter)} 篇（${Math.round(m.eventAfter)}/${Math.round(m.brandAfter)}）；零基线导致 lift 与份额变化不可比。`;
  } else {
    const pair = (b: number | null, a: number | null) => (b === null || a === null ? '—→—' : `${b.toFixed(2)}→${a.toFixed(2)}`);
    s2 = `活动笔记日均 ${pair(m.notesB, m.notesA)}（${mkPct(m.notesLift, 1, true)}），关联评论 ${pair(m.commentsB, m.commentsA)}（${mkPct(m.commentsLift, 1, true)}），直接提及 ${pair(m.directB, m.directA)}（${mkPct(m.directLift, 1, true)}）。`;
    if (m.lowSample) s2 += ' 绝对量较小，变化不宜过度解读。';
  }

  const themeBits: string[] = [];
  for (const theme of (m.feedback || []).slice(0, 2)) {
    if (!theme?.label) continue;
    themeBits.push(`${theme.label} ${Math.round(mkNum(theme.count) || 0).toLocaleString()} 条`);
  }
  let s3 = `关联评论关键词计数：${themeBits.length ? themeBits.join('、') : '暂无主题样本'}；该计数覆盖全部关联评论，不是活动专属评论。`;
  if (m.outcomeText.includes('下架')) s3 += ' 同期公开报道显示联名周边已下架，但关键词主题没有质量/破损类，存在漏检。';
  else if (m.outcomeText.includes('售罄')) s3 += ' 公开报道提到部分套餐售罄，供给信号需要与声量同屏解读。';

  let verdictText = '判定：混合型。声量有提升，但活动讨论的持续性还需更多窗口观察。';
  if (m.incomparable) verdictText = '判定：不可比。前 7 天没有活动笔记，份额变化与 lift 不能当活动效果。';
  else if (m.verdict.startsWith('讨论型')) verdictText = '判定：讨论型。声量与直接提及同步上升，活动机制值得复用；供给/履约抱怨需同步管理。';
  else if (m.verdict.startsWith('曝光型')) verdictText = '判定：曝光型。声量主要来自活动笔记，直接提及没有同步上升；若目标是引发讨论，应把活动信息做成评论钩子。';
  if (m.lowSample && !m.incomparable) verdictText += ' 样本量小，结论仅作方向性参考。';

  return {
    points: [
      { text: s1, evidence: ['S1'] },
      { text: s2, evidence: ['S2'] },
      { text: s3, evidence: ['S3'] },
      { text: verdictText, evidence: ['S1', 'S2', 'S3'] },
    ],
  };
}

function conclusionSection(metrics: ReturnType<typeof buildEventMetric>[], brand: string, publicEvents = 0): string {
  const brandLabel = escHtml(brand);
  const head = `<div class="mk-conclusions-head"><div><span class="mk-conclusions-kicker">结论摘要 · ${brandLabel}</span><h2>先看结论，再看数据</h2></div><span class="mk-conclusions-badge">描述性 · 无对照组</span></div>`;
  const openTag = `<section class="mk-conclusions" id="mk-conclusions" data-brand="${brandLabel}">`;

  if (!metrics.length) {
    let msg = `${brand}暂无样本内营销事件`;
    if (publicEvents) msg += `，只有 ${publicEvents} 个公开案例`;
    msg += '，缺少前后 7 天本地样本，无法生成对比结论。可展开下方事件卡片查看公开资料。';
    return `${openTag}${head}<p class="mk-conclusions-empty">${escHtml(msg)}</p></section>`;
  }

  const order: Record<string, number> = { 讨论型: 0, 曝光型: 1, 混合型: 2, 不可比: 3 };
  metrics = metrics.slice().sort((a, b) => {
    const oa = order[a.verdict.split('（')[0]] ?? 9;
    const ob = order[b.verdict.split('（')[0]] ?? 9;
    if (oa !== ob) return oa - ob;
    return (b.directRate || 0) - (a.directRate || 0);
  });

  const n = metrics.length;
  const discussion = metrics.filter((m) => m.verdict.startsWith('讨论型'));
  const liftText = (v: number | null) => (v !== null ? mkPct(v, 1, true) : '—');

  let total = '';
  if (n === 1) {
    const m = metrics[0];
    if (m.incomparable) {
      total = `${brand}这场活动前 7 天没有活动笔记（0/${Math.round(m.brandBefore)}），份额变化与 lift 是零基线结果，不能当活动效果；直接提及率 ${mkPct(m.directRate)}。`;
    } else {
      const change = `笔记日均 ${liftText(m.notesLift)}、直接提及 ${liftText(m.directLift)}、活动笔记份额 ${mkPp(m.shareDiff)}；直接提及率 ${mkPct(m.directRate)}。`;
      total = discussion.length ? `${brand}这场有样本活动实现了声量与直接讨论双升：${change}` : `${brand}这场活动${change}`;
      if (m.lowSample) total += ' 样本量小，结论仅作方向性参考。';
    }
    total += '活动声量不等于活动讨论。';
  } else {
    if (discussion.length === 1) {
      const best = discussion[0];
      total = `${brand} ${n} 场有样本活动中，只有一场实现声量与直接讨论双升：笔记日均 ${liftText(best.notesLift)}、直接提及 ${liftText(best.directLift)}、活动笔记份额 ${mkPp(best.shareDiff)}；直接提及率 ${mkPct(best.directRate)}。`;
    } else if (discussion.length > 1) {
      total = `${brand} ${n} 场有样本活动中，有 ${discussion.length} 场实现了声量与直接讨论双升。`;
    } else {
      total = `${brand} ${n} 场有样本活动中，没有一场实现声量与直接提及同步上升。`;
    }
    const others: string[] = [];
    for (const m of metrics) {
      if (discussion.includes(m)) continue;
      if (m.incomparable) others.push('一场因前 7 天零基线不可比');
      else if (m.directLift !== null) others.push(`一场直接提及 ${liftText(m.directLift)}`);
    }
    if (others.length) total += '其余：' + others.join('；') + '。';
    total += '活动声量不等于活动讨论。';
  }

  const themeBits = metrics
    .filter((m) => m.topTheme?.label)
    .map((m) => `${n === 1 ? '' : m.brand}「${m.topTheme.label}」${Math.round(mkNum(m.topTheme.count) || 0).toLocaleString()} 条`);
  let structure = themeBits.length
    ? (n === 1 ? `${brand}这场活动的主题结构：` : `${brand} ${n} 场的主题结构不同：`) + themeBits.join('；') + '。'
    : `${brand}的样本活动暂无主题样本。`;
  structure += '主题计数覆盖全部关联评论，不能直接当作活动专属讨论。';

  const riskBits: string[] = [];
  for (const m of metrics) {
    if (m.incomparable) {
      riskBits.push(`${m.brand}前 7 天活动笔记为 0（0/${Math.round(m.brandBefore)}），${mkPp(m.shareDiff)} 是零基线结果，不能当活动效果`);
    } else if (m.lowSample) {
      riskBits.push(`${m.brand}份额样本仅 ${Math.round(m.brandBefore)}→${Math.round(m.brandAfter)} 篇，结论只作方向性参考`);
    }
    if (m.outcomeText.includes('下架')) riskBits.push(`${m.brand}联名期间出现周边下架的公开报道，但反馈主题没有质量/破损类，存在漏检`);
    else if (m.outcomeText.includes('售罄')) riskBits.push(`${m.brand}公开报道提到部分套餐售罄，供给信号需与声量同屏解读`);
  }
  const risk = (riskBits.length ? riskBits.join('；') : `${brand}暂无明显风险信号，但仍需注意小样本与关键词口径`).replace(/[。；]+$/, '') + '。以上均为描述性判断，不构成因果结论。';

  const cardsHtml = [
    ['总判断', total],
    ['主题结构', structure],
    ['风险与不可比', risk],
  ]
    .map(([tag, text]) => `<article class="mk-conclusion"><span class="mk-conclusion-tag">${escHtml(tag)}</span><p>${escHtml(text)}</p></article>`)
    .join('');

  const rowsHtml = metrics
    .map((m) => {
      const typeLabel = MK_EVENT_TYPES[m.type] || m.type || '—';
      const notesLift = m.incomparable ? '—（零基线）' : mkPct(m.notesLift, 0, true);
      const directLift = m.directLift === null ? '—' : mkPct(m.directLift, 0, true);
      const share = m.incomparable ? '不可比' : mkPp(m.shareDiff);
      const themeText = m.topTheme?.label ? `${m.topTheme.label} ${Math.round(mkNum(m.topTheme.count) || 0).toLocaleString()}` : '—';
      let displayTitle = m.title;
      if (displayTitle.startsWith(m.brand)) displayTitle = displayTitle.slice(m.brand.length).replace(/^[ ×]+/, '');
      return `<tr><td><strong>${escHtml(m.brand)}</strong><small>${escHtml(displayTitle)}</small></td><td>${escHtml(typeLabel)}</td><td class="num">${escHtml(notesLift)}</td><td class="num">${escHtml(directLift)}</td><td class="num">${mkPct(m.directRate)}</td><td class="num">${escHtml(share)}</td><td>${escHtml(themeText)}</td><td><span class="mk-verdict ${m.tone}">${escHtml(m.verdict)}</span></td></tr>`;
    })
    .join('');

  const sampleBits = metrics.map((m) => `${m.brand} ${Math.round(m.brandBefore)}→${Math.round(m.brandAfter)} 篇`);
  let note = `份额样本：${sampleBits.join('，')}；无对照组、无显著性检验，以上为描述性判断。反馈主题为全部关联评论的关键词计数，非活动专属。`;
  if (publicEvents) note += `另有 ${publicEvents} 个公开案例（无本地样本）未纳入前后对比。`;

  return `${openTag}${head}<div class="mk-conclusions-grid">${cardsHtml}</div><div class="mk-conclusions-table"><table><thead><tr><th>事件</th><th>类型</th><th>笔记日均</th><th>直接提及日均</th><th>直接提及率</th><th>份额变化</th><th>主导主题</th><th>判定</th></tr></thead><tbody>${rowsHtml}</tbody></table></div><p class="mk-conclusions-note">${escHtml(note)}</p></section>`;
}

const MK_ENHANCE_CSS = `
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;500;600;700&family=Noto+Sans+SC:wght@300;400;500;600&display=swap');
${HARMONIZE_IFRAME_CSS}
body{background:#ffffff;color:var(--ink);font-family:"DM Sans","Noto Sans SC","PingFang SC","Microsoft YaHei",system-ui,sans-serif}
header{background:linear-gradient(135deg,#123326 0%,#164232 100%);padding:28px 28px 24px}
header .header-inner{position:relative;padding-right:320px;min-height:84px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start}
.enh-kicker{display:inline-block;background:rgba(168,237,189,.15);color:#a8edbd;font-size:11px;letter-spacing:.12em;font-weight:500;padding:3px 10px;border-radius:4px}
h1{font-family:"Noto Serif SC",serif;font-size:clamp(24px,3vw,34px);line-height:1.2;letter-spacing:-.02em;margin-top:10px}
header p{margin-top:8px;font-size:13.5px;color:#cfe4d6}
.enh-hero{position:absolute;right:0;top:50%;transform:translateY(-50%);text-align:right;font-size:12px;color:#a8c8b4;max-width:320px;line-height:1.7}
.enh-hero-label{display:block;letter-spacing:.12em;font-size:10px;color:#93bca3}
.enh-hero strong{display:block;font-family:"Noto Serif SC",serif;font-size:22px;line-height:1.35;color:#a8edbd;margin-top:4px}
.enh-hero span{display:block;margin-top:2px}
@media(max-width:900px){header{padding-top:24px}header .header-inner{padding-right:0;min-height:0}.enh-hero{display:none}}
.enh-nav{position:sticky;top:0;z-index:1000;display:flex;gap:24px;align-items:center;flex-wrap:nowrap;width:100%;max-width:100%;padding:2px 0 0;margin:0;background:rgba(255,255,255,.96);backdrop-filter:blur(10px);border:0;border-bottom:1px solid var(--line);overflow-x:auto}
.enh-nav[hidden]{display:none}
.enh-nav a{padding:14px 0 11px;font-size:13px;font-weight:500;color:var(--muted);text-decoration:none;white-space:nowrap;flex:0 0 auto;position:relative}
.enh-nav a:hover{color:var(--accent)}
.enh-nav a.active{color:var(--accent);font-weight:600}
.enh-nav a.active::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--accent);border-radius:2px 2px 0 0}
#report .card{background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;box-shadow:none;padding:28px 0 8px;margin:0}
#report .card h3{font-family:"Noto Serif SC",serif;font-size:20px;font-weight:600;color:var(--ink)}
#report .title-card{padding-top:30px}
#report .title-card h2{font-family:"Noto Serif SC",serif;font-size:28px;font-weight:600;line-height:1.3;letter-spacing:-.01em}
#report details.audit{border-top:1px solid var(--line);box-shadow:none;background:transparent;padding:24px 0}
#report .cols{gap:44px;align-items:start}
.enh-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0;margin:0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.enh-kpi{display:flex;flex-direction:column;gap:2px;padding:16px 22px;border-left:1px solid var(--line)}
.enh-kpi:first-child{border-left:0;padding-left:0}
.enh-kpi span{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:#7b8b81}
.enh-kpi strong{font-family:"Noto Serif SC",serif;font-size:30px;line-height:1.2;font-variant-numeric:tabular-nums;color:var(--accent);font-weight:600}
.enh-kpi small{font-size:11.5px;color:#8a998f}
#report .chart-area{position:relative;margin:16px 0 2px;padding:14px 16px 8px;background:var(--surface);border:1px solid var(--line);border-radius:14px}
#report .table-scroll,.mk-conclusions-table{margin-top:16px;padding:12px 16px 6px;background:var(--surface);border:1px solid var(--line);border-radius:14px;box-sizing:border-box}
.mk-conclusions{margin:0;padding:36px 0 32px;border-bottom:1px solid var(--line)}
.mk-conclusions::before{content:"01 · 营销结论";display:block;font-size:10px;font-weight:500;letter-spacing:.3em;color:var(--accent);margin-bottom:10px}
.mk-conclusions-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:16px}
.mk-conclusions-kicker{display:none}
.mk-conclusions h2{margin:0;font-family:"Noto Serif SC",serif;font-size:32px;font-weight:600;line-height:1.25;color:var(--ink)}
.mk-conclusions-badge{font-size:11px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);color:var(--muted);white-space:nowrap;margin-top:8px}
.mk-conclusions-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:20px 0;margin-top:16px}
.mk-conclusion{padding:0 26px;border-left:1px solid var(--line)}
.mk-conclusion:first-child{padding-left:0;border-left:0}
.mk-conclusion-tag{font-size:10px;font-weight:500;color:#7b8b81;letter-spacing:.12em}
.mk-conclusion p{margin:8px 0 0;font-size:13px;line-height:1.75;color:var(--muted)}
.mk-conclusions-table{margin-top:22px;overflow-x:auto}
.mk-conclusions-table table{width:100%;border-collapse:collapse;font-size:12.5px}
.mk-conclusions-table th{text-align:left;font-weight:500;color:#7b8b81;padding:9px 10px;border-bottom:1px solid var(--line);font-size:11px;white-space:nowrap}
.mk-conclusions-table td{padding:11px 10px;border-top:1px solid #e6ece6;color:var(--ink);vertical-align:top}
.mk-conclusions-table td.num{white-space:nowrap;font-variant-numeric:tabular-nums}
.mk-conclusions-table td small{display:block;margin-top:2px;font-size:11px;color:#8a998f}
.mk-verdict{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap}
.mk-verdict.talk{background:var(--mint);color:var(--accent)}
.mk-verdict.expo{background:#fbf0da;color:#8a641f}
.mk-verdict.none{background:#eef1ec;color:#6f7d74}
.mk-conclusions-note{margin:12px 0 0;font-size:11.5px;line-height:1.7;color:#8a998f}
.mk-conclusions-empty{padding:14px 0;border-top:1px solid var(--line);font-size:13px;line-height:1.7;color:var(--muted)}
@media(max-width:900px){.mk-conclusions-grid{grid-template-columns:1fr}.mk-conclusion{padding:14px 0;border-left:0;border-top:1px solid var(--line)}.mk-conclusion:first-child{border-top:0}}
@media(max-width:760px){.enh-kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.enh-kpi:nth-child(odd){border-left:0;padding-left:0}}
`;

const MK_ENHANCE_JS = `
(function(){
  var report=document.getElementById('report');
  var main=document.querySelector('main.wrap');
  var headerInner=document.querySelector('header .header-inner');
  if(!report||!main)return;
  var data=null,dataNode=document.getElementById('report-data');
  if(dataNode){try{data=JSON.parse(dataNode.textContent)}catch(e){}}
  var events=new Map();
  if(data&&data.events)data.events.forEach(function(ev){events.set(ev.id,ev)});
  var fmt=new Intl.NumberFormat('zh-CN');
  var pct=new Intl.NumberFormat('zh-CN',{style:'percent',maximumFractionDigits:1});
  function el(tag,cls,text){var n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  if(headerInner&&!headerInner.querySelector('.enh-kicker')){
    headerInner.insertBefore(el('span','enh-kicker','Module 4 · 营销分析'),headerInner.firstChild);
  }
  var hero=el('div','enh-hero');
  if(headerInner)headerInner.appendChild(hero);
  function activeEvent(){
    var btn=document.querySelector('.event-button[aria-pressed="true"]');
    return btn?events.get(btn.dataset.eventId)||null:null;
  }
  function updateHero(){
    var pick=document.getElementById('brand');
    var name=pick?pick.value:'';
    var rep=data&&data.brand_reports?data.brand_reports[name]:null;
    var range=!data?.initialBrand&&data?.audit?.notes?data.audit.notes.date_range:null;
    var parts=[];
    if(rep)parts.push(rep.event_count+' 个事件',rep.sample_event_count+' 个有样本');
    if(range&&range.length)parts.push(range[0]+' 至 '+range[range.length-1]);
    hero.replaceChildren(el('span','enh-hero-label','当前品牌'),el('strong',null,name||'—'),el('span',null,parts.join(' · ')));
  }
  function buildKpis(){
    var old=report.querySelector(':scope > .enh-kpis');
    if(old)old.remove();
    var ev=activeEvent();
    if(!ev||ev.evidence!=='sample'||!ev.counts)return;
    var c=ev.counts,sh=ev.note_share_7d,cells=[];
    var peak=ev.peak&&ev.peak.notes;
    if(c.notes!=null)cells.push({label:'样本笔记',value:fmt.format(c.notes),sub:peak?'峰值 '+peak.date+' · '+fmt.format(peak.count)+' 篇':'事件期样本'});
    if(c.comments!=null)cells.push({label:'关联评论',value:fmt.format(c.comments),sub:'含正文 '+fmt.format(c.comment_texts||0)+' 条'});
    var de=ev.comment_evidence;
    if(c.direct_comments!=null)cells.push({label:'直接提及评论',value:fmt.format(c.direct_comments),sub:de?'活动笔记内 '+fmt.format(de.direct_in_linked||0)+' 条':'正文命中活动词'});
    if(sh&&sh.difference_pp!=null){
      var d=sh.difference_pp;
      cells.push({label:'讨论份额变化',value:(d>0?'+':'')+d.toFixed(1)+' pp',sub:pct.format(sh.before.share)+' → '+pct.format(sh.after.share)});
    }
    if(!cells.length)return;
    var kpi=el('div','enh-kpis');
    cells.forEach(function(cell){
      var box=el('div','enh-kpi');
      box.append(el('span',null,cell.label),el('strong',null,cell.value),el('small',null,cell.sub));
      kpi.append(box);
    });
    var title=report.querySelector(':scope > .title-card');
    if(title)title.after(kpi);else report.prepend(kpi);
  }
  var b64Decoder=new TextDecoder();
  function decodeB64(value){return b64Decoder.decode(Uint8Array.from(atob(value),function(c){return c.charCodeAt(0)}));}
  function applyBrandConclusions(){
    if(!data||!data.mk_conclusions)return;
    var pick=document.getElementById('brand');
    var node=document.querySelector('.mk-conclusions');
    if(!pick||!node||node.getAttribute('data-brand')===pick.value)return;
    var encoded=data.mk_conclusions[pick.value];
    if(!encoded)return;
    var holder=document.createElement('div');
    holder.innerHTML=decodeB64(encoded);
    var fresh=holder.querySelector('.mk-conclusions');
    if(fresh)node.replaceWith(fresh);
  }
  function updateFilteredConclusion(){
    var node=document.getElementById('mk-filtered-conclusion');
    if(!node)return;
    var ev=activeEvent();
    var labels={notes:'活动笔记',comments:'关联评论',direct_comments:'直接提及评论'};
    var changes=[];
    for(var kind of data.availableKinds){
      var p=ev?.periods?.[kind];
      if(p?.average_before!=null && p.average_after!=null){
        changes.push(labels[kind]+'日均 '+p.average_before.toFixed(2)+' → '+p.average_after.toFixed(2));
      }
    }
    node.hidden=ev?.evidence!=='sample';
    if(node.hidden)return;
    var text=changes.length ? changes.join('，')+'。这些变化描述当前样本。' : '当前筛选缺少完整的前后 7 天观测，仍可查看已观察到的日期和原文。';
    node.replaceChildren(el('h2',null,'筛选后的复盘结论'),el('p',null,text));
  }
  var pick=document.getElementById('brand');
  if(pick){pick.addEventListener('change',applyBrandConclusions);}
  function enhance(){
    buildKpis();
    applyBrandConclusions();
    updateFilteredConclusion();
    updateHero();
  }
  new MutationObserver(function(records){
    if(records.some(function(record){
      return Array.from(record.addedNodes).some(function(node){return node.nodeType===1&&!node.classList.contains('enh-kpis');});
    }))setTimeout(enhance,40);
  }).observe(report,{childList:true});
  enhance();
})();
`;

export function getEnhancedMarketingHtml(store: DataStore, filters?: FilterParams): string {
  const raw = readTextFile('modules/marketing/output/marketing_report.html');
  if (!raw) return '<p>营销复盘报告未找到。</p>';

  const md = store.marketingData;
  if (!md || !Array.isArray(md.events)) return raw;

  const payload = `<style data-mk-enhance="1">${MK_ENHANCE_CSS}</style><script>${MK_ENHANCE_JS}</script>`;
  if (filters) return attachMarketingFilters(raw, store, filters).replace('</body>', () => payload + '</body>');

  const metrics: ReturnType<typeof buildEventMetric>[] = [];
  const publicCounts: Record<string, number> = {};
  const brands: string[] = [];

  for (const ev of md.events) {
    const brand = ev.brand || '—';
    if (!brands.includes(brand)) brands.push(brand);
    if (ev.evidence === 'public') publicCounts[brand] = (publicCounts[brand] || 0) + 1;
    if (ev.evidence !== 'sample' || !ev.counts || !ev.periods) continue;
    metrics.push(buildEventMetric(ev));
  }

  const aiMap: Record<string, any> = {};
  for (const m of metrics) {
    if (m.id) aiMap[m.id] = buildEventPoints(m);
  }

  const byBrand = new Map<string, ReturnType<typeof buildEventMetric>[]>();
  for (const m of metrics) {
    if (!byBrand.has(m.brand)) byBrand.set(m.brand, []);
    byBrand.get(m.brand)!.push(m);
  }

  const variants: Record<string, string> = {};
  for (const brand of brands) {
    variants[brand] = conclusionSection(byBrand.get(brand) || [], brand, publicCounts[brand] || 0);
  }
  const defaultBrand = md.events[0]?.brand || brands[0];
  const preamble = variants[defaultBrand] || variants[brands[0]] || '';

  const encoded: Record<string, string> = {};
  for (const [b, sec] of Object.entries(variants)) {
    encoded[b] = Buffer.from(sec, 'utf-8').toString('base64');
  }

  let out = raw;
  out = out.replace(/(<script[^>]*id="report-data"[^>]*>)([\s\S]*?)(<\/script>)/, (m, pre, body, post) => {
    try {
      const parsed = JSON.parse(body);
      for (const ev of parsed.events || []) {
        if (aiMap[ev.id]) ev.ai = aiMap[ev.id];
      }
      parsed.mk_conclusions = encoded;
      return pre + JSON.stringify(parsed).replace(/<\//g, '<\\/') + post;
    } catch {
      return m;
    }
  });

  if (preamble && out.includes('<main class="wrap">')) {
    out = out.replace('<main class="wrap">', '<main class="wrap">' + preamble);
  }

  return out.includes('</body>') ? out.replace('</body>', payload + '</body>') : out + payload;
}

function attachMarketingFilters(raw: string, store: DataStore, filters: FilterParams): string {
  const filtered = buildFilteredMarketing(store, filters);
  const archive = filtered.archivedEvents.length ? `<details class="card audit"><summary>所选品牌的历史公开案例</summary><ul>${filtered.archivedEvents.map((event) => {
    const node = event.nodes[0];
    const link = node && /^https?:\/\//i.test(node.url)
      ? ` · <a href="${escHtml(node.url)}" target="_blank" rel="noopener noreferrer">${escHtml(node.source)}</a>` : '';
    return `<li>${escHtml(event.date)} · ${escHtml(event.title)}${link}</li>`;
  }).join('')}</ul></details>` : '';
  const data = JSON.stringify({ ...filtered, audit: store.marketingData.audit }).replace(/</g, '\\u003c');
  return raw
    .replace(/(<script[^>]*id="report-data"[^>]*>)[\s\S]*?(<\/script>)/, (_match, open, close) => open + data + close)
    .replace('<div class="toolbar">', '<div class="toolbar" style="display:none">')
    .replace('<div id="brand-overview"></div>', '<section id="mk-filtered-conclusion" class="mk-conclusions" hidden></section><div id="brand-overview"></div>')
    .replace('<div id="report"></div>', () => '<div id="report"></div>' + archive)
    .replace("let metric = 'notes';", 'const metricKinds = data.availableKinds;\nconst firstMetric = metricKinds[0];\nlet metric = firstMetric;')
    .replaceAll("metric='notes'", 'metric=firstMetric')
    .replaceAll(/for\s*\(const \[kind,label\] of Object\.entries\((kindName|switchName)\)\)\s*\{/g,
      '$&\n    if (!metricKinds.includes(kind)) continue;')
    .replace('这个品牌暂无已纳入的营销事件。', '当前日期与该品牌已纳入的事件观察期没有重合。可调整顶部品牌或时间窗口。')
    .replace('上线前后各取 7 天，上线日单列。各天有同品牌样本或已知采集日历时，计算差值和日均。',
      '上线前后各取 7 天，上线日单列。当前筛选覆盖完整前后窗口且每天有同品牌样本时，计算差值和日均。')
    .replace("body.append(cellRow([label,...columns,periods.difference > 0 ? '+'+valueText(periods.difference) : valueText(periods.difference)]));",
      `const change = element('div', periods.difference > 0 ? '+'+valueText(periods.difference) : valueText(periods.difference));
    if (periods.difference != null) {
      const base = periods.before.count;
      const lift = base ? 100 * periods.difference / base : null;
      change.append(element('small', lift === null ? '基期为 0，仅展示绝对差' : (lift > 0 ? '+' : '') + lift.toFixed(1) + '%'));
    }
    body.append(cellRow([label,...columns,change]));`)
    .replace('活动笔记和品牌总笔记使用同一品牌归属口径。', '分子和分母均按数据底座主品牌统计。')
    .replace('按品牌归属统计样本', '按数据底座主品牌统计样本')
    .replace('数据口径与导入结果', '原始营销语料与采集核对')
    .replace('second.append(metricsTable(event),feedbackCard(event));',
      "second.append(metricsTable(event)); if (metricKinds.includes('comments')) second.append(feedbackCard(event));")
    .replace('report.replaceChildren(title,grid,attentionCard(event),second,brandCard(event));',
      `report.replaceChildren(title,grid);
  if (metricKinds.includes('notes')) report.append(attentionCard(event));
  report.append(second);
  if (event.brands.length > 1) report.append(brandCard(event));`)
    .replace(/notice\.textContent = \{[\s\S]*?\}\[data\.mode\];/,
      'notice.textContent = data.filterLabel + "。活动数据使用消费者样本，并随顶部筛选重算。";');
}
