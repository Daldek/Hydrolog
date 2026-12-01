/**
 * `Chart`: a chart of Nogat's kit (`nogat/nogat-chart.js`, Nogat DEV-15.16, ADR-0076) as a
 * Preact component.
 *
 * ```js
 * html`<${Chart} spec=${{x: {label, scale}, y: {label, unit}, y2, series: [{id, kind, data, axis, cls, label}],
 *                        marks, legend, readout, zoom, fit, size, title}} svgRef=${ref} />`
 * ```
 *
 * The spec is the kit's (Nogat `design/README.md`, Kit, Charts, and the head of
 * `nogat-chart.js`): its scales (`time` in minutes, labelled in minutes on a short axis and
 * in hours on a long one; `gumbel` for the exceedance probability), series (`band` for an
 * interval), marks, legend, readout and zoom. The page is Polish only, so the module draws
 * in its own words (`CHART_TEXTS`) and language (`pl-PL`). A chart whose x is a time or a
 * value shows a range of it (a drag over the plot, Ctrl with the wheel, Shift with a drag,
 * two fingers, the keys and the bar under it); a chart of a year's months says
 * `zoom: false`, and a probability plot and a chart of named bars (a `band` y) never zoom.
 *
 * This component draws the spec on mount, draws it again in place when the spec changes
 * (the range shown is kept while the data are the same) and empties its element when it
 * goes. `svgRef.current` is the chart's SVG while it is mounted, for the kit's `toPng`.
 */

import htm from "../../vendor/htm/htm.mjs";
import { h } from "../../vendor/preact/preact.mjs";
import { useEffect, useRef } from "../../vendor/preact/hooks.mjs";
import { drawChart } from "../../nogat/nogat-chart.js";

const html = htm.bind(h);

/**
 * A chart drawn from a spec.
 *
 * @param {{spec: object, svgRef?: {current: SVGSVGElement | null}, class?: string}} props
 * @returns {import("../../vendor/preact/preact.mjs").VNode}
 */
export function Chart({ spec, svgRef, class: extra }) {
  const host = useRef(null);
  const handle = useRef(null);

  useEffect(() => {
    if (handle.current) {
      handle.current.update(spec);
      return;
    }
    handle.current = drawChart(host.current, spec);
    if (svgRef) svgRef.current = handle.current.svg;
  }, [spec]);

  useEffect(
    () => () => {
      handle.current.destroy();
      handle.current = null;
      if (svgRef) svgRef.current = null;
    },
    [],
  );

  return html`<div class=${extra ? `chart ${extra}` : "chart"} ref=${host}></div>`;
}
