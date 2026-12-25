// Step 2 of a subcatchment, Hietogram, of „Hydrogram zlewni”, and the same step bound to a
// network in Sieć: the source of the rainfall among the host's `kinds`, then
// its fields. A design hyetograph takes the depth and the duration the person types and the
// shape that spreads them; Euler II takes the depth-duration curve of one probability, a
// row per duration, and its total is the curve's depth at the duration (a depth typed
// beside it is optional). A series
// gives its depths in steps of the time step. Sieć adds „Brak” (its network without a
// rainfall, which a network of given hydrographs needs) and, for a subcatchment, „Jak w
// sieci” (the network's rainfall in words, with a link to it). The time step is the step's
// own (Hydrogram zlewni), the network's shown read-only (a subcatchment in Sieć), or the
// host's field before the step (Sieć's network). Hydrogram zlewni shows it as its numbered
// step 2; Sieć's network as a part of its step 1, „Opad sieci”.

import { richText } from "../../controls/field.js";
import { SeriesField } from "../../controls/series-field.js";
import { inputText, num, parseNumber, plural, thousandsCell } from "../../format.js";
import { seriesTokens } from "../../forms/model.js";
import { DEFAULT_TIMESTEP_MIN } from "../../handoff/mapping.js";
import { html } from "../../html.js";
import { t } from "../../labels/common.js";
import { hydrograph as texts } from "../../labels/hydrograph.js";
import { rainInfo } from "../../labels/info/rain.js";
import { formTexts } from "../../labels/options.js";
import { rowsInTime } from "../../column-times.js";
import { InfoButton } from "../../ui/info-button.js";
import { registerInfo } from "../../ui/info.js";
import { Seg } from "../../ui/seg.js";
import { Row, Step, TextRows, durationText } from "./rows.js";
import { PEAK_DEFAULTS, SHAPES, numberOf, rainTotal, readCurve } from "./state.js";

registerInfo(rainInfo);

/**
 * The rainfall in words, as the step's summary shows it: „105 mm · 12 h” for a design
 * hyetograph, „własna seria · 7 kroków”, „brak opadu”, „jak w sieci”, or „brak danych”
 * before anything is given.
 *
 * @param {object} inputs the inputs of the rainfall
 * @returns {string} the words
 */
export function rainWords(inputs) {
  const source = inputs.rain_source;
  if (source === "series") {
    const steps = seriesTokens(inputs.values).length;
    return steps ? t(texts.rain.metaSeries, { steps: plural(steps, texts.rain.stepForms) }) : texts.empty;
  }
  if (source === "network") return texts.rain.metaNetwork;
  if (source !== "design") return texts.rain.metaNone;
  const total = rainTotal(inputs);
  if (total === null && numberOf(inputs.duration_min) === null) return texts.empty;
  return t(texts.rain.metaDesign, { total: total === null ? "–" : num(total, 1), duration: durationText(inputs.duration_min) });
}

/**
 * What a depth-duration curve covers, in words: „6 czasów trwania, od 5 min do 1 h”.
 *
 * @param {string} rows the curve as typed
 * @returns {string|null} the words, null without a curve that can be read
 */
function curveWords(rows) {
  const { curve } = readCurve(rows);
  if (!curve) return null;
  const words = texts.rain.euler;
  const durations = Object.keys(curve)
    .map(Number)
    .sort((a, b) => a - b);
  return t(words.curve, { count: plural(durations.length, words.durationForms), from: durationText(durations[0]), to: durationText(durations.at(-1)) });
}

/**
 * The shape of a design hyetograph and its parameters: Beta's α and β, the triangular's peak
 * position, and the depth-duration curve Euler II is built from.
 *
 * @param {object} props see RainStep, and `row` the step's number row
 * @returns {object} the fields
 */
