// State of „Statystyka przepływów”: the inputs of Statystyk's `series frequency` (which
// took over Hydrolog's `stats flood-frequency` with its options, Nogat ECO-108) kept in the
// browser under "hydrolog-gui/statistics/1" (the source; the file read in the browser, its
// name and text, or a station's series handed off, its hand-off's text; the columns chosen,
// the pasted values and the return periods; the return period highlighted in the results,
// null for „brak”; the combinations shown and the axis ranges the person set, as typed; no
// results); the series of the file as the program reads it (series-file.js), with the years
// of its maxima; the ranking of the annual maxima for display; the combinations of
// distribution and fit method shown, and the best of them; and the options of
// `series homogeneity` for the same series. A first visit starts empty: no file, no
// values, no highlighted period, every distribution by L-moments only, every axis
// automatic. The axis ranges came later within version 3: a store without them has every
// axis automatic. A store from before the page read files itself names a file of the
// server's session (`values.input_file` "in/<name>"), which is gone: the section opens
// without a file and names the one to read again. The options being the same, a store of
// the inputs of `stats flood-frequency` holds those of `series frequency`.
//
// Both runs fit every distribution by every method (`distribution` and `fit_method` `all`);
// „Rozkłady” and „Metody estymacji” only choose the combinations shown
// (`shown`), so changing them recomputes nothing. The stored version became 3 then:
// `distribution` and `fit_method` left the values and `shown` came, so a version-2 store
// (one distribution and one method a run) is no longer read and the section opens as on a
// first visit, whatever series, periods, distribution and method it held.

import { api } from "../../api.js";
import { conversion } from "../../column-units.js";
import { exact, num, parseNumber } from "../../format.js";
import { useEffect, useState } from "../../html.js";
import { describeError } from "../../labels/errors.js";
import { commandEntry, ONE_OF_KEY, parseSeries } from "../../forms/model.js";
import { loadState, saveState, usePersistentState } from "../../persist.js";
import {
  columnOption,
  guessDateColumn,
  guessValueColumn,
  readSeriesFile,
  resolveColumn,
  SeriesFileError,
  seriesOf,
  unitOf,
  yearColumn,
  yearsOfColumn,
} from "../../series-file.js";

/** The key of the section's inputs and its run channel. */
export const SECTION = "statistics";

/** The command of the section (programs.js): Statystyk's flood frequency analysis. */
export const COMMAND = "statystyk series frequency";

/**
 * Exceedance probabilities p [%] of the curves: every 1% from 99% to 2% (smooth densities
 * in the body, about the mode) and finer steps at both ends, to 99,5% and 0,1%.
 */
const CURVE_PERCENTS = [
  99.5,
  ...Array.from({ length: 98 }, (_, index) => 99 - index),
  1.5, 1, 0.7, 0.5, 0.3, 0.2, 0.1,
];

/**
 * Return periods [years] of the curves of the three charts: a second run of the same series
 * gives the quantiles of every distribution with their densities on this grid, from p 99,5%
 * to 0,1% (T = 100 / p), so the curves span the empirical points; the tables show the
 * periods the person chose.
 */
export const CURVE_PERIODS = Object.freeze(CURVE_PERCENTS.map((p) => 100 / p));

/** The run channel of the curves (a channel of its own: it must not supersede the run). */
export const CURVES_CHANNEL = "statistics-curves";

/** The command of the panel „Jednorodność ciągu”: the homogeneity tests of the series. */
export const HOMOGENEITY = "statystyk series homogeneity";

/** The run channel of the homogeneity tests (its own: it must not supersede the run). */
export const HOMOGENEITY_CHANNEL = "statistics-homogeneity";

/** The field of the file in the panel Dane, which its reading problems belong to. */
export const FILE_FIELD = "input_file";

/** The period stressed when the chosen one is not among the periods: T = 100 years, p 1%. */
const FALLBACK_PERIOD = 100;

/** The options of both runs: every distribution by every method; the filters choose. */
const EVERY_COMBINATION = Object.freeze({ distribution: "all", fit_method: "all" });

/** The distributions in the order of „Rozkłady” and of the legends. */
export const DISTRIBUTIONS = Object.freeze(["gev", "log_normal", "pearson3", "weibull"]);

/** The series classes of the distributions: one colour each, whichever is best. */
export const DISTRIBUTION_CLASS = Object.freeze({ gev: "s1", log_normal: "s2", pearson3: "s3", weibull: "s6" });

