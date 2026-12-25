// Lists of a generated form: an `array` of numbers is a series pasted from a
// spreadsheet or text, or read from a CSV file in the browser, with the count, the range
// and the catalog's bounds of each value; the catalog's `dates` are a series of dates; any
// other `array` of strings is a row of chips. A series of a form with `dates` takes its
// file through the form (`source`: forms/station.js): a column of the file, the dates
// beside it.

import { isTime, namesTime } from "../column-times.js";
import { reading, statedUnit } from "../column-units.js";
import { auto, inputText, parseNumber, plural, thousandsCell } from "../format.js";
import { html, useRef, useState } from "../html.js";
import { t } from "../labels/common.js";
import { formTexts } from "../labels/options.js";
import { unitLabel } from "../labels/units.js";
import { dateTokens, parseSeries } from "../forms/model.js";
import { csvRecords } from "../series-file.js";
import { describedBy, FieldLabel, FieldNotes } from "./field.js";

/**
 * Read a delimited text file: the delimiter from the first line (semicolon, tab or
 * comma), cells quoted or not, a header when the first row is neither all numbers nor has
 * a time.
 *
 * @param {string} text the file's text
 * @returns {{header: string[]|null, rows: string[][]}} the header and the data rows
 */
export function readTable(text) {
  const body = String(text || "").replace(/^\ufeff/, "").trimStart();
  const first = body.split(/\r?\n/, 1)[0];
  const delimiter = first.includes(";") ? ";" : first.includes("\t") ? "\t" : ",";
  const rows = csvRecords(body, delimiter)
    .map((row) => row.map((cell) => cell.trim()))
    .filter((row) => row.some(Boolean));
  if (!rows.length) return { header: null, rows: [] };
  const isNumber = (cell) => {
    const value = parseNumber(cell);
    return value !== null && !Number.isNaN(value);
  };
  const header = rows[0].every(isNumber) || rows[0].some(isTime) ? null : rows[0];
  return { header, rows: header ? rows.slice(1) : rows };
}

/** A cell without a value (Hydrolog's own words for one). */
const MISSING = /^(nan|na|n\/a|null|none)?$/i;

/**
 * The columns of a table that hold numbers, and no other text. One with a number missing
 * is among them, or its neighbour (the times of the rows) would be taken in its place
 * without a word; columnConversion refuses it.
 *
 * @param {{header: string[]|null, rows: string[][]}} table a table of readTable
 * @returns {Array<{index: number, name: string}>} the columns
 */
function numericColumns(table) {
  const width = Math.max(0, ...table.rows.map((row) => row.length));
  const columns = [];
  for (let index = 0; index < width; index += 1) {
    const cells = table.rows.map((row) => row[index] ?? "").filter((cell) => !MISSING.test(cell));
    if (cells.length && cells.every((cell) => !Number.isNaN(parseNumber(cell)))) {
      const name = table.header && table.header[index] ? table.header[index] : t(formTexts.columnN, { n: index + 1 });
      columns.push({ index, name });
    }
  }
  return columns;
}

/**
 * How the numbers of a column of a table are taken in a unit (column-units.js).
 *
 * @param {{header: string[]|null}} table a table of readTable
 * @param {number} index the column
 * @param {string|null} unit the unit of the option
 * @returns {{convert: (value: number) => number, note: string|null}} the conversion, and
 *   what the page says of it: the column converted, or a unit it does not know
 * @throws {Error} when the unit the column declares does not convert, or the mark of a
 *   number may part its thousands
 */
export function columnConversion(table, index, unit) {
  const name = (table.header && table.header[index]) || "";
  const parted = thousandsCell(table.rows.map((row) => row[index]));
  if (parted >= 0) {
    const column = name || t(formTexts.columnN, { n: index + 1 });
    throw new Error(t(formTexts.thousands, { column, row: parted + 1, value: table.rows[parted][index] }));
  }
  const names = table.header || [];
  const declared = statedUnit(names, (other) => table.rows.map((row) => row[names.indexOf(other)]), name, unit);
  const read = reading(declared, unit, name);
  if (!read) throw new Error(t(formTexts.unitMismatch, { column: name, unit: declared, expected: unitLabel(unit) }));
  return { convert: read.convert, note: unitNote(name, declared, unit, read) };
}

