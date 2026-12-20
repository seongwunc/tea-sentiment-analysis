import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Download,
  Eye,
  FileText,
  RefreshCw,
  Sparkles,
  StickyNote,
} from 'lucide-react';
import { AiInsightData, BootstrapData, FilterState } from './types';
import { AutoIframe } from './components/AutoIframe';
import { NeedsBusinessPage } from './components/NeedsBusinessPage';
import { CompetitorTab } from './components/CompetitorTab';
import { EventTracker } from './components/EventTracker';
import { CommentUploadPanel } from './components/CommentUploadPanel';
import { VoiceArtifactsPanel } from './components/VoiceArtifactsPanel';
import { ReportModal } from './components/ReportModal';

type TabKey = 'voice' | 'competitor' | 'needs' | 'marketing' | 'comments' | 'events';

interface LiveSummary {
  filteredCount: number;
  mainBrandCount: number;
  mainSharePct: number;
  mainNegRate: number;
  topIssueName: string;
  topNeedTopic: string;
  mainNeedsCount: number;
  recommended: string[];
  recBasis: string;
}

function downloadTextFile(filename: string, content: string) {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const App: React.FC = () => {
  const [boot, setBoot] = useState<BootstrapData | null>(null);
  const [bootError, setBootError] = useState('');
  const [filters, setFilters] = useState<FilterState | null>(null);
  const [activeTab, setActiveTab] = useState<TabKey>('voice');

  const [summary, setSummary] = useState<LiveSummary | null>(null);

  const [reportMd, setReportMd] = useState('');
  const [reportFinalMd, setReportFinalMd] = useState('');
  const [briefMd, setBriefMd] = useState('');
  const [reportLoading, setReportLoading] = useState(false);

  const [aiData, setAiData] = useState<AiInsightData | null>(null);
  const [aiWarnings, setAiWarnings] = useState<string[]>([]);
  const [aiError, setAiError] = useState('');
  const [aiLoading, setAiLoading] = useState(false);

  const [modalMode, setModalMode] = useState<'report' | 'brief' | 'insight' | null>(null);
  const [toast, setToast] = useState('');

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast(''), 3000);
  }, []);

  const loadBootstrap = useCallback(() => {
    setBootError('');
    fetch('/api/bootstrap')
      .then((r) => {
        if (!r.ok) throw new Error('bootstrap failed');
        return r.json();
      })
      .then((d: BootstrapData) => {
        setBoot(d);
        const firstBrand = d.brands[0] || '喜茶';
        const rec = d.recommendations[firstBrand]?.ranked || [];
        setFilters({
          mainBrand: firstBrand,
          competitors: rec.slice(0, 2),
          dateRange: [d.defaultStartDate, d.maxDate],
          categories: [],
          validOnly: true,
          docType: '全部',
        });
      })
      .catch(() => {
        setBootError('数据服务加载失败，请刷新页面重试。');
      });
  }, []);

  useEffect(() => {
    loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    setReportMd('');
    setReportFinalMd('');
    setBriefMd('');
    setAiData(null);
    setAiWarnings([]);
    setAiError('');
  }, [filters]);

  useEffect(() => {
    if (!filters) return;
    let active = true;
    fetch('/api/summary', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(filters),
    })
      .then((r) => r.json())
      .then((d) => {
        if (active) setSummary(d);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [filters]);

  if (bootError) {
    return (
      <div style={{ padding: 48, maxWidth: 520, margin: '80px auto', textAlign: 'center' }}>
        <p style={{ color: '#b91c1c', marginBottom: 16 }}>{bootError}</p>
        <button type="button" className="btn btn-primary" onClick={loadBootstrap}>
          重新加载
        </button>
      </div>
    );
  }

  if (!boot || !filters) {
    return (
      <div className="studio-shell">
        <div className="skeleton-box">
          <div className="skeleton-line" style={{ width: '34%', height: 28 }} />
          <div className="skeleton-line" style={{ width: '62%' }} />
          <div className="skeleton-line" style={{ width: '100%', height: 140 }} />
          <div className="skeleton-line" style={{ width: '100%', height: 260 }} />
        </div>
      </div>
    );
  }

  const handleMainBrandChange = (brand: string) => {
    const rec = boot.recommendations[brand]?.ranked || [];
    setFilters((prev) =>
      prev
        ? {
            ...prev,
            mainBrand: brand,
            competitors: rec.slice(0, 2),
          }
        : prev
    );
  };

  const toggleCompetitor = (brand: string) => {
    setFilters((prev) => {
      if (!prev) return prev;
      const exists = prev.competitors.includes(brand);
      return {
        ...prev,
        competitors: exists
          ? prev.competitors.filter((b) => b !== brand)
          : [...prev.competitors, brand],
      };
    });
  };

  const toggleCategory = (cat: string) => {
    setFilters((prev) => {
      if (!prev) return prev;
      const exists = prev.categories.includes(cat);
      return {
        ...prev,
        categories: exists
          ? prev.categories.filter((c) => c !== cat)
          : [...prev.categories, cat],
      };
    });
  };

  const handleGenerateReport = async (isRegen = false) => {
    setReportLoading(true);
    try {
      const resp = await fetch('/api/report', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(filters),
      });
      const data = await resp.json();
      setReportMd(data.reportMd || '');
      setReportFinalMd('');
      setBriefMd(data.briefMd || '');
      setAiData(null);
      setAiWarnings([]);
      setAiError('');
      showToast(isRegen ? '决策报告已重新生成' : '决策报告已生成，可在上方预览或导出');
    } catch {
      showToast('报告生成失败，请重试');
    } finally {
      setReportLoading(false);
    }
  };

  const handleGenerateInsight = async () => {
    if (!reportMd) return;
    setAiLoading(true);
    setAiError('');
    try {
      const resp = await fetch('/api/insight', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...filters, reportMd }),
      });
      const res = await resp.json();
      if (res.ok) {
        setAiData(res.data);
        setAiWarnings(res.warnings || []);
        setReportFinalMd(res.reportFinalMd || '');
        setBriefMd(res.briefMd || briefMd);
      } else {
        setAiError(res.error || '未知错误');
      }
    } catch {
      setAiError('网络请求失败，原报告不受影响。');
    } finally {
      setAiLoading(false);
    }
  };

  const recInfo = boot.recommendations[filters.mainBrand];
  const recBasis = summary?.recBasis || recInfo?.basis || '品牌声量';
  const recList = (recInfo?.ranked || []).slice(0, 2).join('、');
  const finalReport = reportFinalMd || reportMd;

  const totalPct =
    boot.totalDocsCount > 0
      ? (((summary?.filteredCount ?? 0) / boot.totalDocsCount) * 100).toFixed(1)
      : '0.0';

  return (
    <div>
      {/* Strict 3-Zone Top Bar */}
      <header className="topbar">
        <div className="topbar-inner">
          <a
            href="#top"
            className="brand-wordmark"
            onClick={(e) => {
              e.preventDefault();
              setActiveTab('voice');
            }}
          >
            新茶饮舆情洞察台
          </a>

          <nav className="topbar-nav" role="tablist" aria-label="分析模块">
            <button
              type="button"
              role="tab"
              className="nav-link-btn"
              aria-selected={activeTab === 'voice'}
              onClick={() => setActiveTab('voice')}
            >
              口碑总览
            </button>
            <button
              type="button"
              role="tab"
              className="nav-link-btn"
              aria-selected={activeTab === 'competitor'}
              onClick={() => setActiveTab('competitor')}
            >
              竞品对比
            </button>
            <button
              type="button"
              role="tab"
              className="nav-link-btn"
              aria-selected={activeTab === 'needs'}
              onClick={() => setActiveTab('needs')}
            >
              需求洞察
            </button>
            <button
              type="button"
              role="tab"
              className="nav-link-btn"
              aria-selected={activeTab === 'marketing'}
              onClick={() => setActiveTab('marketing')}
            >
              营销分析
            </button>
            <button
              type="button"
              role="tab"
              className="nav-link-btn"
              aria-selected={activeTab === 'comments'}
              onClick={() => setActiveTab('comments')}
            >
              评论分析
            </button>
            <button type="button" role="tab" className="nav-link-btn" aria-selected={activeTab === 'events'} onClick={() => setActiveTab('events')}>舆情追踪</button>
          </nav>

          <div className="topbar-cta">
            {reportMd ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  downloadTextFile(
                    `${filters.mainBrand}舆情决策简报_${filters.dateRange[1]}.md`,
                    finalReport
                  )
                }
              >
                <Download size={15} />
                导出完整报告
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-primary"
                disabled={reportLoading}
                onClick={() => handleGenerateReport(false)}
              >
                <FileText size={15} />
                {reportLoading ? '生成中…' : '生成决策报告'}
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="studio-shell">
        {/* Card 1: Porcelain-White Workspace Overview + Hairline-Divided 4-Column Core KPI Strip */}
        <section className="workspace-panel" aria-label="工作区概览与核心指标">
          <div className="workspace-head">
            <div>
              <div className="workspace-eyebrow">
                <span>小红书舆情数据底座 · 版本 {boot.manifest?.build_version || '1.0.0'}</span>
              </div>
              <h1 className="workspace-title">{filters.mainBrand} · 品牌舆情与竞品分析</h1>
              <div className="workspace-sub">
                <span>
                  对标竞品：{filters.competitors.length ? filters.competitors.join(' / ') : '未选择'}
                </span>
                <span aria-hidden="true">·</span>
                <span className="mono-num">
                  时间跨度 {filters.dateRange[0]} 至 {filters.dateRange[1]}
                </span>
                <span aria-hidden="true">·</span>
                <span className="mono-num">
                  共 {boot.totalDocsCount.toLocaleString()} 篇底座文档
                </span>
              </div>
            </div>

            <div className="workspace-actions">
              {reportMd ? (
                <>
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    onClick={() => setModalMode('report')}
                  >
                    <Eye size={14} />
                    预览完整报告
                  </button>
                  {briefMd && (
                    <>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => setModalMode('brief')}
                      >
                        <StickyNote size={14} />
                        一页简报
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() =>
                          downloadTextFile(
                            `${filters.mainBrand}舆情简报_${filters.dateRange[1]}.md`,
                            briefMd
                          )
                        }
                      >
                        <Download size={14} />
                        下载简报
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setModalMode('insight')}
                  >
                    <Sparkles size={14} />
                    AI 跨模块解读
                  </button>
                  <button
                    type="button"
                    className="btn btn-sm btn-ghost"
                    disabled={reportLoading}
                    onClick={() => handleGenerateReport(true)}
                  >
                    <RefreshCw size={14} />
                    重算
                  </button>
                </>
              ) : (
                <span style={{ fontSize: 12.5, color: 'var(--muted)' }}>
                  点击右上角「生成决策报告」即可生成简报与 AI 跨模块解读
                </span>
              )}
            </div>
          </div>

          <div className="kpi-strip">
            <div className="kpi-cell">
              <span className="kpi-label">当前可用样本</span>
              <strong className="kpi-value">
                {(summary?.filteredCount ?? 0).toLocaleString()}
              </strong>
              <span className="kpi-sub">
                占总库 {totalPct}% · 口径：{filters.docType}
              </span>
            </div>

            <div className="kpi-cell">
              <span className="kpi-label">{filters.mainBrand} 声量聚焦</span>
              <strong className="kpi-value">
                {(summary?.mainBrandCount ?? 0).toLocaleString()}
              </strong>
              <span className="kpi-sub">当前筛选范围声量占比 {summary?.mainSharePct ?? 0}%</span>
            </div>

            <div className="kpi-cell">
              <span className="kpi-label">负面情绪率与首要痛点</span>
              <strong className="kpi-value">{summary?.mainNegRate ?? 0}%</strong>
              <span className="kpi-sub" title={summary?.topIssueName}>
                痛点焦点：{summary?.topIssueName || '—'}
              </span>
            </div>

            <div className="kpi-cell">
              <span className="kpi-label">消费者高频需求主题</span>
              <strong className="kpi-value" title={summary?.topNeedTopic}>
                {summary?.topNeedTopic || '—'}
              </strong>
              <span className="kpi-sub">
                命中需求句 {(summary?.mainNeedsCount ?? 0).toLocaleString()} 条 · 依据：{recBasis}
              </span>
            </div>
          </div>
        </section>

        {/* Card 2: Separate Porcelain-White Global Filter Card */}
        <section className="filter-card" aria-label="全局筛选栏">
          <div className="filter-row-primary">
            <div className="ctrl-field">
              <label className="ctrl-label" htmlFor="main-brand-select">
                主品牌
              </label>
              <select
                id="main-brand-select"
                className="ctrl-select"
                value={filters.mainBrand}
                onChange={(e) => handleMainBrandChange(e.target.value)}
              >
                {boot.brands.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </div>

            <div className="ctrl-field">
              <span className="ctrl-label" title={`默认按${recBasis}推荐：${recList}`}>
                对比竞品（系统推荐：{recList || '无'}）
              </span>
              <div className="filter-toggle-group">
                {boot.brands
                  .filter((b) => b !== filters.mainBrand)
                  .map((b) => {
                    const selected = filters.competitors.includes(b);
                    return (
                      <button
                        key={b}
                        type="button"
                        className={`filter-toggle ${selected ? 'active' : ''}`}
                        onClick={() => toggleCompetitor(b)}
                      >
                        {b}
                      </button>
                    );
                  })}
              </div>
            </div>

            <div className="ctrl-field">
              <span className="ctrl-label">时间窗口</span>
              <div className="date-pair">
                <input
                  type="date"
                  className="ctrl-date"
                  aria-label="开始日期"
                  value={filters.dateRange[0]}
                  min={boot.minDate}
                  max={filters.dateRange[1]}
                  onChange={(e) =>
                    setFilters((p) =>
                      p ? { ...p, dateRange: [e.target.value, p.dateRange[1]] } : p
                    )
                  }
                />
                <span style={{ color: 'var(--muted)' }}>—</span>
                <input
                  type="date"
                  className="ctrl-date"
                  aria-label="结束日期"
                  value={filters.dateRange[1]}
                  min={filters.dateRange[0]}
                  max={boot.maxDate}
                  onChange={(e) =>
                    setFilters((p) =>
                      p ? { ...p, dateRange: [p.dateRange[0], e.target.value] } : p
                    )
                  }
                />
              </div>
            </div>
          </div>

          <div className="filter-row-secondary">
            <div className="filter-inline-cluster">
              <div className="ctrl-inline">
                <span className="ctrl-label">品类</span>
                <div className="filter-toggle-group">
                  <button
                    type="button"
                    className={`filter-toggle ${filters.categories.length === 0 ? 'active' : ''}`}
                    onClick={() => setFilters((p) => (p ? { ...p, categories: [] } : p))}
                  >
                    全部
                  </button>
                  {boot.categories.map((c) => {
                    const selected = filters.categories.includes(c);
                    return (
                      <button
                        key={c}
                        type="button"
                        className={`filter-toggle ${selected ? 'active' : ''}`}
                        onClick={() => toggleCategory(c)}
                      >
                        {c}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="ctrl-inline">
                <span className="ctrl-label">内容类型</span>
                <div className="segmented-control" role="group" aria-label="内容类型">
                  {(['全部', '笔记', '评论'] as const).map((dt) => (
                    <button
                      key={dt}
                      type="button"
                      className={`segmented-btn ${filters.docType === dt ? 'active' : ''}`}
                      onClick={() => setFilters((p) => (p ? { ...p, docType: dt } : p))}
                    >
                      {dt}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="filter-inline-cluster">
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={filters.validOnly}
                  onChange={(e) =>
                    setFilters((p) => (p ? { ...p, validOnly: e.target.checked } : p))
                  }
                />
                <span>仅看有效文档（过滤低信息与重复内容）</span>
              </label>

              <button
                type="button"
                className="btn btn-sm btn-ghost"
                onClick={() => {
                  loadBootstrap();
                  showToast('数据已重新加载');
                }}
              >
                <RefreshCw size={14} />
                刷新数据
              </button>
            </div>
          </div>
        </section>

        {/* Active Module Viewport — Single Unified Deep-Green Opening Banner Per Module */}
        {activeTab === 'voice' && (
          <div className="module-stage" key="voice">
            <div className="module-frame-shell">
              <AutoIframe
                src="/api/modules/voice/html"
                title="口碑总览报告"
                minHeight={2200}
              />
            </div>
            <VoiceArtifactsPanel />
          </div>
        )}

        {activeTab === 'competitor' && (
          <div className="module-stage" key="competitor">
            <CompetitorTab filters={filters} />
          </div>
        )}

        {activeTab === 'needs' && (
          <div className="module-stage" key="needs">
            <NeedsBusinessPage filters={filters} />
          </div>
        )}

        {activeTab === 'marketing' && (
          <div className="module-stage" key="marketing">
            <div className="module-frame-shell">
              <AutoIframe
                src={'/api/modules/marketing/html?' + new URLSearchParams({
                  mainBrand: filters.mainBrand,
                  competitors: filters.competitors.join('|'),
                  start: filters.dateRange[0],
                  end: filters.dateRange[1],
                  categories: filters.categories.join('|'),
                  docType: filters.docType,
                  validOnly: String(filters.validOnly),
                })}
                title="营销分析复盘报告"
                minHeight={650}
              />
            </div>
          </div>
        )}
        {activeTab === 'events' && <div className="module-stage" key="events"><EventTracker filters={filters} /></div>}
        <div hidden={activeTab !== 'comments'}>
          <CommentUploadPanel />
        </div>
      </main>

      <ReportModal
        mode={modalMode}
        onClose={() => setModalMode(null)}
        reportMd={finalReport}
        briefMd={briefMd}
        aiConfigured={boot.aiConfigured}
        aiLoading={aiLoading}
        aiData={aiData}
        aiWarnings={aiWarnings}
        aiError={aiError}
        onGenerateInsight={handleGenerateInsight}
      />

      {toast && (
        <div className="toast" role="status">
          <CheckCircle2 size={16} />
          <span>{toast}</span>
        </div>
      )}
    </div>
  );
};

export default App;