function ShapeFields({ prefix, inputs, errors, set, infoValues, row }) {
  const shape = inputs.hyetograph_type;
  const peakDefault = Object.hasOwn(PEAK_DEFAULTS, shape) ? inputText(PEAK_DEFAULTS[shape]) : "";
  return html`
    <div class="field">
      <span class="label-row">
        <span class="label" id=${`${prefix}-shape-label`}>${texts.rain.shape}<span class="key">hyetograph_type</span></span>
        <${InfoButton} id=${`rain-${shape}`} values=${infoValues} />
      </span>
      <${Seg}
        items=${SHAPES.map((value) => ({ value, label: texts.rain.shapes[value] }))}
        value=${shape}
        onChange=${(value) => set({ hyetograph_type: value })}
        labelledBy=${`${prefix}-shape-label`}
        full=${true}
      />
    </div>
    ${shape === "beta"
      ? html`<div class="form">${row("alpha", { placeholder: "2" })}${row("beta", { placeholder: "5" })}</div>
          <p class="note">${texts.rain.betaNote}</p>`
      : null}
    ${Object.hasOwn(PEAK_DEFAULTS, shape)
      ? html`<div class="form">${row("peak_position", {
          placeholder: peakDefault,
          keyText: t(texts.keyDefault, { key: "peak_position", value: peakDefault }),
        })}</div>`
      : null}
    ${shape === "block" ? html`<p class="note">${texts.rain.blockNote}</p>` : null}
    ${shape === "euler_ii"
      ? html`
          <${TextRows}
            prefix=${prefix}
            name="depth_duration_mm"
            value=${inputs.depth_duration_mm}
            error=${errors.depth_duration_mm}
            placeholder=${texts.rain.euler.placeholder}
            aux=${curveWords(inputs.depth_duration_mm)}
            onInput=${(text) => set({ depth_duration_mm: text })}
          />
          <p class="note" data-euler="note">${texts.rain.euler.note}</p>
        `
      : null}
  `;
}

/**
 * The step of the rows of a file with depths, as Hydrolog reads it when it gets the file
 * (`hydrograph generate`): the median step of the rows, one that occurs in the file.
 *
 * @param {{header: string[]|null, rows: string[][]}} table a table of readTable
 * @param {number} depths the column of the depths
 * @returns {{column: string, step: number, steps: number[]}|null} the column of the times,
 *   the step and every step [min]; null when the file does not tell it
 * @throws {Error} when a row is earlier than the one before it
 */
function stepOfRows(table, depths) {
  const width = table.header ? table.header.length : (table.rows[0] || []).length;
  const names = Array.from({ length: width }, (_, index) => (table.header && table.header[index]) || t(formTexts.columnN, { n: index + 1 }));
  const cells = (name) => table.rows.map((row) => row[names.indexOf(name)] ?? "");
  const numbers = (name) => {
    const texts = cells(name);
    const values = texts.map(parseNumber);
    return thousandsCell(texts) >= 0 || values.some((value) => value === null || Number.isNaN(value)) ? null : values;
  };
  const found = rowsInTime(
    names.filter((_, index) => index !== depths),
    cells,
    numbers,
  );
  if (!found || table.rows.length < 2) return null;
  const { column, minutes } = found;
  const steps = minutes.slice(1).map((time, row) => time - minutes[row]);
  const back = steps.findIndex((step) => step < 0);
  if (back >= 0) throw new Error(t(texts.rain.fileBackwards, { row: back + 2, column }));
  const median = [...steps].sort((a, b) => a - b)[Math.floor((steps.length - 1) / 2)];
  const step = Number(median.toFixed(3));
  return step > 0 ? { column, step, steps } : null;
}

/**
 * Whether the rows of a file are all so far apart.
 *
 * @param {number[]} steps the steps of the rows [min]
 * @param {number} step the step [min]
 * @returns {boolean} false for a gap or another step
 */
function areApart(steps, step) {
  return steps.every((item) => Math.abs(item - step) <= 0.001 * (1 + step));
}

/**
 * The rainfall: the source among `kinds`, then its fields, the shape of a design storm and
 * the time step; a numbered step („2 Hietogram”) when given `number`, otherwise a part of the
 * host's step titled `title` („Opad sieci”).
 *
 * @param {{prefix: string, kinds: string[], inputs: object, errors: Object<string,
 *   string>, warnings: Object<string, string>, required: Object<string, object>, set:
 *   (patch: object) => void, timestep?:
 *   {own: true}|{network: string}|null, network?: {words: string, onOpen: () => void},
 *   origin?: object|null, infoValues: object, valuesField: object|null, number?: number,
 *   title: string}} props the host's prefix of ids; the sources offered, of "none"
 *   („Brak”), "network" („Jak w sieci”), "design" and "series"; the inputs and
 *   their errors and warnings by field; what the rainfall needs; the handler of a patch of
 *   the inputs; the time step:
 *   the step's own field, the network's shown, or none; with "network", the network's
 *   rainfall in words and how to open it; where the rainfall came from, shown first (a
 *   subcatchment of Sieć that came in a hand-off); the
 *   values the (i) explanations check; the field model of the series; and the frame
 * @returns {object} the step
 */
