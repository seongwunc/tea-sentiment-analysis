type EventDay = { date: string; offset: number; notes: number | null; comments: number | null };

/** Top-level main brand and the selected competitors are the single source of truth. */
export function selectedEventBrands(mainBrand: string, competitors: string[]) {
  return [...new Set([mainBrand, ...competitors].filter(Boolean))];
}

function shiftDate(date: string, days: number) {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

/** Trim only the visual window; keep all source data and interior missing dates unchanged. */
export function eventChartWindow<T extends EventDay>(event: { anchor: string; start: string; end: string; days: T[] }) {
  const start = [shiftDate(event.anchor, -3), event.start].sort()[1];
  const observed = event.days.filter(day => day.date >= start && (day.comments !== null || day.notes !== null));
  const end = [event.anchor, observed.at(-1)?.date ?? event.anchor].sort()[1];
  const days = event.days.filter(day => day.date >= start && day.date <= end);
  const lastComment = event.days.filter(day => (day.comments ?? 0) > 0).at(-1);
  return { start, end, days, lastComment };
}

const typeClasses: Record<string, string> = {
  '食品安全': 'food',
  '公益与品牌信任': 'trust',
  '员工与品牌信任': 'labor',
  '知识产权': 'legal',
  '履约与员工关怀': 'service',
  '消费者价格感知': 'price',
  '营销衍生舆情': 'marketing',
};

export function eventTypeClass(type: string) {
  return `evt-type-${typeClasses[type] || 'other'}`;
}
