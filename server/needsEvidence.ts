import fs from 'node:fs';
import path from 'node:path';
import { parse } from 'csv-parse/sync';
import { DataStore, filterDocs, ROOT } from './dataStore.js';
import { FilterParams } from './types.js';
type Row = Record<string, string>;
const BASE = 'modules/needs/integration/20261213_cross_module_v1/data/';
const HOLDOUT = 'docs/d_final_single_20261215_v2/';
const CONFIRMED = 'modules/needs/integration/20261214_review_confirmed_v3/data/';
function csv(file: string): Row[] {
  return parse(fs.readFileSync(path.join(ROOT, file), 'utf8'), { columns: true, bom: true, skip_empty_lines: true });
}
function json(file: string): any { return JSON.parse(fs.readFileSync(path.join(ROOT, file), 'utf8')); }
let cached: ReturnType<typeof load> | null = null;
function load() {
  return {
    excerpts: csv(BASE + 'need_excerpts.csv'), assignments: csv(BASE + 'd_all18_assignments.csv'),
    topics: csv(BASE + 'd_topic_catalog.csv'), manual: csv(BASE + 'manual26_topics.csv'),
    reviews: csv(CONFIRMED + 'topic_review_confirmed_v3.csv'),
    proposals: csv(CONFIRMED + 'semantic_revision_proposals_confirmed_v3.csv'),
    sentiments: csv(BASE + 'b_document_sentiments.csv'), opinions: csv(BASE + 'c_opinions.csv'),
    eventLinks: csv(BASE + 'need_e_case_links.csv'), eventCandidates: csv(BASE + 'need_e_context_candidates.csv'),
    events: csv(BASE + 'e_events.csv'),
    comparison: csv('modules/needs/experiments/runs/20261213_five_brand_qwen_v1/four_methods_comparison.csv'),
    perBrand: csv('modules/needs/experiments/runs/20261213_five_brand_qwen_v1/brand_four_methods_comparison.csv'),
    holdout: fs.existsSync(path.join(ROOT, HOLDOUT + 'COMPLETE.json')) ? {
      scope: '单人复核、AI辅助的留出测试；250句预测，235句评分，15句不确定；标签覆盖率94%；不是双人盲标金标准',
      n_inputs: 250, n_scored: 235, n_uncertain: 15, coverage: 0.94,
      methods: csv(HOLDOUT + 'four_methods_holdout235.csv'), by_brand: csv(HOLDOUT + 'by_brand_holdout235.csv'),
      qwen_format: json(HOLDOUT + 'qwen_format_audit.json'),
    } : null,
    topicSelection: json('modules/needs/experiments/runs/20261213_topics_v3/selection.json'),
  };
}
export function getNeedsEvidence(store: DataStore, params: FilterParams) {
  const d = cached ||= load();
  const docs = filterDocs(store, params);
  const ids = new Set(docs.map(x => x.doc_id));
  const brands = new Set([params.mainBrand, ...params.competitors]);
  const selected = d.excerpts.filter(x => ids.has(x.doc_id) && brands.has(store.docMap.get(x.doc_id)?.brand_primary || ''));
  const selectedIds = new Set(selected.map(x => x.sentence_id));
  const trialIds = ['lda_k10_s42', 'bertopic_m25_s42_zh', 'bertopic_m8_s42_zh'];
  const assignments = d.assignments.filter(x => selectedIds.has(x.sentence_id) && trialIds.includes(x.trial));
  const topicKeys = new Map<string, string[]>();
  for (const a of assignments) {
    const keys = topicKeys.get(a.sentence_id) || []; keys.push(a.model_topic_key); topicKeys.set(a.sentence_id, keys);
  }
  const proposed = new Map(d.proposals.map(x => [`topics_v3:${x.trial}:${x.topic_id}`, x]));
  const reviews = new Map(d.reviews.map(x => [`topics_v3:${x.trial}:${x.topic_id}`, x]));
  const topics = d.topics.filter(x => trialIds.includes(x.trial)).map(x => {
    const members = assignments.filter(a => a.model_topic_key === x.model_topic_key);
    const proposal = proposed.get(x.model_topic_key); const review = reviews.get(x.model_topic_key);
    const label = x.model_topic_id === '-1' ? '离群文本（未归入主题）' : (proposal?.suggested_label_from_comment || review?.proposed_label || x.keywords);
    return { ...x, trial: x.trial, model_topic_id: x.model_topic_id, model_topic_key: x.model_topic_key, display_label: label, frozen_label: review?.proposed_label || '',
      label_layer: proposal ? 'confirmed_semantic_display_overlay' : 'reviewed_display_overlay',
      human_comment: review?.human_comment || '', review_status: review?.review_state_current || 'not_reviewed',
      selected_excerpts: members.length, selected_docs: new Set(members.map(a => a.doc_id)).size,
      source_brands: Object.fromEntries([...brands].map(b => [b, members.filter(a => store.docMap.get(a.doc_id)?.brand_primary === b).length])),
    };
  });
  const rows = selected.map(x => {
    const doc = store.docMap.get(x.doc_id)!;
    const sentiments = d.sentiments.filter(s => s.doc_id === x.doc_id);
    const opinions = d.opinions.filter(s => s.doc_id === x.doc_id);
    const uniqueOpinions = [...new Map(opinions.map(o => [JSON.stringify([o.opinion_brand, o.opinion_aspect, o.opinion_sentiment_prediction, o.opinion_evidence]), o])).values()];
    return { ...x, sentence_id: x.sentence_id, doc_id: x.doc_id, doc_primary_brand: doc.brand_primary, date: doc.date, categories: doc.categories,
      doc_text: doc.text_clean, topic_keys: topicKeys.get(x.sentence_id) || [],
      document_sentiment_versions: sentiments,
      sentiment_versions_disagree: new Set(sentiments.map(s => s.doc_sentiment_prediction)).size > 1,
      competitor_opinions: uniqueOpinions, source_opinion_rows: opinions.length,
      marketing_thread_links: d.eventLinks.filter(e => e.sentence_id === x.sentence_id),
      marketing_context_candidates: d.eventCandidates.filter(e => e.sentence_id === x.sentence_id),
    };
  });
  return {
    version: 'D_delivery_20261215', authority: 'dataset/processed/documents.csv', authority_docs: store.docs.length,
    corpus: { version: 'topics_v3', excerpts: d.excerpts.length, docs: new Set(d.excerpts.map(x => x.doc_id)).size, frozen_models: 18, manual_topics: 26 },
    scope: { selected_excerpts: rows.length, selected_docs: new Set(rows.map(x => x.doc_id)).size,
      main_brand_excerpts: rows.filter(x => x.doc_primary_brand === params.mainBrand).length,
      sentiment_conflict_docs: new Set(rows.filter(x => x.sentiment_versions_disagree).map(x => x.doc_id)).size,
      brands: [...brands], brand_field: 'A.doc_primary_brand; not opinion_brand or need_involved_brand' },
    classification: { scope: '五品牌v2固定204句开发集；不随顶部筛选改变；不是独立测试', train: 601, dev: 204,
      main_candidate: 'bert_seed42_primary', methods: d.comparison, by_brand: d.perBrand, final_test_status: d.holdout ? 'completed_single_human_review_235_of_250' : 'not_available' },
    holdout: d.holdout,
    topic_selection: d.topicSelection, topics, manual_topics: d.manual, rows, events: d.events,
    caveats: ['需求涉及品牌与句级情感尚未人工标注；不由文档品牌或B情感自动代填。',
      'B两份情感仅用于差异审计，尚未指定正式版本；C为观点级预测与抽取，E为讨论串或品牌日期背景。',
      '展示名称是已确认审阅的独立说明层；不改变冻结主题成员、18组模型或原26类。',
      '主题频率不等于未满足需求；本页不生成新的机会分数或营销因果结论。'],
  };
}