/** The fit methods in the order of „Metody estymacji” and of the legends, the default first. */
export const FIT_METHODS = Object.freeze(["l_moments", "mle", "moments", "least_squares"]);

/**
 * The line-style classes of the fit methods (the kit's nogat-chart.css and css/charts.css): L-moments solid, maximum
 * likelihood dashed, moments dotted, least squares dash-dot; the colour is the
 * distribution's.
 */
export const METHOD_CLASS = Object.freeze({ l_moments: "fm-lmom", mle: "fm-mle", moments: "fm-mom", least_squares: "fm-lsq" });

/**
 * The inputs of a first visit: no series yet, no highlighted period („brak”), every
 * distribution shown by L-moments only, every axis automatic; the return periods are the
 * catalog's default, set when the command's entry arrives.
 *
 * @returns {{source: "file"|"paste", file: object|null, values: object, chosen: number|null,
 *   shown: {distributions: string[], methods: string[]}, axes: object}} the state
 */
export function initialState() {
  return {
    source: "file",
    file: null,
    values: {
      value_column: "",
      date_column: "",
      values: "",
    },
    chosen: null,
    shown: { distributions: [...DISTRIBUTIONS], methods: ["l_moments"] },
    axes: {},
  };
}

/**
 * Stored inputs made current: a store from before the page read files itself names a file
 * of the server's session (`values.input_file`, "in/<name>"), which is gone, so the section
 * opens without a file, naming it (`why` "session"), and without the columns and the
 * hand-off that came with it.
 *
 * @param {unknown} stored the stored inputs
 * @returns {unknown} the inputs (the same object when already current)
 */
export function upgraded(stored) {
  const values = stored && typeof stored === "object" ? stored.values : null;
  if (!values || typeof values !== "object" || typeof values.input_file !== "string") return stored;
  const { input_file: path, ...rest } = values;
  const name = path.replace(/^in\//, "");
  return {
    ...stored,
    file: name ? { name, text: null, why: "session" } : null,
    values: { ...rest, value_column: "", date_column: "" },
    received: name ? null : stored.received,
  };
}

/**
 * The section's inputs, stored after every change (persist.js), a store from before the
 * page read files itself made current first (upgraded).
 *
 * @returns {[object, Function, () => void, boolean]} as usePersistentState
 */
export function useSectionState() {
  // Before usePersistentState reads the store: the initializers of hooks run in order
  useState(() => {
    const stored = loadState(SECTION);
    const current = upgraded(stored);
    if (current !== stored) saveState(SECTION, current);
    return null;
  });
  return usePersistentState(SECTION, initialState);
}

/**
 * A filter of the combinations shown with one value ticked or unticked, in the order of its
 * choices.
 *
 * @param {readonly string[]} order every value, in the order of the choices
 * @param {string[]} ticked the values ticked
 * @param {string} value the value changed
 * @param {boolean} on whether it is ticked now
 * @returns {string[]} the values ticked
 */
export function toggled(order, ticked, value, on) {
  return order.filter((item) => (item === value ? on : ticked.includes(item)));
}

/**
 * The axes of the charts whose range the person may set: the return period T [years] of the
 * probability plot's Gumbel axis, Q [m³/s] of each chart and the density (the distribution
 * function keeps 0 to 1).
 */
export const AXES = Object.freeze({
  probability: Object.freeze(["t", "q"]),
  density: Object.freeze(["q", "f"]),
  distribution: Object.freeze(["q"]),
});

/**
 * The range of an axis with the limits the person typed. A limit left empty, or one that is
 * not a number, below 0 (T: not above 1 year), keeps the automatic end; limits whose range
 * would be empty or reversed leave the whole axis automatic.
 *
 * @param {{min?: string, max?: string}|undefined} typed the limits typed, as text
 * @param {[number, number]} auto the automatic range [low, high]
 * @param {string} axis the axis: "t" (T [years]), "q" or "f" (≥ 0)
 * @returns {{range: [number, number], wanted: [number, number], errors: {min?: string,
 *   max?: string}}} the range drawn, the one the limits ask for (with the automatic ends of
 *   those left out), and per end the reason a limit is left out: "number", "floor" (below 0;
 *   T not above 1) or "order"
 */
export function axisLimits(typed, auto, axis) {
  const errors = {};
  const read = (end) => {
    const value = parseNumber(typed?.[end] ?? "");
    if (value === null) return null;
    if (!Number.isFinite(value)) errors[end] = "number";
    else if (axis === "t" ? value <= 1 : value < 0) errors[end] = "floor";
    else return value;
    return null;
  };
  const min = read("min");
  const max = read("max");
  const wanted = [min ?? auto[0], max ?? auto[1]];
  if (wanted[0] < wanted[1]) return { range: wanted, wanted, errors };
  if (max !== null) errors.max = "order";
  if (min !== null) errors.min = "order";
  return { range: auto, wanted, errors };
}

/**
 * A number for a label, with at most `significant` significant digits and no trailing
 * zeros: shortNumber(1) gives "1", shortNumber(0.2) "0,2", shortNumber(3.3333) "3,33".
 *
 * @param {number} value the number
 * @param {number} [significant=3] significant digits
 * @returns {string} the text
 */
export function shortNumber(value, significant = 3) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "–";
  const rounded = Number(value.toPrecision(significant));
  const decimals = (String(rounded).split(".")[1] || "").length;
  return num(rounded, decimals);
}

