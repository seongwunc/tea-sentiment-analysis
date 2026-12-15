import React, { useEffect, useRef } from 'react';
import { FilterState } from '../types';
import { AutoIframe } from './AutoIframe';

export function NeedsBusinessPage({ filters }: { filters: FilterState }) {
  const shell = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const send = () => shell.current?.querySelector('iframe')?.contentWindow?.postMessage(
      { type: 'needs-business-filters', filters }, window.location.origin
    );
    const ready = (event: MessageEvent) => {
      if (event.origin === window.location.origin && event.source === shell.current?.querySelector('iframe')?.contentWindow && event.data?.type === 'needs-business-ready') send();
    };
    window.addEventListener('message', ready);
    send();
    return () => window.removeEventListener('message', ready);
  }, [filters]);
  return <div ref={shell} className="module-frame-shell" data-testid="needs-business-page">
    <AutoIframe src="/api/modules/needs/html" title="消费者需求洞察 · 四个业务板块" minHeight={2600} />
  </div>;
}
