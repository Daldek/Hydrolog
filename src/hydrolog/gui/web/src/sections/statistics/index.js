// „Statystyka przepływów”: the flood frequency analysis of annual maxima (Statystyk's
// `series frequency`, which took over Hydrolog's `stats flood-frequency`, Nogat ECO-108;
// plan S5). The series is a file read in the browser, as the program reads `input_file`
// (series-file.js: a CSV or JSON of the person's, its columns chosen from its header), or
// pasted values; a first visit has neither (the guide, guide/#statistics, has a worked
// example). Every run sends its series inline: the values (a file's missing values left
// out, which the results' notices say as the program said them), with the dates of a daily
// series, never a file: the page is a client of Statystyk's server beside `hydrolog server`
// (statystyk/api/v1). The pasted values and the periods are the catalog's fields. The
// result follows every change of the inputs sent (plan 2026-11-06, D9; no „Oblicz”): 250
// ms after the last change of valid inputs (recompute.js, as in Hydrogram zlewni: the
// newest run wins) the command runs with every distribution by every fit method, a second
// run of the same series on a dense grid of return periods gives the curves of the
// probability plot, the density and the distribution function, and a third, `series
// homogeneity` of the same series (with the years of a file's annual maxima), gives the
// panel „Jednorodność ciągu” and its notice.
// „Rozkłady” and „Metody estymacji” choose the combinations shown without a new run (plan
// 2026-11-06, D7). The result shows the active combination (the best one shown, the lowest
// AIC, until a click on another's row of the distributions table) in the tiles and on the
// charts, the quantiles of the combinations ticked in that table (the best one until the
// person ticks or unticks a row; any, none included), the goodness of fit and the notices in
// Polish (a notice naming a combination only while it is shown); neither choice is stored,
// and an active one no longer shown gives way to the best one. „Do porównania” hands the
// active combination's stressed quantile to Hydrogram zlewni (store "reference"); it is off
// while „Wyróżniony w wynikach” is „brak” (the first visit). Invalid inputs run nothing and
// keep the last result („Dane niepełne”); an empty required field says so once touched, a
// file the program could not read says why at once. „Zakres osi” under each chart sets its axis
// ranges without a new run, stored with the inputs; „Auto” restores the ranges of the result
// (plan 2026-11-06, D8).
// A station's series handed off by Archiwista (ADR-0020, „Wczytaj z Archiwisty”) arrives
// through useHandoffInbox as the section's file, its hand-off's text, which is read as
// the program reads a hand-off (the columns `date` or `year` and its variable), and the data
// panel names where it came from until the series is changed, with the providers' lines of
// the series (its hand-off's, or for an older one the set the page's document gives for the
// provider its provenance names: attribution.js receivedLines). Every run carries as its
// option `attribution` the lines of the series: the hand-off's and those its file brings
// (its columns of lines, the fields of a JSON document), as the server took them from a file
// it read (the flood quantiles, the curves and the homogeneity tests; a run waits for the
// page's document the lines need). The views and exports show and carry the lines of the
// run's envelope.

