/**
 * Drawing a chart into a container with the DOM only (no Preact), so a kit
 * component can wrap it as `Chart` does (plan D9, D12).
 *
 * `drawChart(container, spec)` builds the SVG, the legend and the readout and
 * returns a handle: `update(spec)` redraws in place (the readout keeps its x),
 * `readout.show(index)` and `readout.hide()` move it, `destroy()` empties the
 * container. The theme switch needs no redraw: colours are classes.
 *
 * The readout steps over the x values of every series it reads (each but a rug and one
 * with `readout: false`), or over those of `readout.series` alone, as the kit's does
 * (Nogat `design/kit/nogat-chart.js` 1.4.0, ECO-099): at an x a series shows its point
 * there, else its value as drawn, and nothing beyond its first and last point or in a
 * gap. An index of the readout counts its stops along x: the points of the one series it
 * steps over, else the distinct x values of the series it reads.
 */

import { chartLayout, drawAxes, drawGrid } from "./axes.js";
import { CHART_TEXT, fill } from "./labels.js";
import { formatNumber, formatTime } from "./scale.js";
import { drawMarks, drawSeries, fitBoxes, seriesGeometry, valueAt } from "./series.js";
import { c1, htmlEl, svgEl, textEl } from "./svg.js";

/**
 * Format a readout value: the axis's `digits`, otherwise by magnitude.
 *
 * @param {number} value
 * @param {number} [digits]
 * @returns {string}
 */
function readoutNumber(value, digits) {
  if (digits !== undefined) return formatNumber(value, digits);
  const size = Math.abs(value);
  return formatNumber(value, size >= 1000 ? 0 : size >= 100 ? 1 : size >= 1 || size === 0 ? 2 : 3);
}

function headingText(layout, x, spec) {
  const custom = spec.readout?.x;
  if (typeof custom === "function") return custom(x);
  const type = layout.x.scale.type;
  if (spec.x?.scale === "time") return fill(CHART_TEXT.readoutTime, { t: formatTime(x) });
  if (type === "gumbel") {
    const years = 100 / x;
    return fill(CHART_TEXT.readoutProbability, {
      p: readoutNumber(x, x >= 1 ? 1 : 2),
      T: readoutNumber(years, years >= 10 ? 0 : 1),
    });
  }
  return fill(CHART_TEXT.readoutValue, { label: spec.x?.short ?? "x", x: readoutNumber(x, spec.x?.digits) });
}

/**
 * The lines of the readout at a stop: the heading of its x, then each series read there;
 * a band reads as its two ends („przedział ufności 95 %: 356–498 m³/s”), as the kit's
 * readout does.
 *
 * @param {object} spec the chart spec
 * @param {ReturnType<typeof chartLayout>} layout
 * @param {object[]} geometries from `seriesGeometry`
 * @param {object} stop a stop of `readoutStops`
 * @returns {{heading: string, at: number, rows: {id: string, cls: string, text: string, py: number | null}[]}}
 */
function readoutAt(spec, layout, geometries, stop) {
  const rows = [];
  for (const geometry of geometries) {
    if (geometry.series.readout === false) continue;
    const axisSpec = geometry.axis === "y2" ? layout.y2 : layout.y;
    const format = spec.readout?.value;
    const text = (value) =>
      typeof format === "function" ? format(value, geometry.series) : readoutNumber(value, geometry.series.digits ?? axisSpec.digits);
    const unit = geometry.series.unit ?? axisSpec.unit;
    const label = geometry.series.label ?? geometry.series.id;
    const suffix = unit ? `\u00a0${unit}` : "";
    // The series' point at the stop, else its value as drawn there
    const own = pointAt(stop, geometry);
    if (geometry.kind === "band") {
      const high = own >= 0 ? geometry.values[own] : valueAt(geometry, stop.where);
      const low = own >= 0 ? geometry.lows[own] : valueAt({ ...geometry, values: geometry.lows }, stop.where);
      if (!Number.isFinite(low) || !Number.isFinite(high)) continue;
      rows.push({ id: geometry.series.id, cls: geometry.cls, kind: "band", text: `${label}: ${text(low)}–${text(high)}${suffix}`, py: null });
      continue;
    }
    const value = own >= 0 ? geometry.values[own] : valueAt(geometry, stop.where);
    if (value === null || !Number.isFinite(value)) continue;
    rows.push({
      id: geometry.series.id,
      cls: geometry.cls,
      kind: geometry.kind,
      text: `${label}: ${text(value)}${suffix}`,
      py: geometry.kind === "bars" ? null : axisSpec.scale(value),
    });
  }
  return { heading: headingText(layout, stop.x, spec), at: stop.at, rows };
}

