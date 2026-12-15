import React, { useEffect, useRef, useState } from 'react';

interface AutoIframeProps {
  src: string;
  title: string;
  minHeight?: number;
}

export const AutoIframe: React.FC<AutoIframeProps> = ({ src, title, minHeight = 900 }) => {
  const ref = useRef<HTMLIFrameElement | null>(null);
  const [height, setHeight] = useState<number>(minHeight);

  useEffect(() => {
    let ro: ResizeObserver | null = null;
    let iv: number | null = null;

    const syncHeight = () => {
      try {
        const doc = ref.current?.contentDocument;
        if (!doc) return;
        // Measure content elements directly to avoid body-scroll-container feedback loop.
        // When body has overflow-x:hidden (→ overflow-y:auto), body.scrollHeight grows to
        // match the iframe height, creating an infinite resize cycle.
        const header = doc.getElementById('hero') ?? doc.querySelector('header');
        const main = doc.querySelector('main');
        let h: number;
        if (main) {
          h = (header ? header.offsetHeight : 0) + main.offsetHeight + 32;
        } else {
          // fallback: use offsetHeight (layout height), not scrollHeight
          h = Math.max(doc.body?.offsetHeight || 0, doc.documentElement?.offsetHeight || 0);
        }
        if (h > 200) setHeight(h + 24);
      } catch {
        // ignore cross-origin
      }
    };

    const onLoad = () => {
      syncHeight();
      try {
        const doc = ref.current?.contentDocument;
        if (doc && typeof ResizeObserver !== 'undefined') {
          ro = new ResizeObserver(() => syncHeight());
          // Observe main content, not body, to avoid body scroll-container loop
          const target = doc.querySelector('main') ?? doc.body;
          if (target) ro.observe(target);
        }
      } catch {
        // ignore
      }
      iv = window.setInterval(syncHeight, 600);
      window.setTimeout(() => {
        if (iv) window.clearInterval(iv);
      }, 6000);
    };

    const el = ref.current;
    if (el) {
      el.addEventListener('load', onLoad);
    }
    return () => {
      if (el) el.removeEventListener('load', onLoad);
      if (ro) ro.disconnect();
      if (iv) window.clearInterval(iv);
    };
  }, [src]);

  return (
    <iframe
      ref={ref}
      src={src}
      title={title}
      style={{
        width: '100%',
        height: `${height}px`,
        border: 'none',
        display: 'block',
        background: 'transparent',
      }}
    />
  );
};