import { api } from "../../api.js";
import { NO_LINES, linesOf, mergeLines, receivedLines, withAttribution } from "../../attribution.js";
import { extent } from "../../../nogat/nogat-chart.js";
import { useHandoffInbox } from "../../handoff/handoff-panel.js";
import { inputText, num, plural } from "../../format.js";
import { FORM_ERROR } from "../../forms/command-form.js";
import { fieldModel, isActive, toOptions, validate, withReason } from "../../forms/model.js";
import { html, useEffect, useMemo, useRef, useState } from "../../html.js";
import { common, t } from "../../labels/common.js";
import { describeError, errors as errorTexts, reasonText } from "../../labels/errors.js";
import { statsInfo } from "../../labels/info/stats.js";
import { shell } from "../../labels/shell.js";
import { statistics as texts } from "../../labels/statistics.js";
import { createChannel } from "../../recompute.js";
import { readFileText, SeriesFileError } from "../../series-file.js";
import { useSession } from "../../session.js";
import { useStore } from "../../store.js";
import { registerInfo, registerServed } from "../../ui/info.js";
import { Seg } from "../../ui/seg.js";
import { status } from "../../ui/status.js";
import { toast } from "../../ui/toast.js";
import { ViewLayout } from "../../ui/view-layout.js";
import { DataPanel } from "./data-panel.js";
import { exportSpec } from "./export.js";
import { CenterBody, fitName, ResultsPanel } from "./results-panel.js";
import {
  bestFit,
  callOptions,
  catalogField,
  COMMAND,
  CURVE_PERIODS,
  CURVES_CHANNEL,
  DISTRIBUTIONS,
  FILE_FIELD,
  fileSeries,
  FIT_METHODS,
  fitKey,
  formValues,
  guessedColumns,
  HOMOGENEITY,
  HOMOGENEITY_CHANNEL,
  homogeneityOptions,
  keptFile,
  maximaYears,
  percentAt,
  periodsOf,
  quantileAt,
  rankedMaxima,
  readFile,
  SECTION,
  seriesOptions,
  shortNumber,
  shownFits,
  stressedPeriod,
  toggled,
  useCommandDoc,
  useSectionState,
} from "./state.js";

registerInfo(statsInfo);

const FORM_ID = "st-form";
/** The axis limits of a store from before „Zakres osi”: every axis automatic. */
const NO_AXES = Object.freeze({});
/** The catalog's options the form leaves out with a file: its series is the file's. */
const FILE_HIDES = Object.freeze(["values"]);
const NO_HIDES = Object.freeze([]);
/** The message of a required field not given. */
const REQUIRED = withReason(reasonText("required"), "required");

/**
 * The message of a failed request, in Polish.
 *
 * @param {unknown} error the error
 * @returns {string} the message
 */
function messageOf(error) {
  if (error && error.doc) return describeError(error.doc).text;
  return String((error && error.message) || error);
}

/**
 * The problems of the file of the series by field: none chosen (or one the page no longer
 * has), one Statystyk could not read, a column or cell of the series it would refuse.
 *
 * @param {object|null} file what the section keeps of the file (state.js keptFile)
 * @param {{table: object|null, message?: string}|null} reading its reading (readFile)
 * @param {object|null} read its series or the problem of one of its fields (fileSeries)
 * @returns {Object<string, string>} the messages by field
 */
function fileProblems(file, reading, read) {
  if (file && file.why === "unreadable") return { [FILE_FIELD]: file.message };
  if (!reading) return { [FILE_FIELD]: REQUIRED };
  if (!reading.table) return { [FILE_FIELD]: reading.message };
  return read.problem ? { [read.problem.option]: read.problem.message } : {};
}

/**
 * The section „Statystyka przepływów”.
 *
 * @returns {object} the section
 */