/**
 * The series the readout steps over: `readout.series`, else every series it reads, each but
 * a rug, horizontal bars, an empty one and one with `readout: false`.
 *
 * @param {object} spec the chart spec
 * @param {object[]} geometries from `seriesGeometry`
 * @returns {object[]} their geometries
 */
function readGeometries(spec, geometries) {
  const usable = geometries.filter((geometry) => geometry.px.length && geometry.kind !== "hbars" && geometry.kind !== "rug");
  const wanted = spec.readout?.series;
  if (wanted) return usable.filter((geometry) => geometry.series.id === wanted).slice(0, 1);
  return usable.filter((geometry) => geometry.series.readout !== false);
}

/** A hair at two values, 1e-9 of the larger and at least 1e-9: values closer are one. */
function hair(a, b = a) {
  return 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
}

/**
 * The stops of the readout: the points of the series it steps over in their order along x,
 * the points of different series at one x (a hair apart) one stop, two points of one series
 * two stops. A stop has its x, its points ([geometry, index]), where its line stands (`at`)
 * and where a series without a point there is read (`where`): both at its point, or on a
 * stop of bars alone at the bar's middle and at its left edge.
 *
 * @param {object[]} geometries the geometries the readout steps over
 * @returns {{x: number, points: [object, number][], at: number, where: number}[]}
 */
function readoutStops(geometries) {
  const entries = [];
  for (const geometry of geometries) {
    geometry.px.forEach((px, at) => entries.push({ geometry, at, px }));
  }
  entries.sort((a, b) => a.px - b.px);
  const stops = [];
  // The first stop of the x being gathered
  let group = 0;
  for (const { geometry, at } of entries) {
    const x = geometry.xs[at];
    const near = group < stops.length && Math.abs(stops[group].x - x) <= hair(stops[group].x, x);
    if (!near) group = stops.length;
    let into = group;
    while (into < stops.length && pointAt(stops[into], geometry) >= 0) into += 1;
    if (into === stops.length) stops.push({ x, points: [], at: 0, where: 0 });
    stops[into].points.push([geometry, at]);
  }
  for (const stop of stops) {
    const point = stop.points.find(([geometry]) => geometry.kind !== "bars");
    if (point) {
      stop.at = point[0].px[point[1]];
      stop.where = stop.at;
    } else {
      const [geometry, at] = stop.points[0];
      const [left, right] = geometry.spans[at];
      stop.at = (left + right) / 2;
      stop.where = left;
    }
  }
  return stops;
}

/** The index of a series' point at a stop of the readout, or -1. */
function pointAt(stop, geometry) {
  for (const [own, at] of stop.points) if (own === geometry) return at;
  return -1;
}

function legendItems(spec, geometries) {
  if (Array.isArray(spec.legend)) return spec.legend;
  return geometries
    .filter((geometry) => geometry.series.label && geometry.series.legend !== false)
    .map((geometry) => ({ label: geometry.series.label, kind: geometry.kind, cls: geometry.cls }));
}

