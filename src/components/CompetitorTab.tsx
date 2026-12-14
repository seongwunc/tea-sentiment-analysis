import React, { useEffect, useMemo, useState } from 'react';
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

const DIM_KEYS = ['口味', '价格', '健康'] as const;

export const CompetitorTab: React.FC<CompetitorTabProps> = ({ filters }) => {
  const [data, setData] = useState<CompetitorData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [focusBrand, setFocusBrand] = useState<string>(filters.mainBrand);
  const [dimFilter, setDimFilter] = useState<string>('全部');

  useEffect(() => {
    setFocusBrand(filters.mainBrand);
  }, [filters.mainBrand]);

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
    const selected = data.brandMetrics.filter((b) => scope.includes(b.brand));
    const list = selected.length ? selected : data.brandMetrics;
    const colors = ['#164232', '#b91c1c', '#2563eb', '#b45309', '#6d28d9'];
    return list.map((b, idx) => {
      const vals = dims.map((d) => Number(((b.dims[d]?.rate || 0) * 100).toFixed(1)));
      return {
        type: 'scatterpolar',
        r: [...vals, vals[0]],
        theta: [...dims, dims[0]],
        name: b.brand,
        line: { color: colors[idx % colors.length], width: b.brand === focusBrand ? 3 : 1.75 },
        fill: b.brand === focusBrand ? 'toself' : 'none',
        fillcolor: 'rgba(22, 66, 50, 0.08)',
      };
    });
  }, [data, filters.mainBrand, filters.competitors, focusBrand]);

  const networkData = useMemo(() => {
    if (!data?.edges?.length) return { traces: [], annotations: [] };
    const nodes = Array.from(
      new Set(data.edges.flatMap((e) => [e.source_brand, e.target_brand]))
    );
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
        line: { width: 1.5 + (4.5 * e.weight) / maxW, color: 'rgba(22, 66, 50, 0.42)' },
        hoverinfo: 'text',
        text: `${e.source_brand} → ${e.target_brand}（权重 ${e.weight}，${e.doc_count} 篇）`,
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
        arrowcolor: 'rgba(22, 66, 50, 0.65)',
        text: '',
      });
    }
    traces.push({
      type: 'scatter',
      x: nodes.map((n) => pos[n][0]),
      y: nodes.map((n) => pos[n][1]),
      mode: 'markers+text',
      text: nodes,
      textposition: 'top center',
      textfont: { family: 'DM Sans, Noto Sans SC', size: 13, color: '#17231d' },
      marker: {
        size: nodes.map((n) => (n === focusBrand ? 24 : 17)),
        color: nodes.map((n) => (n === focusBrand ? '#b91c1c' : '#164232')),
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

  const filteredOpinions = data.sampleOpinions
    .filter((o) => o.brand === focusBrand)
    .filter((o) => dimFilter === '全部' || o.dimension === dimFilter)
    .slice(0, 18);

  const pairRows = data.scopedPairs.length ? data.scopedPairs : data.pairs;

  return (
    <div className="comp-page">
      <header className="comp-hero">
        <div className="comp-hero-top">
          <div>
            <span className="comp-kicker">Module 2 · 竞品分析</span>
            <h2>茶饮品牌竞品对比与替代网络</h2>
            <a href="/api/modules/competitor/html" target="_blank" rel="noopener noreferrer">打开商品与品牌竞品报告及模型评测 ↗</a>
            <p>品牌方面口碑矩阵 · 比较句胜负证据 · 品牌替代指向流向</p>
          </div>
          <div style={{ fontSize: 13, color: '#cfe4d6' }} className="tabular">
            当前聚焦：{cur.brand} · 对比 {data.brandMetrics.length - 1} 品牌
          </div>
        </div>
        <div className="comp-hero-stats">
          <div className="comp-hero-stat">
            <span>全样本声量</span>
            <strong>{data.totalVol.toLocaleString()}</strong>
          </div>
          <div className="comp-hero-stat">
            <span>{cur.brand} 声量份额</span>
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
      </header>

      <div className="comp-body">
        <section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">01. 核心结论</div>
              <h3>竞品对比结论与三维度排行</h3>
            </div>
            <div className="filter-toggle-group" role="group" aria-label="观察品牌切换">
              {data.brandMetrics
                .slice()
                .sort((a, b) => b.vol - a.vol)
                .map((b) => (
                  <button
                    key={b.brand}
                    type="button"
                    className={`filter-toggle ${b.brand === cur.brand ? 'active' : ''}`}
                    onClick={() => setFocusBrand(b.brand)}
                  >
                    {b.brand}
                  </button>
                ))}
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
              if (sorted.length >= 2 && s) {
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
                  <strong>{pct(s?.rate || 0)}</strong>
                  <p>{desc}</p>
                </div>
              );
            })}
          </div>

          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>品牌</th>
                  <th className="num">声量（份额）</th>
                  <th className="num">口味正面率</th>
                  <th className="num">价格正面率</th>
                  <th className="num">健康正面率</th>
                </tr>
              </thead>
              <tbody>
                {data.brandMetrics
                  .slice()
                  .sort((a, b) => b.vol - a.vol)
                  .map((r) => (
                    <tr
                      key={r.brand}
                      style={{
                        fontWeight: r.brand === cur.brand ? 600 : 400,
                        background: r.brand === cur.brand ? '#f3f7f4' : undefined,
                      }}
                    >
                      <td>{r.brand}</td>
                      <td className="num">
                        {r.vol.toLocaleString()}（{pct(r.share)}）
                      </td>
                      {DIM_KEYS.map((k) => {
                        const v = r.dims[k];
                        const bestRate = Math.max(
                          ...data.brandMetrics.map((m) => (m.dims[k]?.n ? m.dims[k].rate : -1))
                        );
                        const isBest = v.n > 0 && v.rate === bestRate;
                        return (
                          <td
                            key={k}
                            className="num"
                            style={
                              isBest
                                ? { color: 'var(--pos)', fontWeight: 600, background: 'var(--pos-bg)' }
                                : undefined
                            }
                          >
                            {v.n ? `${pct(v.rate)}（${v.n.toLocaleString()}）` : '—'}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">02. 结构对比</div>
              <h3>多品牌方面雷达与替代网络</h3>
            </div>
          </div>
          <div className="comp-grid-2">
            <div className="comp-chart-box">
              <span className="comp-chart-title">方面正面率雷达（主品牌与所选竞品）</span>
              <PlotlyChart
                data={radarData}
                layout={{
                  height: 360,
                  margin: { l: 40, r: 40, t: 30, b: 36 },
                  paper_bgcolor: '#ffffff',
                  polar: { radialaxis: { range: [0, 100], ticksuffix: '%' } },
                  legend: { orientation: 'h', y: -0.12 },
                }}
              />
            </div>

            <div className="comp-chart-box">
              <span className="comp-chart-title">品牌替代指向网络（流出 → 流入）</span>
              <PlotlyChart
                data={networkData.traces}
                layout={{
                  height: 360,
                  margin: { l: 20, r: 20, t: 20, b: 20 },
                  paper_bgcolor: '#ffffff',
                  plot_bgcolor: '#ffffff',
                  xaxis: { visible: false, range: [-1.35, 1.35] },
                  yaxis: { visible: false, range: [-1.35, 1.35] },
                  annotations: networkData.annotations,
                }}
              />
            </div>
          </div>
        </section>

        <section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">03. 比较证据</div>
              <h3>品牌直接比较句（当前范围 {data.scopedPairs.length} 条 / 总计 {data.pairs.length} 条）</h3>
            </div>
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
        </section>

        <section className="comp-section">
          <div className="section-head-row">
            <div>
              <div className="comp-section-kicker">04. 原声抽样</div>
              <h3>{focusBrand} · 分维度方面原声</h3>
            </div>
            <div className="filter-toggle-group" role="group" aria-label="维度过滤">
              {['全部', '口味', '价格', '健康', '包装', '服务', '门店'].map((d) => (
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
          {filteredOpinions.length === 0 ? (
            <div className="notice-info">
              {focusBrand} 在「{dimFilter}」维度下暂无抽样原声，可切换其他维度查看。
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
        </section>
      </div>
    </div>
  );
};