/**
 * The return periods of the form, as numbers (empty when the text does not parse).
 *
 * @param {string|undefined} text the series text of `return_periods`
 * @returns {number[]} the periods in the order given
 */
export function periodsOf(text) {
  const parsed = parseSeries(text || "");
  return parsed.bad ? [] : parsed.values;
}

/**
 * The return period the results stress: none for „brak” (null chosen), else the one chosen
 * when the periods hold it, else 100 years, else the longest period.
 *
 * @param {number[]} periods the return periods
 * @param {number|null} chosen the period chosen, null for „brak”
 * @returns {number|null} the period, null for „brak” or without periods
 */
export function stressedPeriod(periods, chosen) {
  if (chosen === null || chosen === undefined || !periods.length) return null;
  if (periods.includes(chosen)) return chosen;
  if (periods.includes(FALLBACK_PERIOD)) return FALLBACK_PERIOD;
  return Math.max(...periods);
}

/**
 * The second return period of the tiles and the table: 10 years, else the first other one.
 *
 * @param {number[]} periods the return periods
 * @param {number|null} stressed the stressed period
 * @returns {number|null} the period, null when there is no other
 */
export function secondPeriod(periods, stressed) {
  if (periods.includes(10) && stressed !== 10) return 10;
  return periods.find((period) => period !== stressed) ?? null;
}

/**
 * The catalog index of the `one_of` group of the inline series (`values`): every run sends
 * its series inline, that of a file read in the browser too.
 *
 * @param {object} model the result of fieldModel
 * @returns {number} the index of the group holding `values`
 */
export function seriesGroup(model) {
  const found = model && model.oneOf ? model.oneOf.groups.find((group) => group.members.includes("values")) : null;
  return found ? found.index : 0;
}

/**
 * The values of the form for the catalog's model: the inputs, every distribution by every
 * fit method (the filters choose what is shown) and the group of the inline series.
 *
 * @param {{values: object}} state the section's inputs
 * @param {object|null} model the result of fieldModel (null before the entry arrives)
 * @returns {object} the values
 */
export function formValues(state, model) {
  const values = { ...state.values, ...EVERY_COMBINATION };
  return model && model.oneOf ? { ...values, [ONE_OF_KEY]: seriesGroup(model) } : values;
}

/**
 * A field of the panel Dane for an option the form does not take (the file and its
 * columns, read in the page): its label and the catalog's Polish meaning.
 *
 * @param {object} doc the command's catalog document
 * @param {string} name the option, e.g. "value_column"
 * @param {string} label the field's label
 * @returns {{name: string, label: string, description: string, defaultText: null}} the field
 */
export function catalogField(doc, name, label) {
  const option = ((commandEntry(doc) || {}).options || []).find((item) => item.name === name) || {};
  const polish = (option.i18n && option.i18n.pl) || {};
  return { name, label, description: polish.description || option.description || "", defaultText: null };
}

/** The longest text of a file kept between visits [characters]: the browser keeps a few MB for the whole page. */
const KEPT_CHARS = 1_000_000;

/** The texts of the files too long to keep, by name: they stay until the page closes. */
const held = new Map();

/**
 * What the section keeps of a file read in the browser: its name, text and size, and the
 * kind "handoff" of a station's series handed off (its hand-off's text, read as JSON). A
 * text longer than KEPT_CHARS stays in the page and is not stored (`why` "size").
 *
 * @param {{name: string, text: string, bytes?: number|null, kind?: string|null}} file the
 *   file's name, its text, the size of its bytes and its kind
 * @returns {{name: string, text: string|null, bytes: number|null, kind?: string,
 *   why?: string}} what the section keeps
 */