/**
 * What a form says of the unit of a column it took.
 *
 * @param {string} column the column's name
 * @param {string|null} declared the unit it declares
 * @param {string|null} unit the unit of the option
 * @param {{changed: boolean, unread: boolean}} read how it was taken (column-units.js reading)
 * @returns {string|null} the note, null when the numbers are the file's
 */
export function unitNote(column, declared, unit, read) {
  if (read.changed) return t(formTexts.unitConverted, { column, unit: unitLabel(unit) });
  return read.unread ? t(formTexts.unitNotRead, { column, declared, unit: unitLabel(unit) }) : null;
}

/**
 * A column of a table as the text of a series field ("0,2954; 0,8376; …").
 *
 * @param {{header: string[]|null, rows: string[][]}} table a table of readTable
 * @param {number} index the column
 * @param {string|null} unit the unit of the option
 * @returns {{text: string, note: string|null}} the series text, and what the page says of
 *   the column's unit
 * @throws {Error} when the column cannot be taken (columnConversion) or misses a number
 */
function columnText(table, index, unit) {
  const { convert, note } = columnConversion(table, index, unit);
  const missing = table.rows.findIndex((row) => MISSING.test(row[index] ?? ""));
  if (missing >= 0) {
    const column = (table.header && table.header[index]) || t(formTexts.columnN, { n: index + 1 });
    throw new Error(t(formTexts.missingCell, { column, row: missing + 1 }));
  }
  return { text: table.rows.map((row) => inputText(convert(parseNumber(row[index])))).join("; "), note };
}

/**
 * The catalog's bounds of each value of a series, in words.
 *
 * @param {object} field a field of fieldModel
 * @returns {string|null} e.g. „każda ≥ 0”
 */
function eachBound(field) {
  const min = field.min === null ? null : inputText(field.min);
  const max = field.max === null ? null : inputText(field.max);
  const above = field.exclusiveMinimum === null ? null : inputText(field.exclusiveMinimum);
  const below = field.exclusiveMaximum === null ? null : inputText(field.exclusiveMaximum);
  if (min !== null && max !== null) return t(formTexts.eachBetween, { min, max });
  if (above !== null && max !== null) return t(formTexts.eachAboveMax, { min: above, max });
  if (min !== null && below !== null) return t(formTexts.eachMinBelow, { min, max: below });
  if (above !== null && below !== null) return t(formTexts.eachAboveBelow, { min: above, max: below });
  if (above !== null) return t(formTexts.eachAbove, { min: above });
  if (min !== null) return t(formTexts.eachMin, { min });
  if (max !== null) return t(formTexts.eachMax, { max });
  if (below !== null) return t(formTexts.eachBelow, { max: below });
  return null;
}

/**
 * A series of numbers. Without `source` a CSV file's column of numbers fills it; with it the
 * form reads the file (a station's series, forms/station.js) and the field chooses one of
 * the file's columns.
 *
 * @param {{field: object, id: string, value?: string, error?: string, required: boolean,
 *   disabled?: boolean, onInput: (text: string) => void, source?: {columns: string[],
 *   column: string, note: string|null, read: (file: File) => Promise<void>, choose:
 *   (column: string) => void}|null, fileNote?: (table: object, index: number) =>
 *   string|null}} props the field, the control's id, the series as text,
 *   the message of a check, whether a value is required now, the change handler (given the
 *   table of readTable and the column too when a file filled the field), and the
 *   form's file: the columns a series can take, the one this field takes ("" none), what
 *   the form says of the file, and what reads a file and takes a column for this field;
 *   and what the host says of a file without `source`, or throws to refuse it
 * @returns {object} the field
 */
