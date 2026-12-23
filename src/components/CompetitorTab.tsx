import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import dashboardStyles from '../styles.css?inline';
import { FilterState } from '../types';
import { PlotlyChart } from './PlotlyChart';

interface CompetitorTabProps {
  filters: FilterState;
}

interface BrandMetric {
  brand: string;
  vol: number;
  notes: number;
  comments: number;
  validDocs: number;
  share: number;
  dims: Record<string, { n: number; pos: number; neg: number; neu: number; rate: number }>;
}

interface CompetitorData {
  totalVol: number;
  brandMetrics: BrandMetric[];
  aspectOrder: string[];
  pairs: Array<{
    pair_id: string;
    doc_id: string;
    sentence: string;
    brand_a: string;
    brand_b: string;
    dimension: string;
    winner: string;
    confidence: number;
    source: string;
  }>;
  scopedPairs: any[];
  edges: Array<{
    source_brand: string;
    target_brand: string;
    weight: number;
    doc_count: number;
    evidence_doc_ids: string;
  }>;
  aspectNet: Array<{
    brand: string;
    aspect: string;
    mentions: number;
    net: number;
    others_avg: number;
    reliable: boolean;
  }>;
  opinionsCount: number;
  sampleOpinions: Array<{
    doc_id: string;
    brand: string;
    dimension: string;
    sentiment: string;
    evidence: string;
    doc_type: string;
    date: string;
  }>;
}

const reviewedPreference: Record<string,string> = {"P001": "a", "P002": "b", "P003": "b", "P004": "a", "P006": "a", "P007": "b", "P013": "b", "P015": "a", "P016": "a", "P017": "a"};

const DIM_KEYS = ['口味', '价格', '健康'] as const;

const brandColors: Record<string, string> = {
  '一点点': '#8bbbea', '蜜雪冰城': '#f7a17d', '喜茶': '#7dc9a5',
  '霸王茶姬': '#e9cc80', '茉莉奶白': '#c4a1d5',
};
const brandColor = (brand: string) => brandColors[brand] ?? '#798880';

type Slots = Record<'hero' | 'position' | 'reputation' | 'choices' | 'opinions', HTMLDivElement>;

export const CompetitorTab: React.FC<CompetitorTabProps> = ({ filters }) => {
  const [frame, setFrame] = useState<HTMLIFrameElement | null>(null);
  const [slots, setSlots] = useState<Slots | null>(null);

  useEffect(() => {
    const doc = frame?.contentDocument;
    if (!frame || !doc) return;
    const targets = {} as Slots;
    for (const key of ['hero', 'position', 'reputation', 'choices', 'opinions'] as const) {
      targets[key] = doc.createElement('div');
      targets[key].dataset.systemSection = key;
    }
    const style = doc.createElement('style');
    style.textContent = `
      @scope ([data-system-section]) { ${dashboardStyles} }
      html, body { background:#fff; overflow-y: clip; min-height: 0; }
      .analysis-section table thead th, [data-system-section] table thead th { background:#deeee7; color:#174936; border-bottom:2px solid #a3c8b6 }
      [data-system-section] .comp-grid-2 {grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr))}
      [data-system-section] .comp-chart-box {min-width:0; background:white; border:1px solid #dbe6df; border-radius:12px}
      [data-system-section] .comp-chart-title {color:#20533f; border-left:4px solid #7dc9a5; padding-left:10px}
      [data-system-section] .filter-toggle.active {background:#20533f;color:white}
      [data-system-section="hero"] {color:white;padding-bottom:1.4rem}
      [data-system-section] .comp-section {margin-top:1rem}
      [data-system-section] .comp-card-col {background:linear-gradient(145deg,#f3f9f6,#fff);border:1px solid #d6e6dd;border-radius:14px;padding:1.1rem}
      [data-system-section] .comp-cards-3 {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:16px;border:0;padding:0;margin:18px 0;overflow:visible}
      [data-system-section] .comp-cards-3 > .comp-card-col {box-sizing:border-box;min-width:0;width:auto;height:auto;margin:0;padding:18px;border:1px solid #d6e6dd;overflow-wrap:anywhere}
      [data-system-section] .comp-card-col strong {color:#194d38;font-variant-numeric:tabular-nums}
    `;
    doc.head.append(style);
    targets.hero.className = 'wrap';
    doc.querySelector('.hero')?.append(targets.hero);
    const placeSections = () => {
      for (const key of ['position', 'reputation', 'choices', 'opinions'] as const) {
        const section = doc.getElementById(key === 'opinions' ? 'reputation' : key);
        if (section && targets[key].parentElement !== section) section.append(targets[key]);
      }
    };
    placeSections();
    // The report rebuilds its sections when the view or filters change.
    const observer = new MutationObserver(placeSections);
    const results = doc.getElementById('brand-result');
    if (results) observer.observe(results, { childList: true });
    const resize = new ResizeObserver(() => {
      frame.style.height = Math.ceil(doc.body.getBoundingClientRect().height) + 'px';
    });
    resize.observe(doc.body);
    setSlots(targets);
    return () => {
      resize.disconnect();
      observer.disconnect();
      style.remove();
      Object.values(targets).forEach(node => node.remove());
    };
  }, [frame]);

  return <>
    <iframe title="商品与品牌竞品分析" src="/api/modules/competitor/html"
      scrolling="no" onLoad={event => setFrame(event.currentTarget)}
      style={{ display: 'block', width: '100%', height: 700, border: 0 }} />
    {slots && <BrandComparison filters={filters} slots={slots} />}
  </>;
};

