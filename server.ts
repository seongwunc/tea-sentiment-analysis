import { getNeedsProductClues } from './server/needsProductClues.js';
import express from 'express';
import { getNeedsEvidence, buildDDeliverySummary } from './server/needsEvidence.js';
import path from 'node:path';
import fs from 'node:fs';
import { createServer as createViteServer } from 'vite';
import { parse } from 'csv-parse/sync';
import {
  BRANDS,
  CATEGORIES,
  ASPECT_ORDER,
  FilterParams,
} from './server/types.js';
import {
  ROOT,
  filterDocs,
  getDataStore,
  readTextFile,
  recommendCompetitors,
} from './server/dataStore.js';
import { analyzeIssues } from './server/issueMiner.js';
import { buildBrief, buildReport } from './server/reportBuilder.js';
import { makeCommentUploadRouter } from './server/commentUpload.js';
import {
  buildEvidencePack,
  generateInsight,
  isAiConfigured,
} from './server/aiInsight.js';
import {
  getEnhancedMarketingHtml,
  getEnhancedVoiceHtml,
  getNeedsReportHtml,
} from './server/htmlEnhancer.js';

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || '127.0.0.1';

function normalizeParams(body: any, store: ReturnType<typeof getDataStore>): FilterParams {
  const mainBrand = (BRANDS as readonly string[]).includes(body?.mainBrand)
    ? body.mainBrand
    : BRANDS[0];
  const competitors = Array.isArray(body?.competitors)
    ? body.competitors.filter((b: string) => (BRANDS as readonly string[]).includes(b) && b !== mainBrand)
    : [];
  const start = typeof body?.dateRange?.[0] === 'string' && body.dateRange[0] ? body.dateRange[0] : store.defaultStartDate;
  const end = typeof body?.dateRange?.[1] === 'string' && body.dateRange[1] ? body.dateRange[1] : store.maxDate;
  const categories = Array.isArray(body?.categories)
    ? body.categories.filter((c: string) => (CATEGORIES as readonly string[]).includes(c))
    : [];
  const validOnly = body?.validOnly !== false;
  const docType: FilterParams['docType'] =
    body?.docType === '笔记' || body?.docType === '评论' ? body.docType : '全部';

  return {
    mainBrand,
    competitors,
    dateRange: [start, end],
    categories,
    validOnly,
    docType,
  };
}

function readCsvRows(relPath: string) {
  const full = path.join(ROOT, relPath);
  if (!fs.existsSync(full)) return [];
  return parse(fs.readFileSync(full, 'utf-8'), {
    columns: true,
    bom: true,
    skip_empty_lines: true,
    relax_quotes: true,
    relax_column_count: true,
  });
}