export function keptFile({ name, text, bytes = null, kind = null }) {
  const kept = { name, bytes, ...(kind ? { kind } : {}) };
  if (text.length <= KEPT_CHARS) return { ...kept, text };
  held.set(name, text);
  return { ...kept, text: null, why: "size" };
}

/**
 * The text of a kept file.
 *
 * @param {object|null} file what the section keeps of the file
 * @returns {string|null} its text, null when the page no longer has it (a file of a former
 *   server's session, a long one after the page closed)
 */
export function fileText(file) {
  if (!file) return null;
  if (typeof file.text === "string") return file.text;
  return file.why === "size" ? (held.get(file.name) ?? null) : null;
}

const readings = new WeakMap();

/**
 * The table of a kept file, as Statystyk reads it (series-file.js), read once per file.
 *
 * @param {object|null} file what the section keeps of the file
 * @returns {{table: object|null, message?: string}|null} the table, or the Polish problem
 *   that keeps Statystyk from reading it; null without a text
 */
export function readFile(file) {
  const text = fileText(file);
  if (text === null) return null;
  let reading = readings.get(file);
  if (!reading) {
    try {
      reading = { table: readSeriesFile(text, { name: file.name, json: file.kind === "handoff" }) };
    } catch (error) {
      if (!(error instanceof SeriesFileError)) throw error;
      reading = { table: null, message: error.message };
    }
    readings.set(file, reading);
  }
  return reading;
}

/**
 * The columns of a new file: the last column of numbers (the variable of a station's
 * series) and the column of dates of a daily series, as the names that find them.
 *
 * @param {object} table the file's table
 * @returns {{value_column: string, date_column: string}} the columns, "" for none
 */
export function guessedColumns(table) {
  const value = guessValueColumn(table);
  const date = guessDateColumn(table);
  return { value_column: value ? columnOption(value, table.columns) : "", date_column: date ? columnOption(date, table.columns) : "" };
}

/**
 * The series of a file for the runs, as Statystyk reads the file with its column options
 * (series-file.js seriesOf): the values with the dates of the date column, or, without one,
 * the years of the file's year column (the `year_column` of Statystyk's homogeneity tests);
 * the years of the maxima for display also from a column of years in any order (maxima
 * ranked by value).
 *
 * @param {object} table the file's table
 * @param {{value_column?: string, date_column?: string}} values the columns chosen
 * @returns {{series: object, years: number[]|null}|{problem: {option: string, message:
 *   string}}} the series (seriesOf) and the years of its maxima, or the problem of the
 *   option it belongs to (FILE_FIELD for the file)
 */
export function fileSeries(table, values) {
  const valueColumn = values.value_column || null;
  const dateColumn = values.date_column || null;
  try {
    const years = dateColumn ? null : yearColumn(table, valueColumn ? resolveColumn(valueColumn, table.columns) : null);
    const series = seriesOf(table, { valueColumn, dateColumn, yearColumn: years });
    let shown = series.years;
    if (!shown && !series.dates) {
      const other = table.columns.find((column) => column !== series.column && yearsOfColumn(table, column));
      if (other) {
        const all = yearsOfColumn(table, other);
        shown = series.rows.map((row) => all[row]);
      }
    }
    // The section's axes, tiles and tables are in m³/s: a discharge in another unit converts
    const { known, convert } = conversion(unitOf(table, series.column) || "m3/s", "m3/s");
    const converted = known && convert !== null && convert(1) !== 1;
    return { series: converted ? { ...series, values: series.values.map(convert), converted } : series, years: shown };
  } catch (error) {
    if (!(error instanceof SeriesFileError)) throw error;
    return { problem: { option: error.option || FILE_FIELD, message: error.message } };
  }
}

/**
 * The options of a file's series in a run of the section: its values, with the dates of a
 * daily series.
 *
 * @param {{values: number[], dates: string[]|null}} series the series (fileSeries)
 * @returns {{values: number[], dates?: string[]}} the options
 */
export function seriesOptions(series) {
  return series.dates ? { values: series.values, dates: series.dates } : { values: series.values };
}