function swatch(item) {
  if (item.kind === "bars" || item.kind === "hbars" || item.kind === "box") return htmlEl("i", { class: `sw ${item.cls ?? ""}`.trim() });
  if (item.kind === "band") return htmlEl("i", { class: `sw band ${item.cls ?? "s1"}` });
  if (item.kind === "points") return htmlEl("i", { class: "sw-dot" });
  if (item.kind === "rug") return htmlEl("i", { class: "sw-rug" });
  if (item.kind === "stroke") {
    const line = svgEl("line", { x1: 1, y1: 3, x2: 23, y2: 3 });
    return svgEl("svg", { class: `sw-stroke ${item.cls ?? ""}`.trim(), viewBox: "0 0 24 6", "aria-hidden": "true" }, [line]);
  }
  return htmlEl("i", { class: `sw-line ${item.cls ?? "s1"}` });
}

function drawLegend(spec, geometries) {
  const items = legendItems(spec, geometries);
  const legend = htmlEl("div", { class: "chart-legend" });
  for (const item of items) {
    if (item.kind === "text") legend.append(htmlEl("span", { class: "muted" }, [item.label]));
    else if (item.kind === "break") legend.append(htmlEl("span", { class: "legend-break", "aria-hidden": "true" }));
    else legend.append(htmlEl("span", {}, [swatch(item), item.label]));
  }
  return legend;
}

/** The ids of the frames' clip paths: one per chart, unique on the page. */
let clips = 0;

/** How far a series may spill over the frame [viewBox units]: a line or a point on an edge keeps its whole stroke. */
const SPILL = 4;

/**
 * The series of a chart cut at its frame: below an axis that starts at 0 (`niceDomain`),
 * above a fixed maximum, beyond a fixed end of the x axis.
 *
 * @param {string} id the id of the frame's clip path
 * @param {{left: number, right: number, top: number, bottom: number}} plot the frame
 * @param {SVGElement[]} nodes the drawn series
 * @returns {SVGElement[]} the clip path and the series within it
 */
function framed(id, plot, nodes) {
  const rect = svgEl("rect", {
    x: plot.left - SPILL,
    y: plot.top - SPILL,
    width: plot.right - plot.left + 2 * SPILL,
    height: plot.bottom - plot.top + 2 * SPILL,
  });
  return [svgEl("defs", {}, [svgEl("clipPath", { id }, [rect])]), svgEl("g", { class: "framed", "clip-path": `url(#${id})` }, nodes)];
}

/**
 * The first and the last stop of the readout within the frame's width, null when none is:
 * the readout steps over these only.
 *
 * @param {{at: number}[]} stops from `readoutStops`
 * @param {{left: number, right: number}} plot the frame
 * @returns {{first: number, last: number} | null}
 */
function withinFrame(stops, plot) {
  let first = -1;
  let last = -1;
  stops.forEach((stop, at) => {
    if (stop.at < plot.left - 0.5 || stop.at > plot.right + 0.5) return;
    if (first < 0) first = at;
    last = at;
  });
  return first < 0 ? null : { first, last };
}

/**
 * Draw a chart into a container.
 *
 * @param {HTMLElement} container it gets the class `chart` (and `wide` for a wide chart)
 * @param {object} spec the chart spec (see `chart.js`)
 * @returns {{
 *   svg: SVGSVGElement, update: (spec: object) => void, destroy: () => void,
 *   readout: {show: (index: number) => void, hide: () => void, index: () => number | null}
 * }}
 */