const BrandComparison: React.FC<CompetitorTabProps & { slots: Slots }> = ({ filters, slots }) => {
  const [data, setData] = useState<CompetitorData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [focusBrand, setFocusBrand] = useState<string>(filters.mainBrand);
  const [quoteLimit, setQuoteLimit] = useState(10);
  const [polarity, setPolarity] = useState('全部');
  const [dimFilter, setDimFilter] = useState<string>('全部');

  useEffect(() => {
    slots.hero.ownerDocument.dispatchEvent(new CustomEvent('competitor:scope', { detail: filters }));
    setFocusBrand(filters.mainBrand);
  }, [filters, slots]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    fetch('/api/competitor/data', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(filters),
    })
      .then((r) => {
        if (!r.ok) throw new Error('load error');
        return r.json();
      })
      .then((d) => {
        if (active) {
          setData(d);
          setLoading(false);
        }
      })
      .catch(() => {
        if (active) {
          setError('竞品数据加载失败，请稍后重试。');
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [filters]);

  const rankedByDim = useMemo(() => {
    if (!data) return {};
    const out: Record<string, BrandMetric[]> = {};
    for (const d of DIM_KEYS) {
      out[d] = data.brandMetrics
        .filter((r) => (r.dims[d]?.n || 0) > 0)
        .sort((a, b) => b.dims[d].rate - a.dims[d].rate);
    }
    return out;
  }, [data]);

  const radarData = useMemo(() => {
    if (!data) return [];
    const dims = ['口味', '价格', '健康', '包装', '服务', '门店', '营销', '品牌'];
    const scope = [filters.mainBrand, ...filters.competitors];
    const selected = data.brandMetrics.filter((b) => scope.includes(b.brand) || b.brand === focusBrand);
    const list = selected.length ? selected : data.brandMetrics;
    return list.map((b, index) => {
      const vals = dims.map((d) => b.dims[d]?.n ? Number((b.dims[d].rate * 100).toFixed(1)) : null);
      return {
        type: 'scatterpolar',
        mode: 'lines+markers',
        marker: { size: b.brand === focusBrand ? 8 : 6, symbol: ['circle','square','diamond','triangle-up','cross'][index % 5], line: {color:'#40584b',width:1} },
        customdata: [...dims,dims[0]].map(dim=>b.dims[dim]?.n ?? 0),
        hovertemplate: '%{theta}：%{r:.1f}% · %{customdata} 条评价<extra>'+b.brand+'</extra>',
        r: [...vals, vals[0]],
        theta: [...dims, dims[0]],
        name: b.brand,
        line: { color: brandColor(b.brand), width: b.brand === focusBrand ? 4 : 2.5, dash: b.brand === focusBrand ? 'solid' : ['dash','dot','dashdot'][index % 3] },
        fill: b.brand === focusBrand ? 'toself' : 'none',
        fillcolor: `rgba(${parseInt(brandColor(b.brand).slice(1, 3), 16)}, ${parseInt(brandColor(b.brand).slice(3, 5), 16)}, ${parseInt(brandColor(b.brand).slice(5), 16)}, 0.12)`,
      };
    });
  }, [data, filters.mainBrand, filters.competitors, focusBrand]);

  const networkData = useMemo(() => {
    if (!data) return { traces: [], annotations: [] };
    const nodes = data.brandMetrics.map(b => b.brand);
    const wins = new Map(nodes.map(brand => [brand, 0]));
    for (const pair of data.scopedPairs) {
      const direction = reviewedPreference[pair.pair_id];
      const winner = direction === 'a' ? pair.brand_a : direction === 'b' ? pair.brand_b : null;
      if (winner) wins.set(winner, (wins.get(winner) ?? 0) + 1);
    }
    const strength = (brand: string) => Math.sqrt((wins.get(brand) ?? 0) / Math.max(1, ...wins.values()));
    const pos: Record<string, [number, number]> = {};
    nodes.forEach((n, i) => {
      const angle = (2 * Math.PI * i) / nodes.length;
      pos[n] = [Math.cos(angle), Math.sin(angle)];
    });
    const maxW = Math.max(...data.edges.map((e) => e.weight), 0.001);
    const traces: any[] = [];
    const annotations: any[] = [];
    for (const e of data.edges) {
      const [x0, y0] = pos[e.source_brand];
      const [x1, y1] = pos[e.target_brand];
      traces.push({
        type: 'scatter',
        x: [x0, x1],
        y: [y0, y1],
        mode: 'lines',
        line: { width: 1.5 + (4.5 * e.weight) / maxW, color: brandColor(e.source_brand) },
        hoverinfo: 'text',
        text: `${e.source_brand} → ${e.target_brand}（${e.doc_count} 篇来源文档）`,
        showlegend: false,
      });
      annotations.push({
        x: x1,
        y: y1,
        ax: x0,
        ay: y0,
        xref: 'x',
        yref: 'y',
        axref: 'x',
        ayref: 'y',
        showarrow: true,
        arrowhead: 2,
        arrowsize: 1.05,
        arrowwidth: 1.5,
        arrowcolor: brandColor(e.source_brand),
        text: '',
      });
    }
    traces.push({
      type: 'scatter',
      x: nodes.map((n) => pos[n][0]),
      y: nodes.map((n) => pos[n][1]),
      mode: 'markers+text',
      text: nodes.map(n => n + ' · ' + wins.get(n) + ' 条'),
      textposition: 'top center',
      textfont: { family: 'DM Sans, Noto Sans SC', size: nodes.map(n => 12 + 4 * strength(n)), color: '#17231d' },
      marker: {
        size: nodes.map(n => 15 + 28 * strength(n)),
        line: { color: '#174936', width: nodes.map(n => n === focusBrand ? 3 : 0) },
        color: nodes.map(brandColor),
      },
      hoverinfo: 'text',
      showlegend: false,
    });
    return { traces, annotations };
  }, [data, focusBrand]);

  if (loading) {
    return (
      <div className="skeleton-box">
        <div className="skeleton-line" style={{ width: '28%', height: 22 }} />
        <div className="skeleton-line" style={{ width: '100%', height: 84 }} />
        <div className="skeleton-line" style={{ width: '100%', height: 320 }} />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="comp-page" style={{ padding: 32 }}>
        <p style={{ color: '#b91c1c', margin: 0 }}>{error || '暂无竞品分析数据。'}</p>
      </div>
    );
  }

  const cur = data.brandMetrics.find((b) => b.brand === focusBrand) || data.brandMetrics[0];
  const pct = (r: number) => `${(r * 100).toFixed(1)}%`;

  const dimensions = dimFilter === '全部' ? Object.values(cur.dims) : [cur.dims[dimFilter]].filter(Boolean);
  const totals = dimensions.reduce((t, d) => ({pos:t.pos+d.pos, neg:t.neg+d.neg, neu:t.neu+d.neu, n:t.n+d.n}), {pos:0,neg:0,neu:0,n:0});
  const matches = data.sampleOpinions.filter(o => o.brand === focusBrand &&
    (dimFilter === '全部' || o.dimension === dimFilter) && (polarity === '全部' || o.sentiment === polarity));
  const filteredOpinions = matches.slice(0, quoteLimit);

  const pairRows = data.scopedPairs.filter(p => reviewedPreference[p.pair_id])
    .map(p => ({...p,winner:reviewedPreference[p.pair_id],dimension:p.pair_id==='P004'?'价格':p.dimension}));

  return (
    <>
      {createPortal(<div>
          <div style={{ fontSize: 13, color: '#cfe4d6' }} className="tabular">
            当前聚焦：{cur.brand} · 对比 {data.brandMetrics.length - 1} 品牌
          </div>
        <div className="comp-hero-stats">
          <div className="comp-hero-stat">
            <span>所选品牌讨论量</span>
            <strong>{data.totalVol.toLocaleString()}</strong>
          </div>
          <div className="comp-hero-stat">
            <span>{cur.brand} · 组内讨论占比</span>
            <strong>{pct(cur.share)}</strong>
          </div>
          <div className="comp-hero-stat">
            <span>方面评价条目</span>
            <strong>{data.opinionsCount.toLocaleString()}</strong>
          </div>
          <div className="comp-hero-stat">
            <span>直接比较证据</span>
            <strong>{data.pairs.length.toLocaleString()}</strong>
          </div>
        </div>
      </div>, slots.hero)}
      {createPortal(
        <section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">01. 核心结论</div>
              <h3>竞品对比结论与三维度排行</h3>
            </div>
          </div>
          <div className="comp-cards-3">
            {DIM_KEYS.map((dim) => {
              const sorted = rankedByDim[dim] || [];
              const rankIdx = sorted.findIndex((r) => r.brand === cur.brand);
              const rank = rankIdx >= 0 ? rankIdx + 1 : '—';
              const s = cur.dims[dim];
              const best = sorted[0];
              const second = sorted[1];
              const worst = sorted[sorted.length - 1];
              let desc = '当前时间窗口暂无足够样本。';
              if (sorted.length >= 2 && s?.n) {
                if (rank === 1 && second) {
                  desc = `${cur.brand}以 ${pct(s.rate)} 居首，领先次高的${second.brand} ${((s.rate - second.dims[dim].rate) * 100).toFixed(1)}pp；${worst.brand} ${pct(worst.dims[dim].rate)} 居末。`;
                } else if (cur.brand === worst?.brand) {
                  desc = `${best.brand}以 ${pct(best.dims[dim].rate)} 居首，${cur.brand}以 ${pct(s.rate)} 居末，相差 ${((best.dims[dim].rate - s.rate) * 100).toFixed(1)}pp。`;
                } else if (best && worst) {
                  desc = `${best.brand}以 ${pct(best.dims[dim].rate)} 居首，${cur.brand}低于榜首 ${((best.dims[dim].rate - s.rate) * 100).toFixed(1)}pp；${worst.brand} ${pct(worst.dims[dim].rate)} 居末。`;
                }
              }
              return (
                <div className="comp-card-col" key={dim}>
                  <span>
                    {dim}正面率 · 排名第 {rank}/{sorted.length}
                  </span>
                  <strong>{s?.n ? pct(s.rate) : "暂无评价"}</strong>
                  <p>{desc}</p><small>{cur.brand} · {s?.n || 0} 条方面评价</small>
                </div>
              );
            })}
          </div>

        </section>, slots.position)}
      {createPortal(<section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">02. 结构对比</div>
              <h3>所选品牌的方面正面率对照</h3>
            </div>
          </div>
          <div>
            <div className="comp-chart-box">
              <span className="comp-chart-title">方面正面率雷达（主品牌与所选竞品）</span>
              <PlotlyChart
                data={radarData}
                layout={{
                  height: 440,
                  margin: { l: 52, r: 52, t: 35, b: 75 },
                  paper_bgcolor: '#ffffff',
                  polar: { angularaxis: {tickfont:{size:14,color:'#203c30'}}, radialaxis: { range: [0, 100], dtick:25, ticksuffix: '%',gridcolor:'#c3d5ca' } },
                  legend: { orientation: 'h', y: -0.12 },
                }}
              />
            </div>


          </div>
        </section>, slots.reputation)}
      {createPortal(<section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">03. 比较证据</div>
              <h3>所选品牌的直接比较与替代关系（{pairRows.length} 条明确偏好）</h3>
            </div>
          </div>
            <div className="comp-chart-box">
              <span className="comp-chart-title">节点越大，明确胜出条数越多；箭头表示改喝方向</span>
              <PlotlyChart
                data={networkData.traces}
                layout={{
                  height: 360,
                  margin: { l: 20, r: 20, t: 20, b: 20 },
                  paper_bgcolor: '#ffffff',
                  plot_bgcolor: '#ffffff',
                  xaxis: { visible: false, range: [-1.65, 1.65] },
                  yaxis: { visible: false, range: [-1.65, 1.65] },
                  annotations: networkData.annotations,
                }}
              />
            </div>
          {pairRows.length === 0 ? (
            <div className="notice-info">当前筛选条件下暂无直接比较句证据。</div>
          ) : (
            <div className="data-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>编号</th>
                    <th>对比品牌</th>
                    <th>维度</th>
                    <th>判定结果</th>
                    <th>原句证据</th>
                  </tr>
                </thead>
                <tbody>
                  {pairRows.map((p) => {
                    const winLabel =
                      p.winner === 'a'
                        ? `${p.brand_a} 胜出`
                        : p.winner === 'b'
                        ? `${p.brand_b} 胜出`
                        : p.winner === 'tie'
                        ? '评价平手'
                        : '未分胜负';
                    const cls = p.winner === 'a' || p.winner === 'b' ? 'status-pos' : 'status-neu';
                    return (
                      <tr key={p.pair_id}>
                        <td className="mono-num">{p.pair_id}</td>
                        <td style={{ whiteSpace: 'nowrap' }}>
                          {p.brand_a} / {p.brand_b}
                        </td>
                        <td style={{ whiteSpace: 'nowrap' }}>{p.dimension}</td>
                        <td>
                          <span className={`status-mark ${cls}`}>{winLabel}</span>
                        </td>
                        <td>{p.sentence}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>, slots.choices)}
      {createPortal(<section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">04. 原声抽样</div>
              <h3>{focusBrand} · 分维度方面原声</h3>
            </div>
            <div className="filter-toggle-group" role="group" aria-label="维度过滤">
              {['全部', ...Object.keys(cur.dims)].map((d) => (
                <button
                  key={d}
                  type="button"
                  className={`filter-toggle ${dimFilter === d ? 'active' : ''}`}
                  onClick={() => setDimFilter(d)}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>
          <p aria-live="polite">{dimFilter} · 共 {totals.n} 条方面评价　{([['正面',totals.pos],['中性',totals.neu],['负面',totals.neg]] as const).map(([name,n]) => <span key={name} style={{marginRight:16}}>{name} <b>{totals.n ? pct(n/totals.n) : '—'}</b>（{n} 条）</span>)}</p>
          <div className="filter-toggle-group" style={{marginBottom:16}}>
            <label>评价倾向 <select value={polarity} onChange={e=>setPolarity(e.target.value)}><option>全部</option><option value="pos">正面</option><option value="neu">中性</option><option value="neg">负面</option></select></label>
            <label>显示条数 <select value={quoteLimit} onChange={e=>setQuoteLimit(Number(e.target.value))}>{[5,10,20,50,100].map(n=><option key={n} value={n}>{n} 条</option>)}</select></label>
            <small aria-live="polite">显示 {filteredOpinions.length} / {matches.length} 条去重原声 · 最近优先</small>
          </div>
          {filteredOpinions.length === 0 ? (
            <div className="notice-info">
              {focusBrand} 在当前维度和倾向下没有匹配原声。
            </div>
          ) : (
            <div className="data-table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>维度</th>
                    <th>情感倾向</th>
                    <th>日期</th>
                    <th>原文片段</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredOpinions.map((op, i) => (
                    <tr key={`${op.doc_id}-${i}`}>
                      <td style={{ whiteSpace: 'nowrap' }}>{op.dimension}</td>
                      <td>
                        <span
                          className={`status-mark ${
                            op.sentiment === 'pos'
                              ? 'status-pos'
                              : op.sentiment === 'neg'
                              ? 'status-neg'
                              : 'status-neu'
                          }`}
                        >
                          {op.sentiment === 'pos' ? '正面' : op.sentiment === 'neg' ? '负面' : '中性'}
                        </span>
                      </td>
                      <td className="mono-num" style={{ whiteSpace: 'nowrap' }}>
                        {op.date}
                      </td>
                      <td>{op.evidence}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>, slots.opinions)}
    </>
  );
};
