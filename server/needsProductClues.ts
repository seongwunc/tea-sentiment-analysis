import { DataStore, readTextFile } from './dataStore.js';

interface LegacyExcerpt { id: string; doc: string; brand: string; month: string; topic: string; type: string; sentence: string }
// Display hints only. Never replace the historical human topic/type or create gold labels.
export function expressionHint(row: LegacyExcerpt) {
  const text = row.sentence;
  if (row.topic === '回归旧品') {
    const request = text.match(/希望.{0,10}(?:回归|返场|上架)|求.{0,4}(?:回归|返场)|等你回归|回归一下|快点上架|想喝以前|会再出.{0,12}[嘛吗]|回归我可以/);
    if (request) return { group: 'request', label: '明确诉求措辞线索', matched: request[0] };
    if (/怀念|以前|曾经|白月光|喜欢|爱上/.test(text)) return { group: 'discussion', label: '怀念或偏好表达，未据此认定希望回归', matched: '' };
    if (/下架|下线|消失|没回归|没有回归|最后一次/.test(text)) return { group: 'discussion', label: '下架或供应情况讨论，未据此认定希望回归', matched: '' };
  }
  if (row.topic === '减少甜度') {
    const request = text.match(/希望.{0,8}(?:糖|甜)|建议.{0,8}(?:糖|甜)|少放.{0,3}糖|有没有不甜的|想喝清爽的/);
    if (request) return { group: 'request', label: '明确甜度偏好或诉求措辞线索', matched: request[0] };
    if (/太淡|不够甜/.test(text)) return { group: 'discussion', label: '偏淡或甜感不足反馈，不能解释为继续减糖', matched: '' };
    if (/调糖|分甜|分糖|不额外加糖|不另外加糖/.test(text) && /甜|糖浆/.test(text)) return { group: 'discussion', label: '涉及糖度选择与实际甜感，需结合全文核对', matched: '' };
    return { group: 'discussion', label: '主观甜感或相关讨论，不自动视为明确减糖诉求', matched: '' };
  }
  if (row.topic === '口味改进') {
    const request = text.match(/希望.{0,10}(?:改|味|口感)|建议.{0,10}(?:改|味|配料)|能不能.{0,10}(?:改|加|少)|请.{0,5}(?:改进|调整)/);
    if (request) return { group: 'request', label: '明确改进措辞线索，未证实问题成因', matched: request[0] };
    if (/太淡|没.{0,2}味|没有味|寡淡/.test(text)) return { group: 'discussion', label: '风味偏淡反馈，未证实制作或配方错误', matched: '' };
    return { group: 'discussion', label: '口味体验反馈，未证实制作或配方错误', matched: '' };
  }
  return { group: 'discussion', label: '相关讨论，表达性质需逐句核对', matched: '' };
}

export function getNeedsProductClues(store: DataStore) {
  const html = readTextFile('modules/needs/output/assets/需求洞察报告.html');
  const match = html?.match(/const ROWS=(\[.*?\]);/s);
  if (!match) throw new Error('Historical need excerpts unavailable');
  const rows = JSON.parse(match[1]) as LegacyExcerpt[];
  const topics = new Set(['减少甜度', '回归旧品', '口味改进']);
  return {
    scope: 'historical400', authority_docs: store.docs.length,
    total_excerpts: rows.length, total_source_docs: new Set(rows.map(r => r.doc)).size,
    brand_basis: 'A模块来源文档主品牌；不自动代表观点或需求涉及品牌',
    filters: { report_brand: true, top_brand: false, top_date: false, top_category: false },
    hint_protocol: '有限措辞规则仅辅助阅读，不是人工确认或模型预测；未命中不能推断不存在需求，不改变原主题和类型。',
    rows: rows.filter(r => topics.has(r.topic)).map(r => {
      const source = store.docMap.get(r.doc);
      return { ...r, legacy_brand: r.brand, brand: source?.brand_primary || '',
        source_found: !!source, date: source?.date || '', categories: source?.categories || '',
        source_text: source?.text_clean || '', source_text_kind: 'A模块text_clean清洗正文（非原网页）',
        hint: expressionHint(r) };
    }),
  };
}