/**
 * The options of `series homogeneity` for the series of a run of the section: its values
 * with the dates of a daily series, or with the years of a file's annual maxima (so the
 * split and the change point have their years), and the providers' lines.
 *
 * @param {object} sent the options of the run of `series frequency`
 * @param {{years: number[]|null}|null} series the file's series (fileSeries), null for
 *   pasted values
 * @returns {object} the options
 */
export function homogeneityOptions(sent, series) {
  const options = { values: sent.values };
  if (sent.dates) options.dates = sent.dates;
  else if (series && series.years) options.years = series.years;
  if (sent.attribution) options.attribution = sent.attribution;
  return options;
}

/**
 * The call shown with a result: the options sent, for a file read from the person's disk
 * the file with its columns instead of its series (the call the person runs with that
 * file, which brings its own lines).
 *
 * @param {object} sent the options of the run
 * @param {object|null} file what the section keeps of the file, null for pasted values
 * @param {{value_column?: string, date_column?: string}} values the columns chosen
 * @param {{converted?: boolean}|null} [series] the file's series (fileSeries): one converted
 *   to m³/s is shown as sent, since the file has it in another unit
 * @returns {object} the options of the call
 */
export function callOptions(sent, file, values, series = null) {
  if (!file || file.kind === "handoff" || (series && series.converted)) return sent;
  const call = { input_file: file.name, value_column: values.value_column };
  if (values.date_column) call.date_column = values.date_column;
  for (const [name, value] of Object.entries(sent)) {
    if (!["values", "dates", "attribution"].includes(name)) call[name] = value;
  }
  return call;
}

/**
 * The annual maxima ranked for the table: each sorted value with its year (when known) and
 * the empirical exceedance probability of the result. A stable sort keeps tied maxima in
 * the order of the years.
 *
 * @param {object} result the result of `series frequency`
 * @param {number[]|null} years the years of `annual_maxima`, in its order
 * @returns {Array<{rank: number, year: number|null, value: number, p: number}>} the rows
 */
export function rankedMaxima(result, years) {
  const maxima = result.annual_maxima || [];
  const order = maxima.map((value, index) => ({ value, year: years && years.length === maxima.length ? years[index] : null }));
  order.sort((a, b) => b.value - a.value);
  const empirical = result.empirical || {};
  const probabilities = empirical.exceedance_prob || [];
  const sorted = empirical.values_sorted || [];
  return sorted.map((value, index) => ({
    rank: index + 1,
    year: order[index] && order[index].value === value ? order[index].year : null,
    value,
    p: probabilities[index],
  }));
}

/**
 * The years of a result's maxima: the hydrological years of a daily series, else those of
 * the file, one per maximum.
 *
 * @param {object} result the result
 * @param {number[]|null} years the years of the file's maxima (fileSeries)
 * @returns {number[]|null} the years
 */
export function maximaYears(result, years) {
  if (Array.isArray(result.hydrological_years)) return result.hydrological_years;
  return years && years.length === result.n_years ? years : null;
}

/**
 * The quantile of a distribution at a return period.
 *
 * @param {object} fit a fitted distribution of the result
 * @param {number} period the return period [years]
 * @returns {number|null} the quantile, null when the period was not asked for
 */
export function quantileAt(fit, period) {
  const index = (fit.return_periods || []).findIndex((value) => Math.abs(value - period) < 1e-9);
  return index < 0 ? null : fit.quantiles[index];
}

/**
 * The exceedance probability [%] of a return period as Statystyk gives it.
 *
 * @param {object} fit a fitted distribution of the result
 * @param {number} period the return period [years]
 * @returns {number|null} p [%], null when the period was not asked for
 */
export function percentAt(fit, period) {
  const index = (fit.return_periods || []).findIndex((value) => Math.abs(value - period) < 1e-9);
  return index < 0 ? null : fit.exceedance_probabilities[index] * 100;
}

/**
 * The interval of a combination the results show (ECO-091): the first entry of its
 * `intervals` (one per confidence level asked, in that order; the section asks the
 * command's default) whose bounds Statystyk computed. Moments and least squares have none,
 * nor has a fit whose bootstrap or delta method failed: their entries keep the level only.
 *
 * @param {object|null} fit a fitted distribution of the result (or of the curves' run)
 * @returns {{confidence_level: number, ci_method: string, ci_lower: (number|null)[],
 *   ci_upper: (number|null)[]}|null} the entry, null when no level is computed
 */
