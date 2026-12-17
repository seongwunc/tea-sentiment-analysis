import { useMemo, useState } from 'react';

const PAGE_SIZE = 25;
const LABELS = ['正面', '中性', '负面'] as const;
const MODEL_SOURCES: Record<string, string> = {
  human_annotated_v1: '人工标注 v1',
  claude_prelabel_v1_mapped: '临时预标注',
};

interface TableInfo {
  sheets: string[];
  sheet: string | null;
  columns: string[];
  suggestedColumn: string | null;
  total: number;
  tableError?: string;
}

interface CommentRow {
  导入序号: number;
  原文: string;
  分析状态: string;
  整体情感: string;
  情感分数: number | null;
  模型置信度: number | null;
  复核提示: string;
  提及方面: string;
  方面情感: string;
}

interface CommentResult {
  model: { name: string; labelCount: number; labelSources: string[]; labelVersion: string; reviewThreshold: number };
  reviewCount: number;
  total: number;
  statuses: Record<string, number>;
  sentiments: Record<(typeof LABELS)[number], number>;
  aspects: Array<{ 提及方面: string; 提及数: number; 正面: number; 中性: number; 负面: number; 负面占比: number }>;
  rows: CommentRow[];
  csv: string;
}

async function uploadTable<T>(action: 'inspect' | 'analyze', file: File, sheet?: string, column?: string) {
  const suffix = file.name.toLowerCase().endsWith('.xlsx') ? '.xlsx' : '.csv';
  const query = new URLSearchParams({ suffix });
  if (sheet !== undefined) query.set('sheet', sheet);
  if (column !== undefined) query.set('column', column);
  const response = await fetch(`/api/comments/${action}?${query}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: file,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || '处理失败，请重试。');
  return data as T;
}

function downloadResult(filename: string, csv: string) {
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename.replace(/\.[^.]+$/, '') + '_评论分析.csv';
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function CommentUploadPanel() {
  const [file, setFile] = useState<File>();
  const [table, setTable] = useState<TableInfo>();
  const [column, setColumn] = useState('');
  const [result, setResult] = useState<CommentResult>();
  const [pending, setPending] = useState('');
  const [error, setError] = useState('');
  const [keyword, setKeyword] = useState('');
  const [sentiment, setSentiment] = useState('');
  const [aspect, setAspect] = useState('');
  const [aspectSentiment, setAspectSentiment] = useState('');
  const [lowConfidenceFirst, setLowConfidenceFirst] = useState(false);
  const [page, setPage] = useState(0);
  const [reviewOnly, setReviewOnly] = useState(false);
  const filtered = useMemo(() => {
    const query = keyword.trim().toLowerCase();
    const rows = (result?.rows ?? []).filter((row) => {
      if (reviewOnly && !row.复核提示) return false;
      if (sentiment && (sentiment === '跳过' ? row.分析状态 === '已分析' : row.整体情感 !== sentiment)) return false;
      if (query && !row.原文.toLowerCase().includes(query)) return false;
      if (!aspect && !aspectSentiment) return true;
      const labels = row.方面情感.split(' | ');
      return row.提及方面.split(' | ').some((name, index) =>
        name && (!aspect || name === aspect) && (!aspectSentiment || labels[index] === aspectSentiment)
      );
    });
    if (lowConfidenceFirst) rows.sort((a, b) => (a.模型置信度 ?? 2) - (b.模型置信度 ?? 2));
    return rows;
  }, [result, keyword, sentiment, aspect, aspectSentiment, lowConfidenceFirst, reviewOnly]);
  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));

  async function inspect(nextFile: File, sheet?: string) {
    setFile(nextFile);
    setResult(undefined);
    setError('');
    if (sheet === undefined) {
      setTable(undefined);
      setColumn('');
    }
    if (!/\.(csv|xlsx)$/i.test(nextFile.name) || !nextFile.size || nextFile.size > 50 * 1024 ** 2) {
      setError('请选择非空的 CSV 或 XLSX 文件，单个文件最大 50 MB。');
      return;
    }
    setPending('正在读取表格…');
    try {
      const info = await uploadTable<TableInfo>('inspect', nextFile, sheet);
      setTable(info);
      setColumn(info.suggestedColumn ?? '');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '读取表格失败。');
    } finally {
      setPending('');
    }
  }

  async function analyze() {
    if (!file || !table || !column) return;
    setResult(undefined);
    setError('');
    setPending('正在批量分析评论…');
    try {
      const nextResult = await uploadTable<CommentResult>('analyze', file, table.sheet ?? undefined, column);
      setKeyword('');
      setSentiment('');
      setAspect('');
      setAspectSentiment('');
      setLowConfidenceFirst(false);
      setReviewOnly(false);
      setPage(0);
      setResult(nextResult);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '评论分析失败。');
    } finally {
      setPending('');
    }
  }

  return (
    <section className="workspace-panel comment-upload">
      <h2>评论上传分析</h2>
      <p>上传 CSV 或 XLSX，每行填一条评论，第一行为列名。单个文件限 50 MB、10 万行。</p>
      <div className="comment-controls">
        <label>评论文件
          <input type="file" accept=".csv,.xlsx" disabled={!!pending} onChange={(event) => {
            const selected = event.currentTarget.files?.[0];
            event.currentTarget.value = '';
            if (selected) void inspect(selected);
          }} />
        </label>
        <button className="btn btn-ghost" disabled={!!pending} type="button" onClick={() => void inspect(new File([
          '评论内容\n这个茶很好喝，茶香浓\n价格有点贵\n请问几点营业\n哈哈\n',
          '这个包装很好看，但是茶有点苦\n口味还行，就是价格不太划算\n',
        ], '示例评论.csv'))}>载入示例</button>
        {table && table.sheets.length > 1 && (
          <label>工作表
            <select value={table.sheet ?? ''} disabled={!!pending} onChange={(event) => {
              if (file) void inspect(file, event.target.value);
            }}>
              {table.sheets.map((sheet) => <option key={sheet}>{sheet}</option>)}
            </select>
          </label>
        )}
        {table && table.columns.length > 0 && (
          <label>评论文本列
            <select value={column} disabled={!!pending} onChange={(event) => {
              setColumn(event.target.value);
              setResult(undefined);
            }}>
              <option value="">请选择</option>
              {table.columns.map((name) => <option key={name}>{name}</option>)}
            </select>
          </label>
        )}
        <button className="btn btn-primary" disabled={!column || !!pending} type="button" onClick={() => void analyze()}>
          开始分析
        </button>
      </div>
      {file && table && !pending && <p>{file.name} · {table.total.toLocaleString()} 行</p>}
      {pending && <p role="status">{pending}</p>}
      {(error || table?.tableError) && <p role="alert">{error || table?.tableError}</p>}

      {result && file && (
        <div className="panel-stack">
          <h3>情感分布</h3>
          <p>{result.model.name} · {result.model.labelSources.map((source) => MODEL_SOURCES[source] ?? source).join('、') || '训练标注'}
            {' · '}{result.model.labelCount.toLocaleString()} 条 · 数据版本 {result.model.labelVersion}</p>
          <p>已分析 {(result.statuses.已分析 ?? 0).toLocaleString()} 条，共 {result.total.toLocaleString()} 条。
            {Object.entries(result.statuses).filter(([status]) => status !== '已分析')
              .map(([status, count]) => ` ${status} ${count.toLocaleString()} 条。`)}</p>
          <div className="comment-metrics">
            {LABELS.map((label) => {
              const count = result.sentiments[label];
              const analyzed = result.statuses.已分析 ?? 0;
              return <div key={label}><span>{label}</span><strong>{count.toLocaleString()}</strong>
                <span>{analyzed ? (count * 100 / analyzed).toFixed(1) + '%' : '—'}</span></div>;
            })}
          </div>

          {result.aspects.length > 0 && (
            <>
              <h3>评论提及方面</h3>
              <div className="data-table-wrap">
                <table className="data-table">
                  <thead><tr><th>方面</th><th>提及数</th><th>正面</th><th>中性</th><th>负面</th><th>负面占比</th></tr></thead>
                  <tbody>{result.aspects.map((item) => (
                    <tr key={item.提及方面}><td>{item.提及方面}</td><td>{item.提及数}</td>
                      <td>{item.正面}</td><td>{item.中性}</td><td>{item.负面}</td>
                      <td>{(item.负面占比 * 100).toFixed(1)}%</td></tr>
                  ))}</tbody>
                </table>
              </div>
            </>
          )}

          <details className="comment-review">
            <summary>查看逐条结果</summary>
            <p>建议复核 {result.reviewCount.toLocaleString()} 条。最高类别概率低于 {result.model.reviewThreshold.toFixed(2)} 时标记，情感分布仍按模型原预测统计。</p>
            <div className="comment-controls">
              <label><span className="checkbox-row"><input type="checkbox" checked={reviewOnly} onChange={(event) => {
                setReviewOnly(event.target.checked);
                setPage(0);
              }} /> 仅看建议复核</span></label>
              <label>搜索原文<input value={keyword} onChange={(event) => { setKeyword(event.target.value); setPage(0); }} /></label>
              <label>整体情感<select value={sentiment} onChange={(event) => { setSentiment(event.target.value); setPage(0); }}>
                <option value="">全部</option>
                {LABELS.map((label) => <option key={label}>{label}</option>)}
                <option>跳过</option>
              </select></label>
              <label>方面<select value={aspect} onChange={(event) => { setAspect(event.target.value); setPage(0); }}>
                <option value="">全部</option>
                {result.aspects.map((item) => <option key={item.提及方面}>{item.提及方面}</option>)}
              </select></label>
              <label>方面情感<select value={aspectSentiment} onChange={(event) => { setAspectSentiment(event.target.value); setPage(0); }}>
                <option value="">全部</option>
                {LABELS.map((label) => <option key={label}>{label}</option>)}
              </select></label>
              <label>排序<select value={String(lowConfidenceFirst)} onChange={(event) => { setLowConfidenceFirst(event.target.value === 'true'); setPage(0); }}>
                <option value="false">原始顺序</option>
                <option value="true">低置信度优先</option>
              </select></label>
            </div>
            <div className="data-table-wrap">
              <table className="data-table">
                <thead><tr><th>序号</th><th>评论</th><th>情感</th><th>置信度</th><th>复核提示</th><th>方面情感</th></tr></thead>
                <tbody>{filtered.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((row) => (
                  <tr key={row.导入序号}><td>{row.导入序号}</td><td className="comment-text">{row.原文}</td>
                    <td>{row.整体情感 || row.分析状态}</td><td>{row.模型置信度?.toFixed(4) ?? '—'}</td>
                    <td>{row.复核提示 || '—'}</td>
                    <td>{row.提及方面 ? row.提及方面.split(' | ').map((name, index) =>
                      `${name}（${row.方面情感.split(' | ')[index]}）`).join('、') : '—'}</td></tr>
                ))}</tbody>
              </table>
            </div>
            <div className="comment-controls">
              <p>共 {filtered.length.toLocaleString()} 条 · 第 {page + 1} / {pageCount} 页</p>
              <button type="button" className="btn btn-ghost" disabled={!page} onClick={() => setPage(page - 1)}>上一页</button>
              <button type="button" className="btn btn-ghost" disabled={page + 1 >= pageCount} onClick={() => setPage(page + 1)}>下一页</button>
            </div>
          </details>
          <div><button type="button" className="btn btn-primary" onClick={() => downloadResult(file.name, result.csv)}>
            下载完整分析 CSV
          </button></div>
        </div>
      )}
    </section>
  );
}
