import React, { useEffect, useState } from 'react';
import { FilterState } from '../types';
type R = Record<string, any>;
const names: R = { rules: '规则法 v1', tfidf: 'TF-IDF＋逻辑回归', bert: 'BERT seed 42', qwen: 'Qwen零样本（严格解析v1）', rules_v1: '规则法 v1', tfidf_lr: 'TF-IDF＋逻辑回归', bert_seed42_primary: 'BERT seed 42', qwen_1_5b_zero_shot: 'Qwen零样本（严格解析v1）' };
const pct = (v: any) => `${(Number(v) * 100).toFixed(2)}%`;
export function NeedsExperimentPanel({ filters }: { filters: FilterState }) {
  const [data, setData] = useState<R | null>(null); const [error, setError] = useState('');
  const [trial, setTrial] = useState('bertopic_m8_s42_zh'); const [topic, setTopic] = useState('');
  const [query, setQuery] = useState(''); const [limit, setLimit] = useState(20);
  useEffect(() => {
    const c = new AbortController(); setData(null); setError(''); setLimit(20);
    fetch('/api/needs/evidence', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(filters), signal: c.signal })
      .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).then(setData)
      .catch(e => { if (e.name !== 'AbortError') setError(String(e)); });
    return () => c.abort();
  }, [filters]);
  if (error) return <div role="alert" className="notice-info">需求数据加载失败：{error}</div>;
  if (!data) return <div className="notice-info">正在加载需求实验与原句证据…</div>;
  const topics: R[] = data.topics.filter((t: R) => t.trial === trial);
  const visible: R[] = data.rows.filter((r: R) => (!topic || r.topic_keys.includes(topic)) && (!query || `${r.raw_excerpt} ${r.doc_id} ${r.sentence_id}`.includes(query)));
  return <section className="needs-experiment-panel" data-testid="needs-experiment-panel">
    <h2>消费者需求洞察 · 已验证实验与原句证据</h2>
    <p>权威底座 {data.authority_docs.toLocaleString()} 文档。topics_v3共310段、302个来源文档；原26类人工主题继续保留。</p>
    <div className="notice-info">开发集与留出测试分别报告。BERT seed 42在测试前已选定为主要候选；保持冻结模型与提示词。</div>
    <h3>四方法开发集对比</h3><p>{data.classification.scope}。训练集601句。</p>
    <div className="data-table-wrap"><table className="data-table" data-testid="method-comparison"><thead><tr><th>方法</th><th>Precision</th><th>Recall</th><th>F1</th><th>Macro-F1</th><th>Accuracy</th><th>TN / FP / FN / TP</th></tr></thead>
      <tbody>{data.classification.methods.map((m: R) => <tr key={m.model}><td>{names[m.model]}</td>{['precision','recall','f1','macro_f1','accuracy'].map(k => <td key={k}>{pct(m[k])}</td>)}<td>{m.TN} / {m.FP} / {m.FN} / {m.TP}</td></tr>)}</tbody></table></div>
    <details><summary>查看固定开发集的五品牌结果</summary><div className="data-table-wrap"><table className="data-table"><thead><tr><th>方法</th><th>来源品牌</th><th>n</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead><tbody>{data.classification.by_brand.map((m: R, i: number) => <tr key={i}><td>{names[m.model] || m.model}</td><td>{m.brand_primary || m.brand}</td><td>{m.n}</td><td>{pct(m.precision)}</td><td>{pct(m.recall)}</td><td>{pct(m.f1)}</td></tr>)}</tbody></table></div></details>
    {data.holdout && <section data-testid="holdout-summary">
      <h3>四方法留出测试 · 235句可评分子集</h3><p>{data.holdout.scope}。此表不随顶部筛选改变。</p>
      <div className="data-table-wrap"><table className="data-table" data-testid="holdout-comparison"><thead><tr><th>方法</th><th>Precision</th><th>Recall</th><th>F1</th><th>Macro-F1</th><th>Accuracy</th><th>TN / FP / FN / TP</th></tr></thead><tbody>
        {data.holdout.methods.map((m: R) => <tr key={m.method}><td>{names[m.method]}</td>{['precision','recall','f1','macro_f1','accuracy'].map(k => <td key={k}>{pct(m[k])}</td>)}<td>{m.TN} / {m.FP} / {m.FN} / {m.TP}</td></tr>)}
      </tbody></table></div>
      <p>BERT在本次可评分子集上F1最高（0.6240），仍有31条漏报。Qwen有63/250条输出格式失败（25.2%），按冻结规则回退为0。不能据此声称所有品牌均最优，也不能继续用本测试集选择模型或调整提示词。</p>
      <details><summary>查看留出测试的品牌差异</summary><div className="data-table-wrap"><table className="data-table"><thead><tr><th>方法</th><th>品牌</th><th>评分句数</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead><tbody>{data.holdout.by_brand.map((m: R, i: number) => <tr key={i}><td>{names[m.method]}</td><td>{m.brand}</td><td>{m.n}</td><td>{pct(m.precision)}</td><td>{pct(m.recall)}</td><td>{pct(m.f1)}</td></tr>)}</tbody></table></div></details>
    </section>}

    <h3>自动主题与筛选后的证据</h3>
    <p>当前主品牌及所选竞品：{data.scope.brands.join('、')}。筛选按A文档主品牌、日期、品类、有效性及文档类型执行；观点所属品牌、需求涉及品牌单独保留。</p>
    <div className="needs-kpis"><div className="needs-kpi"><span>筛选后摘录</span><strong data-testid="selected-excerpts">{data.scope.selected_excerpts}</strong></div><div className="needs-kpi"><span>来源文档</span><strong>{data.scope.selected_docs}</strong></div><div className="needs-kpi"><span>B情感版本冲突文档</span><strong>{data.scope.sentiment_conflict_docs}</strong></div></div>
    <p>LDA主方案10主题：c_npmi −0.568662、Topic Diversity 0.72；BERTopic主方案4主题：c_npmi −0.499754、多样性0.95、离群25.48%。下方16主题为细粒度辅助方案，多样性0.95625、离群16.45%，未替代主方案。</p>
    <label>主题方案 <select aria-label="主题方案" value={trial} onChange={e => { setTrial(e.target.value); setTopic(''); setLimit(20); }}><option value="bertopic_m8_s42_zh">BERTopic细粒度16主题（辅助）</option><option value="bertopic_m25_s42_zh">BERTopic主方案4主题</option><option value="lda_k10_s42">LDA主方案10主题</option></select></label>
    <div className="data-table-wrap"><table className="data-table" data-testid="topic-distribution"><thead><tr><th>主题 / 审阅名称</th><th>关键词</th><th>当前摘录 / 文档</th><th>分布</th></tr></thead><tbody>
      <tr><td><button onClick={() => { setTopic(''); setLimit(20); }}>全部主题（含离群）</button></td><td>离群文本不强行归类</td><td>{data.scope.selected_excerpts} / {data.scope.selected_docs}</td><td /></tr>
      {topics.map(t => <tr key={t.model_topic_key}><td><button className={topic === t.model_topic_key ? 'topic-selected' : ''} onClick={() => { setTopic(t.model_topic_key); setLimit(20); }}>{t.model_topic_id} · {t.display_label}</button></td><td>{t.keywords}</td><td>{t.selected_excerpts} / {t.selected_docs}</td><td><progress max={Math.max(1, data.scope.selected_excerpts)} value={t.selected_excerpts} aria-label={`主题${t.model_topic_id}摘录分布`} /></td></tr>)}
    </tbody></table></div>
    {topic && <p>{topics.find(t => t.model_topic_key === topic)?.human_comment}</p>}
    <h3>来源原句与跨模块背景</h3>
    <label>搜索原句或ID <input aria-label="搜索需求原句" value={query} onChange={e => { setQuery(e.target.value); setLimit(20); }} /></label>
    <p>命中 {visible.length} 段。C观点按内容去重展示，原始行数仍保留；B两版本均为文档级模型预测。</p>
    {!visible.length && <div className="notice-info">当前条件没有需求摘录，请放宽筛选。</div>}
    {visible.slice(0,limit).map(r => <article className="needs-evidence-card" key={r.sentence_id}>
      <strong>{r.sentence_id} · {r.doc_primary_brand} · {r.date || '日期缺失'}</strong><p>{r.raw_excerpt}</p>
      <small>来源 {r.doc_id}；原26类：{r.legacy_topic_id} {r.legacy_topic_label}；需求涉及品牌：{r.need_brand_review_status === 'not_annotated' ? '未标注' : r.need_involved_brands_json}</small>
      <details><summary>查看来源全文、B/C/E背景与证据边界</summary><p>{r.doc_text}</p>
        <h4>B 文档情感版本审计 {r.sentiment_versions_disagree ? '（存在冲突）' : ''}</h4>{r.document_sentiment_versions.map((b: R) => <p key={b.sentiment_version}>{b.sentiment_version}：{b.doc_sentiment_prediction}；置信度{b.doc_sentiment_confidence || '未提供'}。不是需求句人工情感标签。</p>)}
        <h4>C 观点（{r.competitor_opinions.length}项；原始{r.source_opinion_rows}行）</h4>{r.competitor_opinions.length ? r.competitor_opinions.map((c: R) => <p key={c.opinion_id}>{c.opinion_brand} / {c.opinion_aspect} / {c.opinion_sentiment_prediction}：{c.opinion_evidence}<br/><small>来源 {c.doc_id}；{c.opinion_id}；观点级抽取或预测。</small></p>) : <p>无关联观点；不补造。</p>}
        <h4>E 营销背景</h4>{[...r.marketing_thread_links,...r.marketing_context_candidates].map((e: R,i: number) => <p key={i}>{e.event_id}：{e.association_scope}；{e.link_reason}<br/>来源 {e.case_doc_id || e.doc_id}。仅关联背景，不证明原句提及活动或存在营销因果。</p>)}{!r.marketing_thread_links.length && !r.marketing_context_candidates.length && <p>无关联背景。</p>}
      </details>
    </article>)}
    {visible.length > limit && <button onClick={() => setLimit(x => x + 20)}>再显示20段</button>}
    <details><summary>数据口径与尚待确认事项</summary>{data.caveats.map((c: string) => <p key={c}>{c}</p>)}<p>原18条逐句证据签核仍保留待确认；D0234-01的不确定意见未被改为同意。全部18组主题实验及分类原始产物保持冻结。</p></details>
  </section>;
}