export default function Statistics() {
  const { doc, error: docError } = useCommandDoc(COMMAND);
  const session = useSession();
  const [state, setState, reset] = useSectionState();
  // A file read (the person's or a hand-off's series): its columns guessed from its header
  const openFile = (file, received = null) =>
    setState((old) => {
      const reading = readFile(file);
      const columns = reading && reading.table ? guessedColumns(reading.table) : { value_column: "", date_column: "" };
      return { ...old, source: "file", file, values: { ...old.values, ...columns }, received };
    });
  // A hand-off: its series replaces the section's, the distributions and periods stay.
  useHandoffInbox(SECTION, ({ file, received }) => {
    setTouched({});
    setFailure(null);
    setRun(null);
    openFile(keptFile({ ...file, kind: "handoff" }), received);
  });
  const [, setStatus] = useStore("status");
  const [, setContext] = useStore("context");
  const [reference, setReference] = useStore("reference");
  const [tab, setTab] = useState("chart");
  const [touched, setTouched] = useState({});
  const [run, setRun] = useState(null);
  const [failure, setFailure] = useState(null);
  const [busy, setBusy] = useState(false);
  const chartSvg = useRef(null);
  const outcome = useRef(null);
  const channel = useMemo(() => createChannel({ onBusy: setBusy, onOutcome: (next) => outcome.current(next) }), []);
  useEffect(() => () => channel.dispose(), [channel]);
  // The combinations ticked „W tabeli kwantyli” (null: the best one) and the active one
  // (null: the best) of one run, as keys (fitKey); another run starts again
  const [picked, setPicked] = useState({ run: null, names: null, active: null });

  const base = useMemo(() => (doc ? fieldModel(doc) : null), [doc]);
  // Statystyk's range of the record's length, checked by the explanation of the analysis
  useEffect(() => {
    if (doc) registerServed(doc, (range) => (range.method === "flood_frequency" ? "stats-flood-frequency" : null));
  }, [doc]);
  const fields = useMemo(
    () =>
      doc
        ? {
            file: catalogField(doc, FILE_FIELD, texts.inputFile),
            value: catalogField(doc, "value_column", texts.valueColumn),
            date: catalogField(doc, "date_column", texts.dateColumn),
          }
        : null,
    [doc],
  );
  const values = useMemo(() => formValues(state, base), [state, base]);
  const fromFile = state.source === "file";
  const hide = fromFile ? FILE_HIDES : NO_HIDES;
  const model = useMemo(() => (doc ? fieldModel(doc, { values, hide }) : null), [doc, values, hide]);
  // The file and its series as Statystyk reads them (read once per file)
  const file = fromFile ? state.file || null : null;
  const reading = readFile(file);
  const table = reading ? reading.table : null;
  const read = useMemo(() => (table ? fileSeries(table, state.values) : null), [table, state.values.value_column, state.values.date_column]);
  const formProblems = useMemo(() => (model ? validate(model, values) : {}), [model, values]);
  const problems = useMemo(
    () => (fromFile ? { ...fileProblems(file, reading, read), ...formProblems } : formProblems),
    [fromFile, file, reading, read, formProblems],
  );
  const valid = Boolean(model) && !Object.keys(problems).length;
  // The providers' lines of a received series (null while the page's document they need has
  // not arrived: nothing runs before) and those the file brings
  const lines = state.received ? receivedLines(state.received, session) : NO_LINES;
  const sentLines = mergeLines(lines, table ? table.lines : NO_LINES);
  const linesKey = JSON.stringify(sentLines);
  const options = useMemo(() => {
    if (!valid || sentLines === null) return null;
    const sent = toOptions(model, values);
    return withAttribution(fromFile ? { ...sent, ...seriesOptions(read.series) } : sent, sentLines);
  }, [valid, model, values, fromFile, read, linesKey]);
  const tested = useMemo(() => (options ? homogeneityOptions(options, fromFile ? read.series : null) : null), [options]);

  // A first visit: the catalog's default return periods
  useEffect(() => {
    if (!base || state.values.return_periods !== undefined) return;
    const field = base.fields.find((item) => item.name === "return_periods");
    if (!field || !Array.isArray(field.default)) return;
    const text = field.default.map(inputText).join("; ");
    setState((old) => (old.values.return_periods !== undefined ? old : { ...old, values: { ...old.values, return_periods: text } }));
  }, [base, state.values.return_periods]);

  const onValue = (name, value) => {
    setTouched((old) => ({ ...old, [name]: true }));
    setState((old) => ({ ...old, values: { ...old.values, [name]: value }, received: name === "values" ? null : old.received }));
  };

  // A file of the person's: read in the browser, nothing is sent; another series than a
  // received one, whose origin goes
  const onFile = async (chosen) => {
    setTouched((old) => ({ ...old, [FILE_FIELD]: true }));
    let text;
    try {
      text = await readFileText(chosen);
    } catch (error) {
      const message = error instanceof SeriesFileError ? error.message : t(texts.file.browser, { message: messageOf(error) });
      setState((old) => ({ ...old, source: "file", file: { name: chosen.name, text: null, bytes: chosen.size, why: "unreadable", message }, received: null }));
      return;
    }
    openFile(keptFile({ name: chosen.name, text, bytes: chosen.size }));
  };

  const onSource = (source) => {
    setState((old) => ({ ...old, source, received: null }));
  };

  // „Rozkłady” and „Metody estymacji”: what the run shows, not what it computes
  const onShown = (filter, value, on) =>
    setState((old) => {
      const order = filter === "methods" ? FIT_METHODS : DISTRIBUTIONS;
      return { ...old, shown: { ...old.shown, [filter]: toggled(order, old.shown[filter], value, on) } };
    });

  // „Zakres osi”: a limit typed for an axis of a chart, or „Auto” (axis null) for the chart
  const onAxis = (chart, axis, end, text) =>
    setState((old) => {
      const axes = { ...(old.axes || {}) };
      if (axis === null) delete axes[chart];
      else axes[chart] = { ...axes[chart], [axis]: { ...axes[chart]?.[axis], [end]: text } };
      return { ...old, axes };
    });

  // Live recompute (plan 2026-11-06, D9; recompute.js as in Hydrogram zlewni): valid inputs
  // run the tables, the curves and the homogeneity tests 250 ms after the last change; only
  // the newest run's outcome is applied
  const key = useMemo(() => (options ? JSON.stringify([options, tested]) : null), [options, tested]);
  const latestKey = useRef(key);
  latestKey.current = key;

  outcome.current = (next) => {
    // The task returns its errors; a rejection would be a fault of the GUI itself
    const value = next.ok ? next.value : { key: latestKey.current, error: { code: "internal_error", message: messageOf(next.error) } };
    if (value.error) {
      const described = describeError(value.error);
      const field = described.option && model ? model.fields.find((item) => item.name === described.option) : null;
      const message = withReason(described.text, described.reason);
      setFailure({
        key: value.key,
        errors: field && isActive(model, field) ? { [described.option]: message } : { [FORM_ERROR]: { title: described.title, text: message } },
        text: message,
      });
      return;
    }
    const { sent, series, envelope, drawn, homogeneity } = value;
    const result = envelope.status === "ok" ? envelope.result : null;
    const years = result ? maximaYears(result, series.years) : null;
    setFailure(null);
    setRun({
      options: sent,
      ...series,
      envelope,
      key: value.key,
      curves: drawn.envelope ? drawn.envelope.result : null,
      curvesError: result && !drawn.envelope ? drawn.error : null,
      homogeneity: homogeneity.envelope || null,
      homogeneityError: result && !homogeneity.envelope ? homogeneity.error : null,
      years,
      ranked: result ? rankedMaxima(result, years) : [],
    });
  };

  useEffect(() => {
    if (!key || (run && run.key === key) || (failure && failure.key === key)) {
      channel.cancel();
      return;
    }
    const sent = options;
    const asked = tested;
    // What the run names and shows besides its result: the call, the series' name (its
    // file's, the hand-off's subject; none pasted), the missing values left out and the
    // years of a file's maxima
    const series = {
      call: callOptions(sent, file, state.values),
      name: file ? file.name : null,
      handoff: Boolean(file && file.kind === "handoff"),
      missing: read ? read.series.missing : null,
      years: read ? read.years : null,
    };
    channel.request(async (signal) => {
      // The curves and the homogeneity tests are not the result: their failure leaves it shown
      const beside = (promise) =>
        promise
          .then((envelope) => (envelope.status === "ok" ? { envelope } : { error: texts.results.cancelled }))
          .catch((error) => {
            if (error && error.name === "AbortError") throw error;
            return { error: messageOf(error) };
          });
      try {
        const curves = beside(api.run(COMMAND, { ...sent, return_periods: [...CURVE_PERIODS] }, { channel: CURVES_CHANNEL, signal }));
        const testedRun = beside(api.run(HOMOGENEITY, asked, { channel: HOMOGENEITY_CHANNEL, signal }));
        const [envelope, drawn, homogeneity] = await Promise.all([api.run(COMMAND, sent, { channel: SECTION, signal }), curves, testedRun]);
        return { key, sent, series, envelope, drawn, homogeneity };
      } catch (error) {
        if (error && error.name === "AbortError") throw error;
        return { key, error: error && error.doc ? error.doc : { code: "internal_error", message: messageOf(error) } };
      }
    });
  }, [key]);

  const clear = () => {
    channel.cancel();
    reset();
    setRun(null);
    setFailure(null);
    setTouched({});
  };

  // Messages: the server's for these inputs, and the form's own; an empty required field only
  // once touched (a first visit is empty and runs nothing)
  const current = failure && failure.key === key ? failure : null;
  const shownProblems = {};
  for (const [name, message] of Object.entries(problems)) {
    if (!message.endsWith(" · required") || touched[name]) shownProblems[name] = message;
  }
  const shownErrors = { ...(current ? current.errors : {}), ...shownProblems };
  const firstProblem = Object.keys(shownProblems)[0] ?? null;

  const result = run && run.envelope.status === "ok" ? run.envelope.result : null;
  // The combinations shown and the best of them (the lowest AIC)
  const visible = useMemo(() => (result ? shownFits(result.distributions, state.shown) : []), [result, state.shown]);
  const best = bestFit(visible);
  const bestKey = best ? fitKey(best) : null;
  // The choices of this run: the ticked combinations (the best one until the person ticks or
  // unticks one, then any, none included; those shown count) and the active one, else the
  // best
  const own = picked.run === run;
  const keys = visible.map(fitKey);
  const wanted = own && picked.names !== null ? picked.names : bestKey ? [bestKey] : [];
  const ticked = wanted.filter((key) => keys.includes(key));
  const active = own && picked.active && keys.includes(picked.active) ? picked.active : bestKey;
  const onTick = (key, on) =>
    setPicked({ run, names: on ? [...wanted, key] : wanted.filter((item) => item !== key), active: own ? picked.active : null });
  const onActive = (key) => setPicked({ run, names: own ? picked.names : null, active: key });
  const fit = visible.find((item) => fitKey(item) === active) || null;
  const runPeriods = fit ? fit.return_periods : [];
  const runStressed = stressedPeriod(runPeriods, state.chosen);
  const periods = periodsOf(state.values.return_periods);
  const stressed = stressedPeriod(periods, state.chosen);
  const runFile = run ? run.name || texts.pasted : null;

  // The badge and the state under the panel Dane, as in Hydrogram zlewni: the form's problems
  // (no run, the last result kept), an error of the server, busy, ok
  let badge = null;
  let calc;
  if (firstProblem) {
    badge = status("invalid", `${shell.status.invalid.text}: ${firstProblem}`);
    calc = { kind: "warn", text: t(errorTexts.count, { count: plural(Object.keys(shownProblems).length, errorTexts.countForms) }) };
  } else if (current) {
    badge = status("error", undefined, current.text);
    calc = { kind: "bad", text: texts.calc.error };
  } else if (busy) {
    badge = status("busy");
    calc = { kind: "busy", text: texts.calc.busy };
  } else if (key && run && run.key === key) {
    if (result) badge = status("ok");
    calc = { kind: "ok", text: texts.calc.ok };
  } else if (key) {
    if (result) badge = status("ok");
    calc = { kind: "waiting", text: texts.calc.waiting };
  } else {
    // Nothing to run: a first visit, or a result kept while a field it needs is empty
    const missing = Object.keys(problems)[0];
    if (result && missing) badge = status("invalid", `${shell.status.invalid.text}: ${missing}`);
    calc = { kind: "idle", text: texts.calc.idle };
  }
  const badgeKey = JSON.stringify(badge);
  useEffect(() => setStatus(badge), [badgeKey]);

  // The breadcrumbs: the series and its years
  let context = null;
  if (result) {
    const years = plural(result.n_years, texts.yearForms);
    const known = run.years && run.years.length ? extent(run.years) : null;
    context = known
      ? t(texts.contextRange, { file: runFile, years, first: known[0], last: known[1] })
      : t(texts.context, { file: runFile, years });
  } else if (file) {
    context = table ? t(texts.context, { file: file.name, years: plural(table.rows, texts.rowForms) }) : file.name;
  } else if (state.source === "paste") {
    context = texts.pasted;
  }
  useEffect(() => setContext(context), [context]);

  // „Do porównania”: the stressed quantile of the active distribution; off for „brak”
  const q = fit && runStressed !== null ? quantileAt(fit, runStressed) : null;
  const p = fit && runStressed !== null ? percentAt(fit, runStressed) : null;
  let referenceState = null;
  if (q !== null && p !== null) {
    const label = t(texts.results.referenceLabel, { p: shortNumber(p), name: fitName(fit) });
    const pressed = Boolean(reference && reference.peak_m3s === q && reference.label === label);
    referenceState = {
      pressed,
      toggle: () => {
        if (pressed) {
          setReference(null);
          toast(texts.results.referenceCleared);
        } else {
          setReference({ label, peak_m3s: q, source: t(texts.results.referenceSource, { file: runFile }) });
          toast(t(texts.results.referenceSet, { p: shortNumber(p), q: num(q, 1) }));
        }
      },
    };
  } else if (fit && runStressed === null) {
    referenceState = { pressed: false, toggle: null };
  }

  const spec = result ? exportSpec({ run, ticked, chartSvg: tab === "chart" ? chartSvg : null }) : null;

  let leftBody;
  if (docError) leftBody = html`<p class="err" role="alert">${docError}</p>`;
  else if (!model) leftBody = html`<p class="muted" role="status">${common.loading}</p>`;
  else {
    leftBody = html`<${DataPanel}
      model=${model}
      values=${values}
      source=${state.source}
      file=${file}
      reading=${reading}
      fields=${fields}
      received=${state.received || null}
      lines=${lines}
      errors=${shownErrors}
      onValue=${onValue}
      onSource=${onSource}
      onFile=${onFile}
      shown=${state.shown}
      onShown=${onShown}
      periods=${periods}
      stressed=${stressed}
      onChosen=${(period) => setState((old) => ({ ...old, chosen: period }))}
      seriesMeta=${result && run.key === key ? plural(result.n_years, texts.yearForms) : null}
      formId=${FORM_ID}
    />`;
  }

  const left = {
    sub: COMMAND,
    body: leftBody,
    foot: html`
      <span class=${`calc-state${calc.kind !== "ok" ? ` ${calc.kind}` : ""}`} data-calc=${calc.kind} role="status">
        <i class="dot" aria-hidden="true"></i><span>${calc.text}</span>
      </span>
      <button class="btn ghost sm icon foot-end" type="button" aria-label=${common.actions.clear} title=${texts.clearTitle} onClick=${clear}>
        <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10a6 6 0 1 0 1.8-4.3M4 4v3.5h3.5" /></svg>
      </button>
    `,
  };
  const center = {
    label: texts.tabs[tab],
    bar: html`
      <${Seg}
        items=${[
          { value: "chart", label: texts.tabs.chart },
          { value: "series", label: texts.tabs.series },
        ]}
        value=${tab}
        onChange=${setTab}
        label=${texts.view}
      />
      <span class="hint">
        <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" /><path d="M8 7.5v4M8 5v.01" /></svg>
        <span>${texts.hint}</span>
      </span>
    `,
    body: html`<div class=${`result-area${busy ? " computing" : ""}`} aria-busy=${busy ? "true" : "false"}>
      <${CenterBody}
        run=${run}
        tab=${tab}
        shown=${state.shown}
        stressed=${runStressed}
        active=${active}
        chartSvg=${chartSvg}
        axes=${state.axes || NO_AXES}
        onAxis=${onAxis}
      />
    </div>`,
  };
  const right = {
    sub: best ? t(texts.results.sub, { name: fitName(best) }) : null,
    body: html`<div class=${`result-area${busy ? " computing" : ""}`}>
      <${ResultsPanel}
        run=${run}
        shown=${state.shown}
        fits=${visible}
        best=${bestKey}
        periods=${runPeriods}
        stressed=${runStressed}
        ticked=${ticked}
        onTick=${onTick}
        active=${active}
        onActive=${onActive}
        spec=${spec}
        reference=${referenceState}
      />
    </div>`,
  };
  const sources = mergeLines(lines, run ? linesOf(run.envelope) : undefined);
  return html`<${ViewLayout} left=${left} center=${center} right=${right} sources=${sources} />`;
}
