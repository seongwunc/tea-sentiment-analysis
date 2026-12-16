import { filterDocs, readTextFile } from './dataStore.js';
import type { DataStore } from './dataStore.js';
import type { DocRecord, FilterParams } from './types.js';

const KINDS = ['notes', 'comments', 'direct_comments'] as const;
type Kind = typeof KINDS[number];
type Members = Record<Kind, string[]> & { feedback: Record<string, string[]> };
type Point = { value: number | null; status: 'observed' | 'brand_day' | 'unknown' | 'unavailable' };
type OriginalEvent = {
  id: string;
  brand: string;
  title: string;
  date: string;
  start: string;
  end: string;
  evidence: 'sample' | 'public';
  series: Array<{ date: string }>;
  nodes: Array<{ date: string; title: string; source: string; url: string }>;
};

let membership: Record<string, Members> | undefined;

function dateOffset(date: string, offset: number) {
  const utc = Date.parse(`${date}T00:00:00Z`);
  return new Date(utc + offset * 86_400_000).toISOString().slice(0, 10);
}

function byDay(docs: DocRecord[]) {
  const grouped = new Map<string, DocRecord[]>();
  for (const doc of docs) {
    const day = grouped.get(doc.date);
    if (day) day.push(doc);
    else grouped.set(doc.date, [doc]);
  }
  return grouped;
}

