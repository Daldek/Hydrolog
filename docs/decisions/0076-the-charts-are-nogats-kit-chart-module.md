# 0076. The charts are Nogat's kit chart module

- Status: accepted
- Date: 2026-11-30
- Amends: [ADR-0014](0014-web-gui-enters-the-scope.md) (the GUI's own chart module), the GUI plan's D12 and the PNG
  of its D14 ([2026-11-02-hydrolog-gui.md](../plans/2026-11-02-hydrolog-gui.md)), and
  [ADR-0074](0074-intervals-of-the-quantiles-and-of-the-median-annual-flow-duration-curve.md), decision 8 (its `band`
  series is the kit's own now)
- Builds on: Nogat plan `2026-11-24-unified-charts`, step 3 (approved by the author on 2026-11-24 with his answers to
  its open questions 1 to 7, each as recommended: „Wspólne wykresy: wszystko ok”), Nogat DEV-15.16 and ECO-090 (one
  chart module in the kit), ECO-099 (kit 1.4.0's readout), DEV-15.6 (the kit copied byte for byte), DEV-20.5 (the lines
  under a picture), DEV-19.21 (file names); Obserwator's step 2 of the same plan (its ADR-039)

## Context

The GUI drew its charts with a module of its own, `web/src/charts/` (eight files, about 1,800 lines): a copy of
Obserwator's SVG engine that had drifted from it, with a short time axis in minutes, named ticks `labels`, Polish
words as constants (`CHART_TEXT`), a `toPng` that draws the providers' lines under the picture and, since 0.10.0 and
0.10.2, the kit's `band` series and readout over every series. Its charts read out by pointer and keys but could not
show a part of their range. Obserwator's feedback #9 (2026-11-23) asked for zoom, pan and a reset of the view in every
GUI; the author's direction of 2026-11-24 was one behaviour and one implementation of charts across the GUIs. Nogat's
kit took Obserwator's engine, with Hydrolog's short time axis and its PNG footer, into one module, `nogat-chart.js` and
`nogat-chart.css` (kit 1.3.0, standard 1.3), with the gestures of DEV-15.16; kit 1.4.0 moved its readout over every
series (ECO-099). Hydrolog has carried these files in `web/nogat/` since 0.10.2 without loading them, the gap that
ECO-090's consequence names until a GUI's step.

## Decision

1. **The kit's module draws every chart.** `nogat-chart.js` and `nogat-chart.css` of kit 1.4.1 (Nogat `develop`
   `1fc158e`), byte for byte and listed in `nogat-kit.json` (DEV-15.6); `index.html` links the kit's stylesheet before
   Hydrolog's. `web/src/charts/` keeps the Preact component `Chart` (`chart.js`), which draws a spec on mount, calls
   `update` when the spec changes, `destroy` when it goes, and gives the SVG to `svgRef` for the picture; `axes.js`,
   `draw.js`, `labels.js`, `png.js`, `scale.js`, `series.js` and `svg.js` are removed, `CHART_TEXT` with them. The spec
   is the kit's: the named months of the result view are `tickList` instead of `labels`. The sections take `extent`,
   `niceDomain`, `gumbelDomain` and `toPng` from the kit.
2. **Words and language.** The page is Polish only (the deviation DEV-2.2 of `CLAUDE.md`), so a chart gets neither
   `texts` nor `locale`: its words are the kit's `CHART_TEXTS` („Przybliż”, „Oddal”, „Cały zakres”, the range „{from}
   – {to}”, the keys' description) and its numbers and times `pl-PL`'s. An English page would pass the words of
   Obserwator's English page, „Zoom in”, „Zoom out” and „Full range” (approved for Obserwator on 2026-11-30).
3. **Which charts zoom** (the plan's C9). By the kit's default every chart whose x is a time or a value: in Hydrogram
   zlewni the hyetograph above the hydrograph, the cumulative rainfall and the unit hydrograph; in Sieć the chart of a
   node; in Statystyka przepływów the density and the distribution function; the result view's chart of a group of
   series over time, values or steps (Wszystkie polecenia, the commands of Kalkulatory). `zoom: false`: the result
   view's chart of the months of a year (C9: a range of a year's months means nothing) and Statystyka's probability
   plot on Gumbel paper (the plan's open question 5: tens of annual maxima on a probability axis with its own ticks,
   each read by the readout). Kalkulatory's comparison of the times of concentration (a `band` y) never zooms. The y
   axis fits the values shown where the spec leaves its ends open (Hydrogram, Sieć, the result view; Sieć's y starts at
   0); Statystyka's density and distribution function keep their y frames, the automatic one or the one typed in
   „Zakres osi”, since the automatic frame cuts a density's spike near a bound (plan 2026-11-06), and the points of
   each of their curves are made once per run and range (`drawnOnce` of `statystyka/charts.js`), so a zoomed range
   outlives a change of the active combination, the kit keeping a range while each series' data are the same (C13).
4. **On a phone** (C6). Up to 860 px a chart that zooms is drawn at its container's width, at its size's ratio, among
   them Hydrogram's main chart and the result view's chart, which were 560 px wide and scrolled sideways: one finger
   moving up or down scrolls the page, one moving along the plot reads the values, two pinch and pan. A chart that does
   not zoom keeps the browser's touch, and a wide one its 560 px (the result view's months). Hydrolog's own `.chart.wide`
   rules are gone; the main chart's card carries `data-chart="main"`.