export function SeriesField({ field, id, value, error, required, disabled, onInput, source = null, fileNote = null }) {
  const fileInput = useRef(null);
  const [table, setTable] = useState(null);
  const [column, setColumn] = useState(null);
  const [problem, setProblem] = useState(null);
  const [note, setNote] = useState(null);
  const parsed = parseSeries(value);
  const count = parsed.bad ? null : parsed.values.length;
  const bound = eachBound(field);
  const summary = [];
  if (count) {
    let low = Infinity;
    let high = -Infinity;
    for (const item of parsed.values) {
      if (item < low) low = item;
      if (item > high) high = item;
    }
    summary.push(plural(count, formTexts.seriesForms));
    summary.push(t(formTexts.seriesRange, { min: auto(low), max: auto(high) }));
  }
  if (bound) summary.push(bound);

  // The column of the file as the field's text, with what was done to its unit
  const take = (from, index) => {
    setNote(null);
    const taken = columnText(from, index, field.unit);
    const said = fileNote ? fileNote(from, index) : null;
    setProblem(null);
    setNote([taken.note, said].filter(Boolean).join(" · ") || null);
    onInput(taken.text, from, index);
  };
  const onFile = async (event) => {
    const file = event.currentTarget.files && event.currentTarget.files[0];
    event.currentTarget.value = "";
    if (!file) return;
    try {
      if (source) {
        await source.read(file);
        setProblem(null);
        return;
      }
      const read = readTable(await file.text());
      const columns = numericColumns(read);
      if (!columns.length) {
        setProblem(formTexts.noNumbers);
        return;
      }
      // the last column that is the time of the rows for a time, and that is not for a value
      const inTime = field.unit === "min";
      const own = columns.filter(({ index }) => read.header && namesTime(read.header[index] || "") === inTime);
      const chosen = (own.length ? own : columns).at(-1).index;
      setProblem(null);
      setTable(columns.length > 1 ? read : null);
      setColumn(chosen);
      take(read, chosen);
    } catch (failure) {
      setProblem(t(formTexts.readFailed, { message: failure.message }));
    }
  };
  const onSourceColumn = (event) => {
    try {
      source.choose(event.currentTarget.value);
      setProblem(null);
    } catch (failure) {
      setProblem(t(formTexts.readFailed, { message: failure.message }));
    }
  };

  return html`
    <div class=${`opt opt-series${error ? " invalid" : ""}`} data-option=${field.name}>
      <${FieldLabel} field=${field} id=${id} required=${required} />
      <textarea
        id=${id}
        rows="3"
        spellcheck=${false}
        disabled=${disabled}
        value=${value ?? ""}
        aria-invalid=${error ? "true" : "false"}
        aria-required=${required ? "true" : "false"}
        aria-describedby=${describedBy(field, id, error)}
        onInput=${(event) => onInput(event.currentTarget.value)}
      ></textarea>
      <div class="series-tools">
        <button class="btn sm" type="button" disabled=${disabled} onClick=${() => fileInput.current.click()}>
          ${formTexts.fromCsv}
        </button>
        <input
          ref=${fileInput}
          type="file"
          accept=${source ? ".csv,.json,.txt,text/csv,application/json,text/plain" : ".csv,.txt,.tsv,text/csv,text/plain"}
          hidden
          onChange=${onFile}
        />
        ${source && source.columns.length
          ? html`<select class="sel-sm" aria-label=${formTexts.column} value=${source.column} disabled=${disabled} onChange=${onSourceColumn}>
              <option value="">${formTexts.noColumn}</option>
              ${source.columns.map((name) => html`<option value=${name}>${name}</option>`)}
            </select>`
          : null}
        ${table && !source
          ? html`<select
              class="sel-sm"
              aria-label=${formTexts.column}
              value=${String(column)}
              onChange=${(event) => {
                const index = Number(event.currentTarget.value);
                setColumn(index);
                try {
                  take(table, index);
                } catch (failure) {
                  setProblem(t(formTexts.readFailed, { message: failure.message }));
                }
              }}
            >
              ${numericColumns(table).map((item) => html`<option value=${String(item.index)}>${item.name}</option>`)}
            </select>`
          : null}
        <span class="series-sum">${summary.join(" · ")}</span>
      </div>
      ${problem ? html`<span class="err" role="alert">${problem}</span>` : null}
      ${note && !source ? html`<span class="file-state" role="status">${note}</span>` : null}
      ${source && source.column && source.note ? html`<span class="file-state" role="status">${source.note}</span>` : null}
      <${FieldNotes} field=${field} id=${id} error=${error} />
    </div>
  `;
}