function dailyBrandCounts(docs: DocRecord[]) {
  const counts = new Map<string, number>();
  for (const doc of docs) {
    const key = `${doc.brand_primary}/${doc.date}/${doc.doc_type}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return counts;
}

function summarizePeriod(days: string[], points: Map<string, Point>) {
  const known = days.map((day) => points.get(day)?.value).filter((value) => value != null);
  return {
    count: known.length ? known.reduce((sum, value) => sum + value, 0) : null,
    declared_days: 0,
    brand_days: known.length,
    requested_days: days.length,
  };
}

function pickExamples(docs: DocRecord[]) {
  return docs.slice().sort((a, b) => b.likes - a.likes).slice(0, 3).map((doc) => ({
    excerpt: doc.text_clean.slice(0, 140),
    title: doc.text_clean.slice(0, 140),
    note_id: doc.doc_id,
    comment_id: doc.doc_id,
  }));
}

export function buildFilteredMarketing(store: DataStore, filters: FilterParams) {
  if (!membership) {
    const raw = readTextFile('modules/marketing/event_membership.json');
    if (!raw) throw new Error('Marketing document membership index is missing');
    membership = JSON.parse(raw) as Record<string, Members>;
  }
  const { mainBrand, competitors, categories, docType, validOnly, dateRange: [start, end] } = filters;
  const original: OriginalEvent[] = store.marketingData.events;
  const originalReports = store.marketingData.brand_reports;
  const brands = [...new Set([mainBrand, ...competitors])];
  const availableKinds = KINDS.filter((kind) =>
    docType === '全部' || (docType === '笔记' ? kind === 'notes' : kind !== 'notes'));
  const inRange = (date: string) => date >= start && date <= end;
  const consumers = (doc: DocRecord) => doc.is_official === 0 && doc.is_ad === 0;
  const current = filterDocs(store, filters).filter(consumers);
  const included = new Map(current.map((doc) => [doc.doc_id, doc]));
  const brandCounts = dailyBrandCounts(current.filter((doc) => brands.includes(doc.brand_primary)));
  const observedCounts = dailyBrandCounts(store.docs.filter((doc) =>
    brands.includes(doc.brand_primary) && inRange(doc.date) && consumers(doc)));

  function point(count: number, date: string, kind: Kind, brand = mainBrand): Point {
    if (!availableKinds.includes(kind)) return { value: null, status: 'unavailable' };
    const type = kind === 'notes' ? 'note' : 'comment';
    if (count) return { value: count, status: 'observed' };
    const observed = observedCounts.has(`${brand}/${date}/${type}`);
    return { value: observed ? 0 : null, status: observed ? 'brand_day' : 'unknown' };
  }

  const events = original.filter((event) => event.brand === mainBrand && event.end >= start && event.start <= end && start <= end)
    .map((event) => {
      if (event.evidence === 'public') return event;
      const members = membership![event.id];
      if (!members) throw new Error(`Missing marketing membership for ${event.id}`);
      const docsFor = (ids: string[]) => ids.map((id) => included.get(id)).filter((doc) => doc !== undefined);
      const daily = {
        notes: byDay(docsFor(members.notes)),
        comments: byDay(docsFor(members.comments)),
        direct_comments: byDay(docsFor(members.direct_comments)),
      };
      const dates = event.series.map((day) => day.date).filter(inRange);
      const series = dates.map((date) => ({
        date,
        notes: point(daily.notes.get(date)?.length ?? 0, date, 'notes'),
        comments: point(daily.comments.get(date)?.length ?? 0, date, 'comments'),
        direct_comments: point(daily.direct_comments.get(date)?.length ?? 0, date, 'direct_comments'),
        brand: Object.fromEntries(brands.map((brand) => [brand, {
          notes: point(brandCounts.get(`${brand}/${date}/note`) ?? 0, date, 'notes', brand),
          comments: point(brandCounts.get(`${brand}/${date}/comment`) ?? 0, date, 'comments', brand),
        }])),
        examples: pickExamples(daily.notes.get(date) ?? []),
        comment_examples: pickExamples(daily.comments.get(date) ?? []),
        direct_examples: pickExamples(daily.direct_comments.get(date) ?? []),
      }));
      const beforeDays = Array.from({ length: 7 }, (_, i) => dateOffset(event.date, i - 7));
      const afterDays = Array.from({ length: 7 }, (_, i) => dateOffset(event.date, i + 1));
      const periods = Object.fromEntries(KINDS.map((kind) => {
        const points = new Map(series.map((row) => [row.date, row[kind]]));
        const before = summarizePeriod(beforeDays, points);
        const after = summarizePeriod(afterDays, points);
        const launch = summarizePeriod([event.date], points);
        const full = before.brand_days === 7 && after.brand_days === 7;
        return [kind, {
          before, after, launch,
          difference: full ? after.count! - before.count! : null,
          average_before: full ? before.count! / 7 : null,
          average_after: full ? after.count! / 7 : null,
        }];
      }));
      const share = (days: string[], complete: boolean) => {
        const event_notes = days.reduce((sum, date) => sum + (daily.notes.get(date) ?? [])
          .filter((doc) => doc.brand_primary === mainBrand).length, 0);
        const brand_notes = days.reduce((sum, date) => sum + (brandCounts.get(`${mainBrand}/${date}/note`) ?? 0), 0);
        return { event_notes, brand_notes, share: complete && brand_notes ? event_notes / brand_notes : null };
      };
      const before = share(beforeDays, periods.notes.before.brand_days === 7);
      const after = share(afterDays, periods.notes.after.brand_days === 7);
      const feedback = Object.entries(members.feedback).map(([label, ids]) => {
        const docs = docsFor(ids);
        const examples = [...new Set(pickExamples(docs).map((doc) => doc.excerpt).filter(Boolean))].slice(0, 2);
        return { label, count: docs.length, examples };
      }).filter((topic) => topic.count).sort((a, b) => b.count - a.count);
      const counts = Object.fromEntries(KINDS.map((kind) => [kind, summarizePeriod(dates,
        new Map(series.map((row) => [row.date, row[kind]]))).count]));
      const linked = docsFor(members.comments);
      const linkedIds = new Set(linked.map((doc) => doc.doc_id));
      const direct = docsFor(members.direct_comments);
      const inLinked = direct.filter((doc) => linkedIds.has(doc.doc_id)).length;
      const peak = Object.fromEntries(KINDS.map((kind) => {
        const row = series.reduce<typeof series[number] | null>((best, day) =>
          (day[kind].value ?? 0) > (best?.[kind].value ?? 0) ? day : best, null);
        return [kind, row ? { date: row.date, count: row[kind].value } : null];
      }));

      return {
        ...event, start: dates[0], end: dates.at(-1), series, brands, periods, peak, feedback,
        ai: undefined, ai_error: undefined, brand_share: null, sentiment: { valid: 0 },
        counts: { ...counts, comment_texts: linked.filter((doc) => doc.text_clean).length },
        note_share_7d: { before, after, difference_pp: before.share !== null && after.share !== null
          ? 100 * (after.share - before.share) : null },
        comment_evidence: { direct: counts.direct_comments, direct_in_linked: inLinked,
          direct_outside_linked: direct.length - inLinked },
      };
    });
  const byId = new Map(events.map((event) => [event.id, event]));
  const report = originalReports[mainBrand];
  const entries = (report?.events ?? []).filter((entry: { event_id: string }) => byId.has(entry.event_id))
    .map((entry: { event_id: string }) => ({ ...entry, peak: (byId.get(entry.event_id) as { peak?: unknown })?.peak }));
  return {
    events, initialBrand: mainBrand, availableKinds,
    brand_reports: { [mainBrand]: { brand: mainBrand, event_count: entries.length,
      sample_event_count: events.filter((event) => event.evidence === 'sample').length,
      event_ids: entries.map((entry: { event_id: string }) => entry.event_id), events: entries } },
    filterLabel: `${start} 至 ${end} · ${categories.join('、') || '全部品类'} · ${docType} · ${validOnly ? '仅有效文档' : '含低信息及重复文档'} · 竞品 ${competitors.join('、') || '未选择'}`,
    archivedEvents: original.filter((event) => event.brand === mainBrand && event.evidence === 'public' && !byId.has(event.id)),
  };
}
