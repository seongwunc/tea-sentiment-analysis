import React, { useEffect, useState } from 'react';
import { marked } from 'marked';
import { ChevronDown, ChevronRight } from 'lucide-react';
import { FilterState } from '../types';
import { PlotlyChart } from './PlotlyChart';

interface NeedsSupportPanelProps {
  filters: FilterState;
}

interface NeedsData {
  kpis: { records: number; docs: number; topics: number };
  topTopics: Array<{ topic_id: string; topic_label: string; mentions: number; docs: number }>;
  opportunityPoints: Array<{
    topic_id: string;
    topic_label: string;
    frequency: number;
    dissatisfaction: number;
    opportunity_score: number;
    doc_count: number;
    suggestion: string;
  }>;
  topicTrends: Array<{ month: string; topic_label: string; mentions: number }>;
  ideas: Array<{ idea_id: string; idea: string; target_topic_ids: string; rationale: string }>;
  sampleNeeds: Array<{
    doc_id: string;
    topic_label: string;
    need_type: string;
    sentence: string;
    intensity: number;
  }>;
  methodDoc: string;
}

export const NeedsSupportPanel: React.FC<NeedsSupportPanelProps> = ({ filters }) => {
  const [openLinked, setOpenLinked] = useState(false);
  const [openMethod, setOpenMethod] = useState(false);
  const [data, setData] = useState<NeedsData | null>(null);

  useEffect(() => {
    let active = true;
    fetch('/api/needs/data', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(filters),
    })
      .then((r) => r.json())
      .then((d) => {
        if (active) setData(d);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [filters]);

  const barSorted = (data?.topTopics || []).slice().sort((a, b) => a.docs - b.docs);
  const trendTopics = Array.from(new Set((data?.topicTrends || []).map((t) => t.topic_label)));
  const trendColors = ['#144030', '#b5822d', '#2563eb', '#b91c1c', '#6d28d9'];

  return (
    <div className="needs-support-box">
      <div className="needs-support-intro">
        <span>动态联动分析 · 需求洞察</span>
        <h2>按筛选条件细看需求分布</h2>
        <p>需求分布、趋势与原句按主品牌、时间及品类筛选；机会分数和新品建议保留历史全量口径，尚未用正式B情感结果重算。</p>
      </div>

      <div className="panel-stack">
        <div className="expander">
          <button
            type="button"
            className="expander-header"
            onClick={() => setOpenLinked((v) => !v)}
          >
            <span>按当前筛选查看联动图表（{filters.mainBrand}）</span>
            {openLinked ? <ChevronDown size={17} /> : <ChevronRight size={17} />}
          </button>

          {openLinked && data && (
            <div className="expander-body">
              <div className="needs-kpis">
                <div className="needs-kpi">
                  <span>需求记录数</span>
                  <strong>{data.kpis.records.toLocaleString()}</strong>
                </div>
                <div className="needs-kpi">
                  <span>覆盖文档数</span>
                  <strong>{data.kpis.docs.toLocaleString()}</strong>
                </div>
                <div className="needs-kpi">
                  <span>涉及主题数</span>
                  <strong>{data.kpis.topics.toLocaleString()}</strong>
                </div>
              </div>

              {barSorted.length === 0 ? (
                <div className="notice-info">
                  当前筛选条件下没有命中需求句，请放宽日期范围或品类。
                </div>
              ) : (
                <>
                  <div>
                    <strong style={{ color: 'var(--ink)', fontSize: 13.5 }}>高频需求主题</strong>
                    <PlotlyChart
                      data={[
                        {
                          type: 'bar',
                          orientation: 'h',
                          x: barSorted.map((t) => t.docs),
                          y: barSorted.map((t) => t.topic_label),
                          text: barSorted.map((t) => t.docs),
                          textposition: 'outside',
                          marker: { color: '#144030' },
                        },
                      ]}
                      layout={{
                        height: 360,
                        paper_bgcolor: '#ffffff',
                        plot_bgcolor: '#ffffff',
                        font: { family: 'DM Sans, Noto Sans SC', color: '#15211c' },
                        margin: { l: 120, r: 24, t: 20, b: 36 },
                        xaxis: { title: '文档数', gridcolor: '#ebefe8' },
                        yaxis: { automargin: true },
                      }}
                    />
                  </div>

                  <div className="needs-charts-2col">
                    <div className="comp-chart-box">
                      <span className="comp-chart-title">机会评估图（频次 × 不满强度）</span>
                      <PlotlyChart
                        data={[
                          {
                            type: 'scatter',
                            mode: 'markers',
                            x: data.opportunityPoints.map((o) => o.frequency),
                            y: data.opportunityPoints.map((o) => o.dissatisfaction),
                            text: data.opportunityPoints.map(
                              (o) => `${o.topic_label}<br>机会分: ${o.opportunity_score.toFixed(2)}`
                            ),
                            marker: {
                              size: data.opportunityPoints.map((o) =>
                                Math.max(10, Math.min(42, (o.doc_count || 2) * 3.5))
                              ),
                              color: data.opportunityPoints.map((o) => o.opportunity_score),
                              colorscale: [
                                [0, '#9ec0ab'],
                                [0.5, '#b5822d'],
                                [1, '#144030'],
                              ],
                            },
                          },
                        ]}
                        layout={{
                          height: 340,
                          paper_bgcolor: '#ffffff',
                          plot_bgcolor: '#ffffff',
                          font: { family: 'DM Sans, Noto Sans SC', color: '#15211c' },
                          margin: { l: 48, r: 16, t: 24, b: 40 },
                          xaxis: { title: '频次', gridcolor: '#ebefe8' },
                          yaxis: { title: '不满强度', gridcolor: '#ebefe8' },
                        }}
                      />
                    </div>

                    <div className="comp-chart-box">
                      <span className="comp-chart-title">重点主题趋势（前 5 项）</span>
                      <PlotlyChart
                        data={trendTopics.map((lbl, idx) => {
                          const rows = data.topicTrends.filter((t) => t.topic_label === lbl);
                          return {
                            type: 'scatter',
                            mode: 'lines+markers',
                            name: lbl,
                            x: rows.map((r) => r.month),
                            y: rows.map((r) => r.mentions),
                            line: { color: trendColors[idx % trendColors.length], width: 2 },
                          };
                        })}
                        layout={{
                          height: 340,
                          paper_bgcolor: '#ffffff',
                          plot_bgcolor: '#ffffff',
                          font: { family: 'DM Sans, Noto Sans SC', color: '#15211c' },
                          margin: { l: 42, r: 16, t: 24, b: 40 },
                          yaxis: { title: '提及数', gridcolor: '#ebefe8' },
                          xaxis: { gridcolor: '#ebefe8' },
                          legend: { orientation: 'h', y: -0.2 },
                        }}
                      />
                    </div>
                  </div>
                </>
              )}

              {data.ideas.length > 0 && (
                <div style={{ marginTop: 22 }}>
                  <strong style={{ color: 'var(--ink)', fontSize: 13.5 }}>新品与改款方向建议</strong>
                  <div className="data-table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>编号</th>
                          <th>创意建议</th>
                          <th>目标主题</th>
                          <th>依据说明</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.ideas.map((idea) => (
                          <tr key={idea.idea_id}>
                            <td className="mono-num">{idea.idea_id}</td>
                            <td>{idea.idea}</td>
                            <td className="mono-num">{idea.target_topic_ids}</td>
                            <td>{idea.rationale}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {data.sampleNeeds.length > 0 && (
                <div style={{ marginTop: 22 }}>
                  <strong style={{ color: 'var(--ink)', fontSize: 13.5 }}>需求原声示例</strong>
                  <div className="data-table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>文档编号</th>
                          <th>主题</th>
                          <th>类型</th>
                          <th>需求原句</th>
                          <th className="num">强度</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.sampleNeeds.map((s, idx) => (
                          <tr key={`${s.doc_id}-${idx}`}>
                            <td className="mono-num">{s.doc_id}</td>
                            <td style={{ whiteSpace: 'nowrap' }}>{s.topic_label}</td>
                            <td style={{ whiteSpace: 'nowrap' }}>{s.need_type}</td>
                            <td>{s.sentence}</td>
                            <td className="num">{s.intensity}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {data?.methodDoc && (
          <div className="expander">
            <button
              type="button"
              className="expander-header"
              onClick={() => setOpenMethod((v) => !v)}
            >
              <span>查看数据口径与计算方法</span>
              {openMethod ? <ChevronDown size={17} /> : <ChevronRight size={17} />}
            </button>
            {openMethod && (
              <div
                className="expander-body markdown-body"
                dangerouslySetInnerHTML={{
                  __html: marked.parse(data.methodDoc, { async: false }) as string,
                }}
              />
            )}
          </div>
        )}
      </div>
    </div>
  );
};