5. **Pictures** (C12). The PNG of the export panel (Hydrogram zlewni, Statystyka przepływów, Kalkulatory, Wszystkie
   polecenia) and Sieć's PNG of its schematic are written by the kit's `toPng`: a chart as shown, its range and fitted y,
   without the readout and a selection, the providers' lines under it (DEV-20.5), twice the drawn size; the file names
   stay (DEV-19.21) and a CSV still holds the whole series. While `toPng` reads the styles of Sieć's schematic, the SVG
   carries the kit's class `nogat-chart-exporting`, under which the marks of editing and the selection hide (`app.css`,
   which named it `exporting`). The print view prints a chart as shown, without its readout, a selection or the bar.
6. **Hydrolog's own CSS.** `css/charts.css` keeps the titles over the charts, Statystyka's layout and what Hydrolog
   draws outside a chart in a chart's colours: the line swatches of Statystyka's filters and table and the rainfall
   balance, with the derived colours on `:root` (the kit sets its own on each chart). The legend under Sieć's schematic
   is `.schem-legend` of `app.css`; the schematic no longer carries the class `chart-svg`.

## Consequences

- Every chart over time or values gains the kit's gestures and bar (DEV-15.16): a drag over the plot selects a range of
  x, Ctrl with the wheel or a trackpad's pinch zooms around the cursor while the wheel alone scrolls the page, Shift
  with a drag or the middle button pans, a double click, `0` and „Cały zakres” show the whole, a lone „+” waits under a
  chart not yet zoomed; a zoom stops at four x values of the readout's series. The guide („Powiększenie i
  przesuwanie”, the PNG, the phone) and [USAGE](../USAGE.md) describe it.
- Hydrolog draws its charts as DEV-15.16 says, and ECO-090's gap ends here. A change of a chart's drawing or gestures is
  a change of Nogat's kit (DEV-17.5), copied again; Nogat's `drift` names a copy that lags.
- The open question on the kit's `valueAt` (ECO-090) is closed: kit 1.4.0 shows no value of a line, area or band
  between a point and a gap, as Hydrolog's module did.
- `tests/e2e/test_charts.py` keeps its cases on the kit's module (the minutes of a short time axis, the hyetograph
  hanging above the hydrograph, Gumbel paper, the band, the readout over every series, the PNG) and checks the zoom of
  the views: Hydrogram's main chart by a drag, the bar and the PNG of what is shown with its lines, Statystyka's
  density, the probability plot and Kalkulatory's comparison that never zoom, the months of the result view, and the
  phone's width.

## Rejected

- Hydrolog's own module kept under one written gesture specification: the copies had drifted already (ECO-090).
- The probability plot zoomed by a rectangle like a chart of points (the plan's open question 5).
- The y of Statystyka's density and distribution function fitted to a zoom: their frame is the person's „Zakres osi”
  or the automatic one that cuts a spike; whether a zoom should override it is left to the author.
