/**
 * `Chart`: the Preact component of a chart (plan, "Interfaces fixed by this plan").
 *
 * ```js
 * html`<${Chart} spec=${{x: {label, scale}, y: {label}, y2, series: [{id, kind, data, axis, cls, label}],
 *                        marks, legend, readout}} svgRef=${ref} />`
 * ```
 *
 * The spec:
 * - `x`: `{label, scale: "linear" | "log" | "time" | "gumbel", min, max, domain, digits, short, labels}`;
 *   `time` takes minutes and labels them in minutes on a short axis (ticks under an hour
 *   apart), else in whole hours, and fills `{unit}` of its `label` with that unit (min or h);
 *   `gumbel` takes the exceedance probability [%] (`domain: [99, 0.1]` fixes its ends) and
 *   labels p and T = 100 / p; `labels` (`[{value, label}]`, linear only) are the ticks, named
 *   (the months of a year), and span the axis from the first to the last unless `min` or
 *   `max` fixes an end.
 * - `y`: `{label, unit, scale: "linear" | "log" | "band", min, max, zero, pad, ticks, digits}`;
 *   `band` draws one horizontal bar per point (`{x: value, y: name, sub, cls, text}`).
 * - `y2`: the same as `y` for a panel above the main one, sharing the x axis, whose bars
 *   hang from its top (the hyetograph above the hydrograph); `share` is its part of the height.
 * - `series`: `{id, kind: "line" | "step" | "area" | "band" | "bars" | "points" | "rug", data:
 *   [[x, y], …] (a `band` takes `[x, lo, hi]`: filled between its ends, under the lines, broken
 *   where an end is missing, read as „label: lo–hi unit”; or `{x, y, cls}`; a `rug` takes x
 *   values only: short ticks on the x axis), axis: "y" | "y2",
 *   cls: "s1"…"s6" | "bar-p" | "bar-pe" | …, label, unit, digits, width, align, readout, legend}`.
 *   The `band` kind is the kit's (Nogat `design/kit/nogat-chart.js`, ECO-090), its interface
 *   and look unchanged, so the kit's module can replace this one.
 * - `marks`: `{kind: "peak", x, y, label, cls, guides: "x" | "xy"}`, `{kind: "hline", y, label}`,
 *   `{kind: "vline", x, from, to, extend, label}`, `{kind: "note", x, y, label, dx, dy, anchor}`;
 *   `axis: "y2"` puts a mark on the upper panel.
 * - `legend`: `true` (the labelled series) or items `{label, kind, cls}` (`kind: "text"` a note,
 *   `"stroke"` a line styled as the curves are: its classes' colour and dashes, `"band"` a
 *   band's filled box, `"break"` the start of a new line of the legend).
 * - `readout`: `true` or `{series, x: (x) => text, value: (value, series) => text}`: a cursor
 *   by pointer and by keys (arrows, Shift or Page for ten steps, Home, End, Esc) over the x
 *   values of every series it reads (each but a rug and one with `readout: false`), or of
 *   `series` alone (the kit's readout, Nogat kit 1.4.0, ECO-099).
 * - `size`: "wide" (760 × 432, the default), "small" (360 × 178) or `{width, height}`;
 *   `fit: {ratio, minHeight}` draws the chart at its container's width instead (so its text
 *   keeps its CSS size; below 500 px the small layout), `ratio` times it high, at least
 *   `minHeight`, again when the width changes; `size` stays the fallback without a width.
 *   `title` (the aria-label) or `labelledBy` (an element's id).
 *
 * The drawing itself is `drawChart` (DOM only); this component mounts it and
 * redraws when `spec` changes. `svgRef.current` is the SVG (for `toPng`).
 */

import htm from "../../vendor/htm/htm.mjs";
import { h } from "../../vendor/preact/preact.mjs";
import { useEffect, useRef } from "../../vendor/preact/hooks.mjs";
import { drawChart } from "./draw.js";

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
    handle.current = drawChart(host.current, spec);
    if (svgRef) svgRef.current = handle.current.svg;
    return () => {
      handle.current.destroy();
      handle.current = null;
      if (svgRef) svgRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (handle.current) handle.current.update(spec);
  }, [spec]);

  return html`<div class=${extra ? `chart ${extra}` : "chart"} ref=${host}></div>`;
}