async function startServer() {
  const app = express();
  app.use('/api/comments', makeCommentUploadRouter(ROOT));
  app.use(express.json({ limit: '2mb' }));

  app.get('/api/health', (_req, res) => {
    const store = getDataStore();
    res.json({ ok: true, docs: store.docs.length });
  });

  app.get('/api/bootstrap', (_req, res) => {
    const store = getDataStore();
    const recMap: Record<string, { ranked: string[]; basis: string }> = {};
    for (const b of BRANDS) {
      recMap[b] = recommendCompetitors(store, b);
    }
    res.json({
      brands: [...BRANDS],
      categories: [...CATEGORIES],
      minDate: store.minDate,
      maxDate: store.maxDate,
      defaultStartDate: store.defaultStartDate,
      manifest: store.manifest,
      quality: store.quality,
      totalDocsCount: store.quality?.output?.documents || store.docs.length,
      recommendations: recMap,
      aiConfigured: isAiConfigured(),
    });
  });

  app.post('/api/summary', (req, res) => {
    const store = getDataStore();
    const params = normalizeParams(req.body, store);
    const docsSel = filterDocs(store, params);
    const mainDocs = docsSel.filter((d) => d.brand_primary === params.mainBrand);
    const rec = recommendCompetitors(store, params.mainBrand);

    let negCount = 0;
    let sentAnalyzed = 0;
    const mainIds = new Set<string>();
    for (const d of mainDocs) {
      mainIds.add(d.doc_id);
      const s = store.sentMap.get(d.doc_id);
      if (s && s.is_analyzed === 1) {
        sentAnalyzed++;
        if (s.sentiment === 'neg') negCount++;
      }
    }

    const issueBundle = analyzeIssues(docsSel, store.sentMap, params.mainBrand, params.competitors);
    const topIssueName = issueBundle.issues[0]?.label || '暂无高发痛点';

    const topicMap = new Map(store.needTopics.map((t) => [t.topic_id, t.topic_label]));
    const topicCounts = new Map<string, number>();
    let mainNeedsCount = 0;
    for (const dn of store.docNeeds) {
      if (!mainIds.has(dn.doc_id)) continue;
      mainNeedsCount++;
      const lbl = topicMap.get(dn.topic_id) || dn.topic_id;
      topicCounts.set(lbl, (topicCounts.get(lbl) || 0) + 1);
    }
    let topNeedTopic = '暂无需求记录';
    let topNeedHits = -1;
    for (const [lbl, cnt] of topicCounts.entries()) {
      if (cnt > topNeedHits) {
        topNeedHits = cnt;
        topNeedTopic = lbl;
      }
    }

    res.json({
      filteredCount: docsSel.length,
      mainBrandCount: mainDocs.length,
      mainSharePct: docsSel.length ? Number(((mainDocs.length / docsSel.length) * 100).toFixed(1)) : 0,
      mainNegRate: sentAnalyzed ? Number(((negCount / sentAnalyzed) * 100).toFixed(1)) : 0,
      topIssueName,
      topNeedTopic,
      mainNeedsCount,
      recommended: rec.ranked,
      recBasis: rec.basis,
    });
  });

  app.get('/api/modules/voice/html', (_req, res) => {
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    res.send(getEnhancedVoiceHtml());
  });

  app.get('/api/modules/voice/artifacts', (_req, res) => {
    const store = getDataStore();
    const findingsMd = readTextFile('modules/voice/output/assets/findings.md') || '';
    const sensitivity = readCsvRows('modules/voice/output/assets/sensitivity.csv');
    const aspectNet = store.aspectNet;
    res.json({ findingsMd, sensitivity, aspectNet });
  });

  app.get('/api/modules/competitor/html', (_req, res) => {
    res.sendFile(path.resolve('modules/competitor/output/assets/competitor_report.html'));
  });

  app.post('/api/competitor/data', (req, res) => {
    const store = getDataStore();
    const params = normalizeParams(req.body, store);
    const scopeBrands = new Set([params.mainBrand, ...params.competitors]);
    const documents = filterDocs(store, params);
    const ids = new Set(documents.map(d => d.doc_id));
    const ops = store.brandOpinions.filter(o => ids.has(o.doc_id) && scopeBrands.has(o.brand));
    const totalVol = documents.filter(d => scopeBrands.has(d.brand_primary)).length;
    const dimList = ['口味', '价格', '健康', '包装', '服务', '门店', '营销', '品牌'] as const;

    const brandMetrics = [...scopeBrands].map(brand => {
      const rows = documents.filter(d => d.brand_primary === brand);
      const vol = rows.length;
      const share = totalVol ? vol / totalVol : 0;
      const bOps = ops.filter((o) => o.brand === brand);
      const dims: Record<string, { n: number; pos: number; neg: number; neu: number; rate: number }> = {};
      for (const dim of dimList) {
        const sub = bOps.filter((o) => o.dimension === dim);
        let pos = 0;
        let neg = 0;
        let neu = 0;
        for (const o of sub) {
          if (o.sentiment === 'pos') pos++;
          else if (o.sentiment === 'neg') neg++;
          else neu++;
        }
        dims[dim] = {
          n: sub.length,
          pos,
          neg,
          neu,
          rate: sub.length ? pos / sub.length : 0,
        };
      }
      return {
        brand,
        vol,
        notes: rows.filter(d => d.doc_type === 'note').length,
        comments: rows.filter(d => d.doc_type === 'comment').length,
        validDocs: rows.filter(d => !d.is_low_info && !d.is_dup_text).length,
        share,
        dims,
      };
    });

    const scopedPairs = store.pairs.filter(p => ids.has(p.doc_id) &&
      scopeBrands.has(p.brand_a) && scopeBrands.has(p.brand_b));
    const edges = store.edges.filter(e => scopeBrands.has(e.source_brand) && scopeBrands.has(e.target_brand))
      .map(e => {
        const retained = [...new Set(e.evidence_doc_ids.split('|').filter(id => ids.has(id)))];
        return { ...e, doc_count: retained.length, weight: retained.length, evidence_doc_ids: retained.join('|') };
      }).filter(e => e.doc_count > 0);

    const opinionGroups = new Map<string, Set<string>>();
    const sampleOpinions = ops.slice().sort((a, b) => b.date.localeCompare(a.date)).filter(o => {
      const key = JSON.stringify([o.brand, o.dimension, o.sentiment]);
      const seen = opinionGroups.get(key) ?? new Set<string>();
      if (!o.evidence.trim() || seen.has(o.evidence.trim())) return false;
      seen.add(o.evidence.trim());
      opinionGroups.set(key, seen);
      return true;
    });

    res.json({
      totalVol,
      brandMetrics,
      aspectOrder: [...ASPECT_ORDER],
      pairs: scopedPairs,
      scopedPairs,
      edges,
      aspectNet: store.aspectNet,
      brandMonth: store.brandMonth,
      opinionsCount: ops.length,
      sampleOpinions,
    });
  });

  app.get('/api/modules/needs/html', (_req, res) => {
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    res.send(getNeedsReportHtml());
  });

  app.get('/api/needs/product-clues', (_req, res) => {
    try { res.json(getNeedsProductClues(getDataStore())); }
    catch { res.status(500).json({ error: '历史改进线索证据加载失败，请重试。' }); }
  });

  app.post('/api/needs/evidence', (req, res) => {
    const store = getDataStore();
    const params = normalizeParams(req.body, store);
    res.json(getNeedsEvidence(store, params));
  });

  app.post('/api/needs/data', (req, res) => {
    const store = getDataStore();
    const params = normalizeParams(req.body, store);
    const docsSel = filterDocs(store, params);
    const mainDocs = docsSel.filter((d) => d.brand_primary === params.mainBrand);
    const mainIds = new Set(mainDocs.map((d) => d.doc_id));

    const topicMap = new Map(store.needTopics.map((t) => [t.topic_id, t]));
    const dn = store.docNeeds.filter((r) => mainIds.has(r.doc_id));
    const uniqueDocs = new Set(dn.map((r) => r.doc_id));
    const uniqueTopics = new Set(dn.map((r) => r.topic_id));

    const topicAggMap = new Map<string, { topic_id: string; topic_label: string; mentions: number; docSet: Set<string> }>();
    for (const r of dn) {
      const lbl = topicMap.get(r.topic_id)?.topic_label || r.topic_id;
      let cur = topicAggMap.get(r.topic_id);
      if (!cur) {
        cur = { topic_id: r.topic_id, topic_label: lbl, mentions: 0, docSet: new Set() };
        topicAggMap.set(r.topic_id, cur);
      }
      cur.mentions++;
      cur.docSet.add(r.doc_id);
    }

    const agg = Array.from(topicAggMap.values())
      .map((t) => ({
        topic_id: t.topic_id,
        topic_label: t.topic_label,
        mentions: t.mentions,
        docs: t.docSet.size,
      }))
      .sort((a, b) => b.docs - a.docs);

    const topIds = new Set(agg.slice(0, 5).map((t) => t.topic_id));
    const trendMap = new Map<string, { month: string; topic_label: string; mentions: number }>();
    for (const r of dn) {
      if (!topIds.has(r.topic_id)) continue;
      const doc = store.docMap.get(r.doc_id);
      const m = doc?.month || '';
      if (!/^\d{4}-\d{2}$/.test(m)) continue;
      const lbl = topicMap.get(r.topic_id)?.topic_label || r.topic_id;
      const key = `${m}__${lbl}`;
      let cur = trendMap.get(key);
      if (!cur) {
        cur = { month: m, topic_label: lbl, mentions: 0 };
        trendMap.set(key, cur);
      }
      cur.mentions++;
    }

    const docCountByTopic = new Map(agg.map((t) => [t.topic_id, t.docs]));
    const opportunityPoints = store.opportunity.map((o) => ({
      ...o,
      topic_label: topicMap.get(o.topic_id)?.topic_label || o.topic_id,
      doc_count: docCountByTopic.get(o.topic_id) || 0,
    }));

    const sampleNeeds = dn
      .slice()
      .sort((a, b) => (b.intensity || 0) - (a.intensity || 0))
      .slice(0, 20)
      .map((r) => ({
        ...r,
        topic_label: topicMap.get(r.topic_id)?.topic_label || r.topic_id,
      }));

    res.json({
      kpis: {
        records: dn.length,
        docs: uniqueDocs.size,
        topics: uniqueTopics.size,
      },
      topTopics: agg.slice(0, 12),
      opportunityPoints,
      topicTrends: Array.from(trendMap.values()).sort((a, b) => a.month.localeCompare(b.month)),
      ideas: store.ideas,
      sampleNeeds,
      methodDoc: readTextFile('modules/needs/output/assets/数据口径与结果.md') || '',
    });
  });

  app.get('/api/modules/marketing/html', (req, res) => {
    const store = getDataStore();
    res.setHeader('Content-Type', 'text/html; charset=utf-8');
    const { mainBrand, competitors, start, end, categories, validOnly, docType } = req.query;
    const date = (value: unknown) => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : '';
    const filters = typeof mainBrand === 'string' ? normalizeParams({
      mainBrand, docType, validOnly: validOnly !== 'false', dateRange: [date(start), date(end)],
      competitors: typeof competitors === 'string' ? [...new Set(competitors.split('|'))] : [],
      categories: typeof categories === 'string' ? categories.split('|') : [],
    }, store) : undefined;
    res.send(getEnhancedMarketingHtml(store, filters));
  });

  app.get('/api/events/snapshot', (_req, res) => {
    const file = path.join(ROOT, 'modules/events/output/events.json');
    if (!fs.existsSync(file)) { res.status(503).json({error:'事件快照缺失'}); return; }
    res.setHeader('Cache-Control', 'no-store');
    res.sendFile(file);
  });

  app.post('/api/report', (req, res) => {
    const store = getDataStore();
    const params = normalizeParams(req.body, store);
    const docsSel = filterDocs(store, params);
    const issueBundle = analyzeIssues(docsSel, store.sentMap, params.mainBrand, params.competitors);
    const reportMd = buildReport(store, docsSel, params, issueBundle, req.body?.insightMd) + buildDDeliverySummary(store, params);
    const briefMd = buildBrief(store, docsSel, params, issueBundle, req.body?.insightData);
    res.json({
      reportMd,
      briefMd,
      issueSummary: {
        negativeDocs: issueBundle.negative_docs,
        sentenceCount: issueBundle.sentence_count,
        issuesCount: issueBundle.issues.length,
      },
    });
  });

  app.post('/api/insight', async (req, res) => {
    const store = getDataStore();
    const params = normalizeParams(req.body, store);
    const reportMd = String(req.body?.reportMd || '');
    if (!reportMd) {
      return res.status(400).json({ ok: false, error: '请先生成报告。' });
    }
    const docsSel = filterDocs(store, params);
    const { evidence, evidenceIds } = buildEvidencePack(store, docsSel, params.mainBrand);
    const result = await generateInsight(reportMd, evidence, params.mainBrand, params.competitors, evidenceIds);
    if (!result.ok) {
      return res.json(result);
    }
    const issueBundle = analyzeIssues(docsSel, store.sentMap, params.mainBrand, params.competitors);
    const reportFinalMd = buildReport(store, docsSel, params, issueBundle, result.markdown) + buildDDeliverySummary(store, params);
    const briefMd = buildBrief(store, docsSel, params, issueBundle, result.data);
    return res.json({
      ...result,
      reportFinalMd,
      briefMd,
    });
  });

  if (process.env.NODE_ENV !== 'production') {
    const vite = await createViteServer({
      server: { middlewareMode: true, hmr: false },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(ROOT, 'dist');
    app.use(express.static(distDir));
    app.get('/{*path}', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, HOST, () => {
    console.log(`[tea-sentiment-analysis] running on http://${HOST}:${PORT}`);
    setImmediate(() => {
      try {
        getDataStore();
      } catch (err) {
        console.error('Failed to warm dataStore:', err);
      }
    });
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