/**
 * A series of dates (the catalog's `dates`): ISO dates typed or pasted, separated by new
 * lines, semicolons, commas or spaces, with their count and range; a form with a station's
 * file fills it from the file's date column.
 *
 * @param {{field: object, id: string, value?: string|string[], error?: string, required:
 *   boolean, disabled?: boolean, onInput: (text: string) => void}} props the field, the
 *   control's id, the dates as text (a list kept by an earlier form too), the message of a
 *   check, whether a value is required now, and the change handler
 * @returns {object} the field
 */
export function DatesField({ field, id, value, error, required, disabled, onInput }) {
  const dates = dateTokens(value);
  const text = Array.isArray(value) ? value.join("; ") : (value ?? "");
  const summary = dates.length
    ? [plural(dates.length, formTexts.dateForms), t(formTexts.seriesRange, { min: dates[0], max: dates[dates.length - 1] })]
    : [];
  return html`
    <div class=${`opt opt-series${error ? " invalid" : ""}`} data-option=${field.name}>
      <${FieldLabel} field=${field} id=${id} required=${required} />
      <textarea
        id=${id}
        rows="3"
        spellcheck=${false}
        disabled=${disabled}
        value=${text}
        aria-invalid=${error ? "true" : "false"}
        aria-required=${required ? "true" : "false"}
        aria-describedby=${describedBy(field, id, error)}
        onInput=${(event) => onInput(event.currentTarget.value)}
      ></textarea>
      ${summary.length ? html`<div class="series-tools"><span class="series-sum">${summary.join(" · ")}</span></div>` : null}
      <${FieldNotes} field=${field} id=${id} error=${error} />
    </div>
  `;
}

/**
 * A list of texts as chips: Enter or a comma adds the typed text, × removes a chip. The
 * lines of `attribution` hold commas: there only Enter adds a line.
 *
 * @param {{field: object, id: string, value?: string[], error?: string, required: boolean,
 *   disabled?: boolean, onInput: (items: string[]) => void}} props the field, the control's
 *   id, the texts, the message of a check, whether a value is required now, and the change
 *   handler
 * @returns {object} the field
 */
export function ChipsField({ field, id, value, error, required, disabled, onInput }) {
  const items = Array.isArray(value) ? value : [];
  const [draft, setDraft] = useState("");
  const whole = field.name === "attribution";
  const add = (text) => {
    const words = String(text)
      .split(whole ? /\r?\n/ : /,|\r?\n/)
      .map((word) => word.trim())
      .filter(Boolean);
    if (words.length) onInput([...items, ...words.filter((word) => !items.includes(word))]);
    setDraft("");
  };
  const onKeyDown = (event) => {
    if (event.key === "Enter" || (event.key === "," && !whole)) {
      event.preventDefault();
      add(draft);
    } else if (event.key === "Backspace" && draft === "" && items.length) {
      onInput(items.slice(0, -1));
    }
  };
  return html`
    <div class=${`opt opt-chips${error ? " invalid" : ""}`} data-option=${field.name}>
      <${FieldLabel} field=${field} id=${id} required=${required} />
      <div class="chips edit">
        ${items.map(
          (item) => html`<span class="chip on">${item}<button
              type="button"
              class="chip-x"
              disabled=${disabled}
              aria-label=${t(formTexts.chipRemove, { value: item })}
              onClick=${() => onInput(items.filter((other) => other !== item))}
            >×</button></span>`,
        )}
      </div>
      <input
        id=${id}
        type="text"
        autocomplete="off"
        spellcheck=${false}
        disabled=${disabled}
        value=${draft}
        placeholder=${formTexts.chipsAdd}
        aria-invalid=${error ? "true" : "false"}
        aria-describedby=${describedBy(field, id, error)}
        onInput=${(event) => setDraft(event.currentTarget.value)}
        onKeyDown=${onKeyDown}
        onBlur=${() => draft.trim() && add(draft)}
      />
      <${FieldNotes} field=${field} id=${id} error=${error} extra=${formTexts.chipsHint} />
    </div>
  `;
}
