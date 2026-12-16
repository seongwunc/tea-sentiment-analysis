import fs from 'node:fs';
import path from 'node:path';
import { parse } from 'csv-parse/sync';
import {
  AspectNetRow,
  BRANDS,
  BrandComentionRow,
  BrandMonthRow,
  BrandOpinionRow,
  BrandSummaryRow,
  ComparisonPair,
  DocNeedRow,
  DocRecord,
  EventCaseRow,
  EventImpactRow,
  EventRow,
  FilterParams,
  NeedTopicRow,
  NewProductIdeaRow,
  OpportunityRow,
  SentimentRow,
  SubstitutionEdge,
} from './types.js';

export const ROOT = process.cwd();

function readCsv<T = Record<string, string>>(relPath: string): T[] {
  const full = path.join(ROOT, relPath);
  if (!fs.existsSync(full)) return [];
  const raw = fs.readFileSync(full, 'utf-8');
  return parse(raw, {
    columns: true,
    bom: true,
    skip_empty_lines: true,
    relax_quotes: true,
    relax_column_count: true,
  }) as T[];
}

function readJson<T = any>(relPath: string): T | null {
  const full = path.join(ROOT, relPath);
  if (!fs.existsSync(full)) return null;
  try {
    return JSON.parse(fs.readFileSync(full, 'utf-8')) as T;
  } catch {
    return null;
  }
}

export function readTextFile(relPath: string): string | null {
  const full = path.join(ROOT, relPath);
  if (!fs.existsSync(full)) return null;
  return fs.readFileSync(full, 'utf-8');
}

function parseCount(val: string | undefined): number {
  if (!val) return 0;
  const s = String(val).trim().replace(/[,，]/g, '');
  const m = s.match(/^([0-9]+(?:\.[0-9]+)?)\s*([万千wWkK]?)/);
  if (!m) return 0;
  const num = parseFloat(m[1]);
  const unit = m[2];
  const mult = unit === '万' || unit === 'w' || unit === 'W' ? 10000 : unit === '千' || unit === 'k' || unit === 'K' ? 1000 : 1;
  return Math.round(num * mult);
}