export function drawChart(container, spec) {
  container.classList.add("chart");
  const svg = svgEl("svg", { class: "chart-svg", role: "img", focusable: "false" });
  const legendSlot = htmlEl("div", { class: "chart-legend-slot" });
  const live = htmlEl("div", { class: "chart-sr", "aria-live": "polite" });
  container.append(svg, legendSlot, live);
  clips += 1;
  const clipId = `chart-frame-${clips}`;

  let current = spec;
  let layout;
  let geometries;
  let stops = null;
  let shown = null;
  let index = null;
  let layer = null;
  // The container's width a fitted chart is drawn for [CSS px]; 0 before it has one
  let width = 0;

  /**
   * The spec as drawn: a fitted one (`fit`) takes the container's width as its viewBox's,
   * so its text keeps its CSS size at every width, and `ratio` times it, at least
   * `minHeight`, as its height; without a width it keeps its `size`.
   */
  function sized(next) {
    if (!next.fit || !width) return next;
    return { ...next, size: { width, height: Math.max(next.fit.minHeight ?? 0, Math.round(width * next.fit.ratio)) } };
  }

  function hide() {
    layer?.replaceChildren();
    layer?.setAttribute("visibility", "hidden");
    live.textContent = "";
  }

  function show(next) {
    if (!stops || !layer) return;
    index = Math.max(shown.first, Math.min(shown.last, next));
    const reading = readoutAt(current, layout, geometries, stops[index]);
    const { plot } = layout;
    const top = layout.upper ? layout.upper.top : layout.main.top;
    layer.replaceChildren();
    layer.removeAttribute("visibility");
    layer.append(svgEl("line", { class: "readout-line", x1: reading.at, x2: reading.at, y1: top, y2: plot.bottom }));
    for (const row of reading.rows) {
      if (row.py === null) continue;
      layer.append(svgEl("circle", { class: `readout-dot ${row.cls}`, cx: reading.at, cy: row.py, r: 3.5 }));
    }
    const lines = [reading.heading, ...reading.rows.map((row) => row.text)];
    const size = layout.small ? 10 : 11;
    const lineHeight = size + 4;
    const width = Math.max(...lines.map((line) => line.length)) * size * 0.56 + 16;
    const height = lines.length * lineHeight + 8;
    // Right of the cursor when it fits, else left of it, never past the chart's left edge:
    // by the estimated width, then again by the measured one, which may be wider
    const leftOf = (wide) => (reading.at + 10 + wide <= plot.right ? reading.at + 10 : Math.max(0, reading.at - 10 - wide));
    const left = leftOf(width);
    const boxTop = top + 4;
    layer.append(svgEl("rect", { class: "readout-box", x: left, y: boxTop, width, height, rx: 4 }));
    lines.forEach((line, row) => {
      layer.append(textEl(row === 0 ? "readout-head" : "readout-text", left + 8, boxTop + 4 + lineHeight * (row + 1) - 4, line));
    });
    if (svg.isConnected) {
      const texts = [...layer.querySelectorAll("text")];
      try {
        const measured = Math.max(...texts.map((text) => text.getComputedTextLength())) + 16;
        if (measured > 16) {
          const box = layer.querySelector(".readout-box");
          const fitLeft = leftOf(measured);
          box.setAttribute("width", String(c1(measured)));
          box.setAttribute("x", String(c1(fitLeft)));
          for (const text of texts) text.setAttribute("x", String(c1(fitLeft + 8)));
        }
      } catch {
        // an SVG without layout (display: none) keeps the estimate
      }
    }
    live.textContent = lines.join(" · ");
  }

  function render(nextSpec) {
    const kept = stops && index !== null ? stops[index].x : null;
    current = nextSpec;
    if (current.fit && !width) width = Math.floor(container.clientWidth);
    layout = chartLayout(sized(current));
    geometries = seriesGeometry(current, layout);
    stops = current.readout && !layout.band ? readoutStops(readGeometries(current, geometries)) : null;
    shown = stops ? withinFrame(stops, layout.plot) : null;
    if (!shown) stops = null;
    container.classList.toggle("wide", !layout.small);
    container.classList.toggle("fit", Boolean(current.fit));
    svg.setAttribute("viewBox", `0 0 ${layout.width} ${layout.height}`);
    if (current.title) svg.setAttribute("aria-label", current.title);
    else svg.removeAttribute("aria-label");
    if (current.labelledBy) svg.setAttribute("aria-labelledby", current.labelledBy);
    else svg.removeAttribute("aria-labelledby");
    if (stops) {
      svg.setAttribute("tabindex", "0");
      svg.setAttribute("aria-description", CHART_TEXT.keysHint);
    } else {
      svg.removeAttribute("tabindex");
      svg.removeAttribute("aria-description");
    }
    layer = stops ? svgEl("g", { class: "readout", visibility: "hidden" }) : null;
    svg.replaceChildren(
      ...drawGrid(layout),
      ...(layout.band ? drawSeries(geometries, layout) : framed(clipId, layout.plot, drawSeries(geometries, layout))),
      ...drawMarks(current.marks, layout),
      ...drawAxes(layout),
      ...(layer ? [layer] : []),
    );
    fitBoxes(svg, layout.plot);
    legendSlot.replaceChildren(...(current.legend ? [drawLegend(current, geometries)] : []));
    index = stops && kept !== null ? indexOfX(kept) : null;
    if (index !== null && document.activeElement === svg) show(index);
    else live.textContent = "";
  }

  /** The stop of the readout within the frame nearest to an x value. */
  function indexOfX(value) {
    let best = shown.first;
    for (let at = shown.first; at <= shown.last; at += 1) {
      if (Math.abs(stops[at].x - value) < Math.abs(stops[best].x - value)) best = at;
    }
    return best;
  }

  function nearest(clientX, clientY) {
    const matrix = svg.getScreenCTM();
    if (!matrix) return null;
    const point = new DOMPoint(clientX, clientY).matrixTransform(matrix.inverse());
    let best = shown.first;
    for (let at = shown.first; at <= shown.last; at += 1) {
      if (Math.abs(stops[at].at - point.x) < Math.abs(stops[best].at - point.x)) best = at;
    }
    return { index: best, x: point.x };
  }

  function onPointerMove(event) {
    if (!stops) return;
    const found = nearest(event.clientX, event.clientY);
    if (!found || found.x < layout.plot.left - 8 || found.x > layout.plot.right + 8) {
      hide();
      return;
    }
    show(found.index);
  }

  function onPointerLeave() {
    if (document.activeElement !== svg) hide();
  }

  function onKeyDown(event) {
    if (!stops) return;
    const { first, last } = shown;
    const step = event.shiftKey || event.key === "PageUp" || event.key === "PageDown" ? 10 : 1;
    const from = index ?? first;
    let next = null;
    if (event.key === "ArrowRight" || event.key === "ArrowUp" || event.key === "PageUp") next = index === null ? first : from + step;
    else if (event.key === "ArrowLeft" || event.key === "ArrowDown" || event.key === "PageDown") next = index === null ? last : from - step;
    else if (event.key === "Home") next = first;
    else if (event.key === "End") next = last;
    else if (event.key === "Escape") {
      index = null;
      hide();
      return;
    } else return;
    event.preventDefault();
    show(next);
  }

  function onFocus() {
    if (stops && index !== null) show(index);
  }

  function onBlur() {
    hide();
  }

  svg.addEventListener("pointermove", onPointerMove);
  svg.addEventListener("pointerleave", onPointerLeave);
  svg.addEventListener("keydown", onKeyDown);
  svg.addEventListener("focus", onFocus);
  svg.addEventListener("blur", onBlur);
  // A fitted chart is drawn again when its container's width changes
  const resized = new ResizeObserver(() => {
    const next = Math.floor(container.clientWidth);
    if (!current.fit || !next || next === width) return;
    width = next;
    render(current);
  });
  resized.observe(container);
  render(spec);

  return {
    svg,
    update: render,
    destroy() {
      svg.removeEventListener("pointermove", onPointerMove);
      svg.removeEventListener("pointerleave", onPointerLeave);
      svg.removeEventListener("keydown", onKeyDown);
      svg.removeEventListener("focus", onFocus);
      svg.removeEventListener("blur", onBlur);
      resized.disconnect();
      container.replaceChildren();
      container.classList.remove("chart", "wide", "fit");
    },
    readout: {
      show,
      hide() {
        index = null;
        hide();
      },
      index: () => index,
    },
  };
}
