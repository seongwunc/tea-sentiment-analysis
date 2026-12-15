import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-dist-min';

interface PlotlyChartProps {
  data: any[];
  layout?: Record<string, any>;
  config?: Record<string, any>;
  style?: React.CSSProperties;
}

const plotlyLib: any = (Plotly as any)?.react ? Plotly : (Plotly as any)?.default || Plotly;

export const PlotlyChart: React.FC<PlotlyChartProps> = ({ data, layout = {}, config = {}, style }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !plotlyLib?.react) return;
    const view = el.ownerDocument.defaultView as (Window & { Plotly?: typeof plotlyLib }) | null;
    const plot = view?.Plotly ?? plotlyLib;
    let lastWidth = 0;
    const render = () => {
      const width = Math.floor(el.getBoundingClientRect().width);
      if (width <= 0 || width === lastWidth) return;
      lastWidth = width;
      plot.react(el, data, { autosize: true, ...layout, width },
        { displayModeBar: false, ...config });
    };
    render();
    const observer = new ResizeObserver(render);
    observer.observe(el);
    return () => observer.disconnect();
  }, [data, layout, config]);

  useEffect(() => {
    return () => {
      if (containerRef.current && plotlyLib?.purge) plotlyLib.purge(containerRef.current);
    };
  }, []);

  return <div ref={containerRef} style={{ width: '100%', ...style }} />;
};
