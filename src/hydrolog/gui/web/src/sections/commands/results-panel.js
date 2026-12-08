// The results of „Wszystkie polecenia”: in the centre the tables (or the JSON) of the last
// run, in the panel Wyniki its tiles, chart, call, notices and exports, ending with the
// full providers' lines of the run's envelope, on paper only (attribution.js, Nogat
// DEV-20.5; on screen the view's strip, ui/sources.js), none without.

import { Attribution, linesOf } from "../../attribution.js";
import { html } from "../../html.js";
import { commands as texts } from "../../labels/commands.js";
import { results as resultTexts } from "../../labels/results.js";
import { Notices, ResultJson, ResultRecords, ResultSeries, ResultSummary, headline } from "../../forms/result-view.js";
import { CommandLine, ExportButtons } from "../../ui/export-panel.js";
import { exportSpec, shownGroup } from "./export.js";

/**
 * Tiles of a command's result by the page's name of the command (programs.js), the key
 * figure last (highlighted); a command whose result depends on its `index` lists them as
 * "<command> <index>". Other commands get the generic choice.
 */
const TILES = {
  "uh nash": ["parameters.n", "parameters.k_min", "lag_time_min", "peak_discharge_m3s_per_mm"],
  "scs effective": ["cn_adjusted", "retention_mm", "initial_abstraction_mm", "total_effective_mm"],
  "hydrometrics rating-curve": ["a", "b", "h0", "r_squared"],
  "stats baseflow": ["n_values", "recession.k", "recession.half_life_days", "bfi"],
  "stats characteristic": ["wwx", "swx", "snx", "ssx"],
  "stats low-flow-sequences": ["threshold", "max_duration_days", "total_deficit", "n_events"],
  "stats regime": ["regime_type.code", "spring_share", "seasonality_index", "annual_mean"],
  "stats runoff-volume": ["period_years", "n_complete_years", "mean_annual_volume_m3"],
  "statystyk series duration-curve": ["max", "mean", "min", "median"],
  "statystyk series harmonics": ["n_harmonics", "period_years", "period.r_squared", "period.mean"],
  "statystyk series mean-vector": ["count", "mean_magnitude", "steadiness", "resultant_direction"],
  "statystyk series rose": ["total", "calm_share", "sector_width", "prevailing_direction"],
  "statystyk series seasonality": ["period_years", "winter_share", "concentration", "mean_date"],
  "statystyk series threshold-events": ["period_years", "days_beyond", "max_duration_days", "n_events"],
  "statystyk series trend": ["s_statistic", "z_score", "sen_slope", "p_value"],
};

/**
 * The series a command's chart draws of its first group, when not all of them: one unit
 * on the axis (Pardé's coefficients, not the monthly means in m³/s beside them).
 */
const CHARTED = {
  "stats regime": ["parde"],
};

/**
 * Objects of a command's result that never give a generic tile: the two parts of
 * `statystyk series homogeneity` (`before`, `after`) describe the split, and their `n`
 * would read as the series' count.
 */
const UNTILED = {
  "statystyk series homogeneity": ["before", "after"],
};

/**
 * The tiles of a run's result: its command's, by its `index` when it has one; else the
 * generic choice, without the objects of UNTILED.
 *
 * @param {string} command the command
 * @param {object} envelope the run's envelope
 * @param {object} analysis the run's analyzeResult
 * @returns {string[]|null} the fields of the tiles, null for the generic choice
 */
function tilesOf(command, envelope, analysis) {
  const index = envelope.result && envelope.result.index;
  const keys = (typeof index === "string" && TILES[`${command} ${index}`]) || TILES[command];
  if (keys) return keys;
  const untiled = UNTILED[command];
  if (!untiled) return null;
  const objects = analysis.objects.filter((object) => !untiled.includes(object.key));
  return headline({ ...analysis, objects }, envelope.inputs).map((tile) => tile.path);
}

/**
 * The group a run's chart draws: its series of CHARTED when it has any, else all.
 *
 * @param {string} command the command
 * @param {object} group a group of analyzeResult's `series` (export.js shownGroup)
 * @returns {object} the group to draw
 */
function charted(command, group) {
  const keys = CHARTED[command] || [];
  const ys = group.ys.filter((array) => keys.includes(array.key));
  return ys.length ? { ...group, ys } : group;
}

/**
 * The centre: the tables of the last run, or its JSON.
 *
 * @param {{run: object|null, tab: "table"|"json"}} props the last run and the tab shown
 * @returns {object} the centre's body
 */
export function CenterBody({ run, tab }) {
  if (!run) return html`<p class="empty-note">${texts.noResult}</p>`;
  if (tab === "json") return html`<${ResultJson} envelope=${run.envelope} />`;
  const { analysis } = run;
  const tables = analysis.series.length + analysis.records.length;
  return html`
    ${analysis.series.map((group) => html`<${ResultSeries} key=${group.length} group=${group} chart=${false} />`)}
    <${ResultRecords} records=${analysis.records} />
    ${tables
      ? null
      : html`<div class="card">
          <div class="card-head"><h3 class="card-title">${resultTexts.parameters}</h3></div>
          <${ResultSummary} analysis=${analysis} inputs=${run.envelope.inputs} showTiles=${false} />
        </div>`}
  `;
}

/**
 * The panel Wyniki: tiles and parameters, the chart, the call, the notices and the exports.
 *
 * @param {{run: object|null, chartSvg: object}} props the last run and the ref of its
 *   chart's SVG (for PNG)
 * @returns {object} the panel's body
 */
export function ResultsPanel({ run, chartSvg }) {
  if (!run) return html`<p class="muted">${texts.noResult}</p>`;
  const { analysis, envelope, command, options } = run;
  if (envelope.status === "cancelled") {
    return html`
      <h3 class="group-title">${resultTexts.notices}</h3>
      <${Notices} notices=${analysis.notices} program=${envelope.tool} />
    `;
  }
  const spec = exportSpec({ command, options, envelope, analysis, chartSvg });
  const shown = shownGroup(command, analysis);
  const first = shown ? charted(command, shown) : null;
  return html`
    <${ResultSummary} analysis=${analysis} inputs=${envelope.inputs} keys=${tilesOf(command, envelope, analysis)} />
    ${first ? html`<${ResultSeries} group=${first} table=${false} svgRef=${chartSvg} size="small" bare=${true} />` : null}
    <${CommandLine} command=${command} options=${options} />
    <h3 class="group-title">${resultTexts.notices}</h3>
    <${Notices} notices=${analysis.notices} program=${envelope.tool} />
    <${ExportButtons} spec=${spec} />
    <${Attribution} lines=${linesOf(envelope)} />
  `;
}
