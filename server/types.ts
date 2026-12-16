export const BRANDS = ['喜茶', '蜜雪冰城', '霸王茶姬', '茉莉奶白', '一点点'] as const;
export const CATEGORIES = ['奶茶', '果茶', '纯茶', '咖啡'] as const;
export const ASPECT_ORDER = ['口味', '价格', '健康', '包装', '服务', '门店', '营销', '品牌', '其他'] as const;

export interface FilterParams {
  mainBrand: string;
  competitors: string[];
  dateRange: [string, string];
  categories: string[];
  validOnly: boolean;
  docType: '全部' | '笔记' | '评论';
}

export interface DocRecord {
  doc_id: string;
  doc_type: 'note' | 'comment';
  date: string; // YYYY-MM-DD
  month: string; // YYYY-MM
  brand_primary: string;
  brands: string;
  products: string;
  categories: string;
  likes: number;
  ip_region: string;
  text_clean: string;
  is_low_info: number;
  is_dup_text: number;
  is_official?: number;
  is_ad?: number;
}

export interface SentimentRow {
  doc_id: string;
  sentiment: 'pos' | 'neu' | 'neg';
  sentiment_score: number;
  confidence: number;
  aspects: string;
  aspect_sentiments: string;
  is_analyzed: number;
}

export interface ComparisonPair {
  pair_id: string;
  doc_id: string;
  sentence: string;
  brand_a: string;
  brand_b: string;
  dimension: string;
  winner: 'a' | 'b' | 'tie' | 'none' | string;
  confidence: number;
  source: string;
}

export interface SubstitutionEdge {
  source_brand: string;
  target_brand: string;
  weight: number;
  doc_count: number;
  evidence_doc_ids: string;
}

export interface BrandOpinionRow {
  doc_id: string;
  brand: string;
  dimension: string;
  sentiment: 'pos' | 'neu' | 'neg';
  evidence: string;
  doc_type: string;
  date: string;
}

export interface AspectNetRow {
  brand: string;
  aspect: string;
  mentions: number;
  net: number;
  others_avg: number;
  reliable: boolean;
}

export interface DocNeedRow {
  doc_id: string;
  need_type: string;
  topic_id: string;
  sentence: string;
  intensity: number;
  sentiment: string;
}

export interface NeedTopicRow {
  topic_id: string;
  topic_label: string;
  keywords: string;
  doc_count: number;
  share_pct: number;
}

export interface OpportunityRow {
  topic_id: string;
  frequency: number;
  dissatisfaction: number;
  opportunity_score: number;
  suggestion: string;
}

export interface NewProductIdeaRow {
  idea_id: string;
  idea: string;
  target_topic_ids: string;
  evidence_doc_ids: string;
  rationale: string;
}

export interface EventRow {
  event_id: string;
  brand: string;
  event_name: string;
  start_date: string;
  end_date: string;
  event_type: string;
  channel: string;
  source_url: string;
  notes: string;
}

export interface EventImpactRow {
  event_id: string;
  window_days: number;
  metric: string;
  pre_value: number;
  post_value: number;
  lift_pct: number;
  p_value: string;
  conclusion: string;
}

export interface EventCaseRow {
  event_id: string;
  doc_id: string;
  case_type: string;
  reason: string;
}

export interface BrandSummaryRow {
  brand: string;
  docs: number;
  notes: number;
  comments: number;
  valid_docs: number;
  users: number;
  first_month: string;
  last_month: string;
  likes_sum: number;
  likes_median_nonzero: number;
  avg_text_len: number;
}

export interface BrandComentionRow {
  brand_a: string;
  brand_b: string;
  note_docs: number;
  comment_docs: number;
  total_docs: number;
}

export interface BrandMonthRow {
  month: string;
  brand: string;
  notes: number;
  comments: number;
  docs: number;
  valid: number;
}