export function RainStep(props) {
  const { prefix, kinds, inputs, errors, warnings, required, set, timestep, network, origin, infoValues, valuesField, number, title } = props;
  const source = inputs.rain_source;
  const row = (name, extra = {}) => html`<${Row}
    prefix=${prefix}
    name=${name}
    value=${inputs[name]}
    error=${errors[name]}
    warning=${warnings[name]}
    onInput=${(text) => set({ [name]: text })}
    ...${extra}
  />`;
  let step = null;
  if (timestep && timestep.own) {
    step = row("timestep_min", {
      placeholder: "5",
      keyText: t(texts.keyDefault, { key: "timestep_min", value: "5" }),
      info: html`<${InfoButton} id="rain-timestep" values=${infoValues} />`,
    });
  } else if (timestep && typeof timestep.network === "string") {
    step = row("timestep_min", {
      value: timestep.network,
      onInput: () => {},
      readOnly: true,
      placeholder: "5",
      keyText: t(texts.rain.timestepNetwork, { key: "timestep_min" }),
      info: html`<${InfoButton} id="rain-timestep" values=${infoValues} />`,
    });
  }
  // The network's step is the one its subcatchments compute with; elsewhere a file sets it
  const fixed = timestep && typeof timestep.network === "string" ? (numberOf(timestep.network) ?? DEFAULT_TIMESTEP_MIN) : null;
  const fileNote = (table, index) => {
    const found = stepOfRows(table, index);
    if (!found) return t(texts.rain.fileStepUnknown, { step: inputText(fixed ?? numberOf(inputs.timestep_min) ?? DEFAULT_TIMESTEP_MIN) });
    const { column, step: own, steps } = found;
    if (fixed !== null) return areApart(steps, fixed) ? null : t(texts.rain.fileStepNetwork, { column, network: inputText(fixed) });
    return t(areApart(steps, own) ? texts.rain.fileStep : texts.rain.fileStepUneven, { column, step: inputText(own) });
  };
  const onDepths = (text, table, index) => {
    const found = table && fixed === null ? stepOfRows(table, index) : null;
    set(found ? { values: text, timestep_min: inputText(found.step) } : { values: text });
  };
  const body = html`
    ${origin || null}
    <div class="field">
      <span class="label-row">
        <span class="label" id=${`${prefix}-rain-source-label`}>${texts.rain.source}</span>
        <${InfoButton} id="rain-source" values=${infoValues} />
      </span>
      <${Seg}
        items=${kinds.map((value) => ({ value, label: texts.rain.sources[value] }))}
        value=${source}
        onChange=${(value) => set({ rain_source: value })}
        labelledBy=${`${prefix}-rain-source-label`}
        full=${true}
      />
    </div>
    ${source === "none" ? html`<p class="note" data-rain="none">${texts.rain.noneNote}</p>` : null}
    ${source === "network" && network
      ? html`<p class="note" data-rain="network">
          ${network.words} <button class="link-btn" type="button" data-goto="network-rain" onClick=${network.onOpen}>${texts.rain.networkOpen}</button>
        </p>`
      : null}
    ${source === "design"
      ? html`
          <div class="form">
            ${row("total_mm", inputs.hyetograph_type === "euler_ii" ? { placeholder: texts.rain.euler.total } : {})}${row("duration_min")}
          </div>
          <p class="note">${richText(texts.rain.designNote)}</p>
          <${ShapeFields} ...${props} row=${row} />
        `
      : null}
    ${source === "series"
      ? html`
          <p class="note">${richText(texts.rain.seriesNote)}</p>
          ${valuesField
            ? html`<${SeriesField}
                field=${valuesField}
                id=${`${prefix}-values`}
                value=${inputs.values}
                error=${errors.values}
                required=${Boolean(required.values)}
                onInput=${onDepths}
                fileNote=${fileNote}
              />`
            : null}
        `
      : null}
    ${step ? html`<div class="form">${step}</div>` : null}
  `;
  const meta = rainWords(inputs);
  if (number) return html`<${Step} id="rain" number=${number} title=${title} meta=${meta}>${body}<//>`;
  return html`
    <div class="rain-part" id=${`${prefix}-rain`} role="group" aria-labelledby=${`${prefix}-rain-title`} data-rain-part=${prefix}>
      <h4 class="sub-title" id=${`${prefix}-rain-title`}>${title}<span class="meta">${meta}</span></h4>
      ${body}
    </div>
  `;
}