export function buildDDeliverySummary(store: DataStore, params: FilterParams): string {
  const d = getNeedsEvidence(store, params);
  return `\n\n## D模块新增实验与证据层\n\n五品牌v2使用601句训练、204句开发；规则F1=0.5000，TF-IDF=0.6621，BERT seed42=0.7244，Qwen严格零样本=0.5699。上述为固定开发集成绩，不是独立测试。${d.holdout ? `留出测试已完成250句预测，235句明确标签评分，15句不确定排除，覆盖率94%。标签由一人逐句复核并有AI辅助，非双人盲标。测试F1：${d.holdout.methods.map(m => `${m.method}=${Number(m.f1).toFixed(4)}`).join("，")}。不使用这些结果继续调参。` : "留出测试汇总尚未载入。"}\n\n当前筛选（主品牌及所选竞品，按A文档主品牌）命中topics_v3摘录${d.scope.selected_excerpts}段、${d.scope.selected_docs}个来源文档。全语料310段302文档，原26类继续保留；自动模型共18组，主LDA10主题、主BERTopic4主题、辅助细粒度16主题。\n\nB情感有${d.scope.sentiment_conflict_docs}个当前来源文档存在版本冲突；两份预测仅做背景审计。C观点级情感与E关联背景不作为需求句人工标签。不据此生成新机会分数或因果判断。\n\n原句证据ID示例：${d.rows.slice(0, 5).map(r => `${r.sentence_id}（${r.doc_id}）`).join('、') || '当前无匹配'}。`;
}