export function shownInterval(fit) {
  const entries = fit && Array.isArray(fit.intervals) ? fit.intervals : [];
  return entries.find((entry) => entry.ci_method && Array.isArray(entry.ci_lower) && Array.isArray(entry.ci_upper)) || null;
}

/**
 * The ends of a combination's shown interval at a return period.
 *
 * @param {object} fit a fitted distribution of the result
 * @param {number} period the return period [years]
 * @returns {{lower: number|null, upper: number|null}|null} the ends (one null where Statystyk
 *   left it out: below 0), null without an interval or without the period
 */
export function boundsAt(fit, period) {
  const entry = shownInterval(fit);
  const index = (fit.return_periods || []).findIndex((value) => Math.abs(value - period) < 1e-9);
  return entry && index >= 0 ? { lower: entry.ci_lower[index], upper: entry.ci_upper[index] } : null;
}

/**
 * A confidence level in per cent as the texts write it: 0.95 gives "95", 0.683 "68,3".
 *
 * @param {number} level the confidence level, in (0, 1)
 * @returns {string} the per cent
 */
export function levelPercent(level) {
  return exact(level * 100);
}

/**
 * The key of a fitted combination of a distribution and a fit method, as the library keys
 * the fits of every method: "gev/l_moments".
 *
 * @param {object} fit a fitted distribution of the result
 * @returns {string} the key
 */
export function fitKey(fit) {
  return `${fit.distribution_name}/${fit.fit_method}`;
}

/**
 * The fits of the combinations shown: a distribution ticked in „Rozkłady” by a method ticked
 * in „Metody estymacji”, in the result's order (by AIC, null last).
 *
 * @param {object[]} fits the fitted distributions of a result
 * @param {{distributions: string[], methods: string[]}} shown the filters
 * @returns {object[]} the fits shown
 */
export function shownFits(fits, shown) {
  return fits.filter((fit) => shown.distributions.includes(fit.distribution_name) && shown.methods.includes(fit.fit_method));
}

/**
 * The notices naming one combination in their details: a fit outside its support, one left
 * out, an interval not computed (ECO-091).
 */
const COMBINATION_NOTICES = new Set(["outside_support", "distribution_left_out", "interval_not_computed"]);

/**
 * The notices of a run for the combinations shown: a notice naming a combination
 * (`details.distribution` and `details.fit_method`) only while it is shown, the others all.
 *
 * @param {object[]} notices the notices of the envelope
 * @param {{distributions: string[], methods: string[]}} shown the filters
 * @returns {object[]} the notices shown
 */
export function shownNotices(notices, shown) {
  return notices.filter((notice) => {
    if (!COMBINATION_NOTICES.has(notice.code)) return true;
    const details = notice.details || {};
    return shown.distributions.includes(details.distribution) && shown.methods.includes(details.fit_method);
  });
}

/**
 * The best of the fits shown: the lowest AIC. A fit without one (null: a maximum outside its
 * support) ranks after every other and ties keep the result's order, as Statystyk ranks.
 *
 * @param {object[]} fits the fits shown
 * @returns {object|null} the best fit, null when none is shown
 */
export function bestFit(fits) {
  const aic = (fit) => (typeof fit.aic === "number" ? fit.aic : Infinity);
  return fits.reduce((best, fit) => (best === null || aic(fit) < aic(best) ? fit : best), null);
}

/**
 * The fits ticked „W tabeli kwantyli”, in the order of the table.
 *
 * @param {object} result the result of `series frequency`
 * @param {string[]} ticked the keys of the ticked combinations (fitKey)
 * @returns {object[]} the fits
 */
export function tickedFits(result, ticked) {
  return result.distributions.filter((fit) => ticked.includes(fitKey(fit)));
}

const docs = new Map();

/**
 * One command's catalog entry, fetched once; a failed fetch is reported (and tried again on
 * the next mount).
 *
 * @param {string} name the command
 * @returns {{doc: object|null, error: string|null}} the hydrolog-commands/1 document
 */
export function useCommandDoc(name) {
  const [state, setState] = useState(() => ({ doc: docs.get(name) || null, error: null }));
  useEffect(() => {
    if (state.doc) return undefined;
    let alive = true;
    api
      .command(name)
      .then((doc) => {
        docs.set(name, doc);
        if (alive) setState({ doc, error: null });
      })
      .catch((error) => {
        if (alive) setState({ doc: null, error: error && error.doc ? describeError(error.doc).text : String((error && error.message) || error) });
      });
    return () => {
      alive = false;
    };
  }, [name]);
  return state;
}