function cleanText(raw: string): string {
  return (raw || '')
    .replace(/\u200b/g, '')
    .replace(/\xa0/g, ' ')
    .replace(/https?:\/\/\S+|www\.\S+/g, ' ')
    .replace(/#[^#\n]{1,40}#/g, ' ')
    .replace(/#[^\s#]{1,40}/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function pickPrimaryBrand(brandsStr: string, fallbackText = ''): string {
  const parts = (brandsStr || '').split('|').map((s) => s.trim()).filter(Boolean);
  for (const p of parts) {
    if ((BRANDS as readonly string[]).includes(p)) return p;
  }
  for (const b of BRANDS) {
    if (fallbackText.includes(b)) return b;
  }
  return parts[0] || '';
}

export interface DataStore {
  docs: DocRecord[];
  docMap: Map<string, DocRecord>;
  sentRows: SentimentRow[];
  sentMap: Map<string, SentimentRow>;
  pairs: ComparisonPair[];
  edges: SubstitutionEdge[];
  brandOpinions: BrandOpinionRow[];
  aspectNet: AspectNetRow[];
  docNeeds: DocNeedRow[];
  needTopics: NeedTopicRow[];
  opportunity: OpportunityRow[];
  ideas: NewProductIdeaRow[];
  events: EventRow[];
  eventImpact: EventImpactRow[];
  eventCases: EventCaseRow[];
  marketingData: any;
  brandSummary: BrandSummaryRow[];
  brandComention: BrandComentionRow[];
  brandMonth: BrandMonthRow[];
  quality: any;
  manifest: any;
  benchmarks: Record<string, any>;
  minDate: string;
  maxDate: string;
  defaultStartDate: string;
}

let cachedStore: DataStore | null = null;

export function getDataStore(): DataStore {
  if (cachedStore) return cachedStore;

  const quality = readJson('dataset/processed/data_quality.json');
  const manifest = readJson('dataset/MANIFEST.json');

  const brandSummary = readCsv<any>('dataset/stats/brand_summary.csv').map((r) => ({
    brand: r.brand,
    docs: Number(r.docs || 0),
    notes: Number(r.notes || 0),
    comments: Number(r.comments || 0),
    valid_docs: Number(r.valid_docs || 0),
    users: Number(r.users || 0),
    first_month: r.first_month || '',
    last_month: r.last_month || '',
    likes_sum: Number(r.likes_sum || 0),
    likes_median_nonzero: Number(r.likes_median_nonzero || 0),
    avg_text_len: Number(r.avg_text_len || 0),
  }));

  const brandComention = readCsv<any>('dataset/stats/brand_comention.csv').map((r) => ({
    brand_a: r.brand_a,
    brand_b: r.brand_b,
    note_docs: Number(r.note_docs || 0),
    comment_docs: Number(r.comment_docs || 0),
    total_docs: Number(r.total_docs || 0),
  }));

  const brandMonth = readCsv<any>('dataset/stats/brand_month.csv').map((r) => ({
    month: r.month,
    brand: r.brand,
    notes: Number(r.notes || 0),
    comments: Number(r.comments || 0),
    docs: Number(r.docs || 0),
    valid: Number(r.valid || 0),
  }));

  const sentRows = readCsv<any>('modules/voice/output/doc_sentiment.csv').map((r) => ({
    doc_id: r.doc_id,
    sentiment: (r.sentiment || 'neu') as 'pos' | 'neu' | 'neg',
    sentiment_score: Number(r.sentiment_score || 0),
    confidence: Number(r.confidence || 0),
    aspects: r.aspects || '',
    aspect_sentiments: r.aspect_sentiments || '',
    is_analyzed: Number(r.is_analyzed ?? 1),
  }));
  const sentMap = new Map<string, SentimentRow>();
  for (const s of sentRows) {
    sentMap.set(s.doc_id, s);
  }

  const brandOpinions = readCsv<any>('modules/competitor/output/brand_opinions.csv').map((r) => ({
    doc_id: r.doc_id,
    brand: r.brand,
    dimension: r.dimension,
    sentiment: (r.sentiment || 'neu') as 'pos' | 'neu' | 'neg',
    evidence: r.evidence || '',
    doc_type: r.doc_type || 'comment',
    date: (r.date || '').slice(0, 10),
  }));

  const pairs = readCsv<any>('modules/competitor/output/comparison_pairs.csv').map((r) => ({
    pair_id: r.pair_id,
    doc_id: r.doc_id,
    sentence: r.sentence || '',
    brand_a: r.brand_a || '',
    brand_b: r.brand_b || '',
    dimension: r.dimension || '',
    winner: r.winner || 'none',
    confidence: Number(r.confidence || 0),
    source: r.source || '',
  }));

  const edges = readCsv<any>('modules/competitor/output/substitution_edges.csv').map((r) => ({
    source_brand: r.source_brand,
    target_brand: r.target_brand,
    weight: Number(r.weight || 0),
    doc_count: Number(r.doc_count || 0),
    evidence_doc_ids: r.evidence_doc_ids || '',
  }));

  const aspectNet = readCsv<any>('modules/voice/output/assets/aspect_net.csv').map((r) => ({
    brand: r.brand,
    aspect: r.aspect,
    mentions: Number(r.mentions || 0),
    net: Number(r.net || 0),
    others_avg: Number(r.others_avg || 0),
    reliable: String(r.reliable).toLowerCase() === 'true',
  }));

  const docNeeds = readCsv<any>('modules/needs/output/doc_needs.csv').map((r) => ({
    doc_id: r.doc_id,
    need_type: r.need_type || '',
    topic_id: r.topic_id || '',
    sentence: r.sentence || '',
    intensity: Number(r.intensity || 0),
    sentiment: r.sentiment || '',
  }));

  const needTopics = readCsv<any>('modules/needs/output/need_topics.csv').map((r) => ({
    topic_id: r.topic_id,
    topic_label: r.topic_label,
    keywords: r.keywords || '',
    doc_count: Number(r.doc_count || 0),
    share_pct: Number(r.share_pct || 0),
  }));

  const opportunity = readCsv<any>('modules/needs/output/opportunity.csv').map((r) => ({
    topic_id: r.topic_id,
    frequency: Number(r.frequency || 0),
    dissatisfaction: Number(r.dissatisfaction || 0),
    opportunity_score: Number(r.opportunity_score || 0),
    suggestion: r.suggestion || '',
  }));

  const ideas = readCsv<any>('modules/needs/output/new_product_ideas.csv').map((r) => ({
    idea_id: r.idea_id,
    idea: r.idea || '',
    target_topic_ids: r.target_topic_ids || '',
    evidence_doc_ids: r.evidence_doc_ids || '',
    rationale: r.rationale || '',
  }));

  const events = readCsv<any>('modules/marketing/output/events.csv').map((r) => ({
    event_id: r.event_id,
    brand: r.brand,
    event_name: r.event_name,
    start_date: r.start_date || '',
    end_date: r.end_date || '',
    event_type: r.event_type || '',
    channel: r.channel || '',
    source_url: r.source_url || '',
    notes: r.notes || '',
  }));

  const eventImpact = readCsv<any>('modules/marketing/output/event_impact.csv').map((r) => ({
    event_id: r.event_id,
    window_days: Number(r.window_days || 7),
    metric: r.metric || '',
    pre_value: Number(r.pre_value || 0),
    post_value: Number(r.post_value || 0),
    lift_pct: Number(r.lift_pct || 0),
    p_value: r.p_value || '',
    conclusion: r.conclusion || '',
  }));

  const eventCases = readCsv<any>('modules/marketing/output/event_cases.csv').map((r) => ({
    event_id: r.event_id,
    doc_id: r.doc_id,
    case_type: r.case_type || '',
    reason: r.reason || '',
  }));

  const marketingData = readJson('modules/marketing/output/marketing_data.json');

  const benchmarks: Record<string, any> = {
    情感: readJson('modules/voice/output/benchmark.json'),
    比较句: readJson('modules/competitor/output/benchmark.json'),
    需求: readJson('modules/needs/output/benchmark.json'),
    营销: readJson('modules/marketing/output/benchmark.json'),
  };

  // A is the sole document authority. Never synthesize metadata from B/C/D excerpts.
  const authorityPath = 'dataset/processed/documents.csv';
  if (!fs.existsSync(path.join(ROOT, authorityPath))) throw new Error(`Missing authority: ${authorityPath}`);
  const docMap = new Map<string, DocRecord>();
  const docs: DocRecord[] = readCsv<Record<string, string>>(authorityPath).map((r) => {
    if (!r.doc_id || docMap.has(r.doc_id)) throw new Error(`Invalid/duplicate A doc_id: ${r.doc_id}`);
    if (r.doc_type !== 'note' && r.doc_type !== 'comment') throw new Error(`Invalid doc_type: ${r.doc_id}`);
    const doc: DocRecord = {
      doc_id: r.doc_id, doc_type: r.doc_type, date: r.date || '', month: r.month || '',
      brand_primary: r.brand_primary || '', brands: r.brands_all || '', products: r.products || '',
      categories: r.categories || '', likes: Number(r.likes || 0), ip_region: r.ip_region || '',
      text_clean: r.text_clean || '', is_low_info: Number(r.is_low_info), is_dup_text: Number(r.is_dup_text),
      is_official: Number(r.is_official), is_ad: Number(r.is_ad),
    };
    if (![0, 1].includes(doc.is_low_info) || ![0, 1].includes(doc.is_dup_text)) throw new Error(`Invalid A quality flags: ${r.doc_id}`);
    docMap.set(doc.doc_id, doc);
    return doc;
  });

  // Compute min/max dates across docs
  const validDates = docs.map((d) => d.date).filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort();
  if (!validDates.length) throw new Error('A documents have no valid dates');
  const minDate = validDates[0];
  const maxDate = validDates[validDates.length - 1];

  const maxDt = new Date(maxDate + 'T00:00:00Z');
  const defStartDt = new Date(maxDt.getTime() - 180 * 86400 * 1000);
  const defStartStr = defStartDt.toISOString().slice(0, 10);
  const defaultStartDate = defStartStr < minDate ? minDate : defStartStr;

  cachedStore = {
    docs,
    docMap,
    sentRows,
    sentMap,
    pairs,
    edges,
    brandOpinions,
    aspectNet,
    docNeeds,
    needTopics,
    opportunity,
    ideas,
    events,
    eventImpact,
    eventCases,
    marketingData,
    brandSummary,
    brandComention,
    brandMonth,
    quality,
    manifest,
    benchmarks,
    minDate,
    maxDate,
    defaultStartDate,
  };

  return cachedStore;
}

export function filterDocs(store: DataStore, params: Partial<FilterParams>): DocRecord[] {
  const validOnly = params.validOnly !== false;
  const docType = params.docType || '全部';
  const dateRange = params.dateRange;
  const categories = params.categories || [];

  return store.docs.filter((d) => {
    if (validOnly && (d.is_low_info !== 0 || d.is_dup_text !== 0)) return false;
    if (docType === '笔记' && d.doc_type !== 'note') return false;
    if (docType === '评论' && d.doc_type !== 'comment') return false;
    if (dateRange && dateRange.length === 2) {
      if (!d.date) return false;
      if (d.date < dateRange[0] || d.date > dateRange[1]) return false;
    }
    if (categories.length > 0) {
      const docCats = (d.categories || '').split('|').filter(Boolean);
      if (!categories.some((c) => docCats.includes(c))) return false;
    }
    return true;
  });
}

export function recommendCompetitors(store: DataStore, main: string): { ranked: string[]; basis: string } {
  const scores = new Map<string, number>();
  let basis = '';

  if (store.pairs.length > 0) {
    for (const row of store.pairs) {
      if (row.brand_a === main && (BRANDS as readonly string[]).includes(row.brand_b) && row.brand_b !== main) {
        scores.set(row.brand_b, (scores.get(row.brand_b) || 0) + 1);
      } else if (row.brand_b === main && (BRANDS as readonly string[]).includes(row.brand_a) && row.brand_a !== main) {
        scores.set(row.brand_a, (scores.get(row.brand_a) || 0) + 1);
      }
    }
    if (scores.size > 0) basis = 'C 比较句';
  }

  if (scores.size === 0 && store.brandComention.length > 0) {
    for (const row of store.brandComention) {
      if (row.brand_a === main) {
        scores.set(row.brand_b, (scores.get(row.brand_b) || 0) + row.total_docs);
      } else if (row.brand_b === main) {
        scores.set(row.brand_a, (scores.get(row.brand_a) || 0) + row.total_docs);
      }
    }
    if (scores.size > 0) basis = '品牌共现';
  }

  if (scores.size === 0 && store.brandSummary.length > 0) {
    for (const row of store.brandSummary) {
      if (row.brand !== main) {
        scores.set(row.brand, row.docs);
      }
    }
    basis = '品牌声量';
  }

  let ranked = Array.from(scores.entries())
    .sort((a, b) => b[1] - a[1])
    .map(([b]) => b)
    .filter((b) => (BRANDS as readonly string[]).includes(b) && b !== main);

  if (ranked.length === 0) {
    ranked = BRANDS.filter((b) => b !== main);
  }
  return { ranked, basis };
}
