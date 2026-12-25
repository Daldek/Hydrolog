// A person's series file read in the browser exactly as Hydrolog reads `input_file`
// (hydrolog.catalog.inputs: read_table and _series_from_table, then the operations'
// drop_missing), so a run can send what Hydrolog would have read: `values`, `dates` (or
// `years`) and the file's own providers' lines as the option `attribution`. A file is UTF-8
// (a byte order mark dropped). A CSV has a header row; its delimiter is a comma or a
// semicolon, the one that splits the header line into more fields; cells may be quoted
// (Python's csv module: doubled quotes, line breaks inside quotes, spaces after a delimiter
// skipped), rows without content are skipped, names are trimmed, a duplicate name or a row
// with more filled cells than the header refused. A JSON document is a list of records, an
// object of equal-length columns, a list of numbers (the column `values`) or a station's
// series hydrolog-series/1, alone or in a hand-off nogat-handoff/1 (the columns `date` or
// `year` and its variable). The columns of the providers' lines (attribution.js
// LINE_COLUMNS: DEV-20.5's `attribution` and `terms_notice`, and Obserwator 3.0.x's
// `attribution_source` and `attribution_processed`) and the fields `attribution` and
// `terms_notice` of a JSON object or a hand-off are not data: they are the file's lines. A
// column is named exactly or, when only one matches, without its unit in brackets
// ("Q" finds "Q [m3/s]" and "Q (l/s)"); a number takes a decimal dot or comma; an empty cell, NaN, NA,
// N/A, null and none are missing values, which the page leaves out with their dates and
// years (the catalog's `values` holds numbers only), as Hydrolog leaves them out before an
// analysis; dates are ISO YYYY-MM-DD (a midnight time ignored) and years whole numbers, both
// strictly increasing. A problem is Polish (labels/series-file.js) and names the data row
// (counted from 1 after the header, as Hydrolog counts it).

import { isTime } from "./column-times.js";
import { bareName, statedUnit } from "./column-units.js";
import { LINE_COLUMNS } from "./attribution.js";
import { thousandsCell } from "./format.js";
import { t } from "./labels/common.js";
import { seriesFile as texts } from "./labels/series-file.js";

/** The schema of a station's series (ADR-0020). */
const SERIES_SCHEMA = "hydrolog-series/1";

/** The schema of Nogat's hand-off, read when its payload is a series (ADR-0068). */
const HANDOFF_SCHEMA = "nogat-handoff/1";

/** The column of the terms notice (DEV-20.5); the other columns of lines hold attribution lines. */
const TERMS_COLUMN = "terms_notice";

/** The columns of attribution lines in the order Hydrolog reads them: Obserwator 3.0.x's two, then DEV-20.5's. */
const ATTRIBUTION_COLUMNS = Object.freeze(["attribution_source", "attribution_processed", "attribution"]);

/** Python's whitespace (str.isspace), which its strip() removes. */
const SPACE = "\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const EDGES = new RegExp(`^[${SPACE}]+|[${SPACE}]+$`, "g");
const LEADING = new RegExp(`^[${SPACE}]+`);

/** Python's line boundaries of str.splitlines(). */
const LINE_BREAK = /\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/;

/** A number as Hydrolog reads it: a decimal dot or comma, an exponent. */
const NUMBER = /^[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?$/;

/** An ISO date, a midnight time part allowed. */
const DATE = /^([0-9]{4})-([0-9]{2})-([0-9]{2})(?:[T ]00:00(?::00(?:\.0+)?)?)?$/;

/** The cells Hydrolog reads as missing values (lower case). */
const MISSING = new Set(["", "nan", "na", "n/a", "null", "none"]);

/** The fields of a station's series by its step. */
const SERIES_FIELDS = Object.freeze({
  day: ["schema", "name", "variable", "unit", "step", "dates", "values"],
  year: ["schema", "name", "variable", "unit", "step", "statistic", "year_type", "years", "values"],
});

/** The choices of the fields of an annual series. */
const SERIES_CHOICES = Object.freeze({ statistic: ["max", "min"], year_type: ["hydrological", "calendar"] });

/** A series' variable: a letter, then letters, digits or _. */
const VARIABLE = /^[A-Za-z][A-Za-z0-9_]*$/;

/** The longest CSV cell Python's csv module reads (csv.field_size_limit()). */
const FIELD_LIMIT = 131072;

/** The most names listed in a message, as Hydrolog lists them. */
const MAX_LISTED = 20;

/** The longest value quoted in a message. */
const SHOWN_CHARS = 60;

/**
 * A problem of a series file: its Polish message, Hydrolog's reason
 * (`details.reason`) and the option it concerns.
 */
export class SeriesFileError extends Error {
  /**
   * @param {string} message the Polish message
   * @param {string} reason Hydrolog's reason, e.g. "bad_number"
   * @param {{option?: string|null, details?: object}} [where] the option the problem is in
   *   ("value_column", "date_column", "year_column"; null for the file) and its details
   *   (row, column, value…)
   */
  constructor(message, reason, { option = null, details = {} } = {}) {
    super(message);
    this.name = "SeriesFileError";
    this.reason = reason;
    this.option = option;
    this.details = details;
  }
}

/**
 * A text without Python's whitespace at its ends.
 *
 * @param {string} text the text
 * @returns {string} the text stripped
 */
function strip(text) {
  return text.replace(EDGES, "");
}

/**
 * The lines of a text as Python's str.splitlines() gives them.
 *
 * @param {string} text the text
 * @returns {string[]} the lines, without a last empty one
 */
function splitLines(text) {
  const lines = text.split(LINE_BREAK);
  if (lines.length && lines[lines.length - 1] === "") lines.pop();
  return lines;
}

/**
 * A list of names in a message: the first ones, and „...” after them.
 *
 * @param {readonly string[]} names the names
 * @returns {string} the list
 */
function listed(names) {
  const shown = names.slice(0, MAX_LISTED).join(", ");
  return names.length > MAX_LISTED ? `${shown}, ...` : shown;
}

/**
 * A value in a message: a text quoted, anything else as JSON, at most SHOWN_CHARS long.
 *
 * @param {unknown} value the value
 * @returns {string} the text
 */
function quoted(value) {
  const text = typeof value === "string" ? value : value === undefined ? "null" : JSON.stringify(value);
  const cut = text.length <= SHOWN_CHARS ? text : `${text.slice(0, SHOWN_CHARS - 1)}…`;
  return typeof value === "string" ? `„${cut}”` : cut;
}

/**
 * Whether a value is a JSON object (not an array, not null).
 *
 * @param {unknown} value the value
 * @returns {boolean} true for an object
 */
function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

/**
 * Read a file's bytes as UTF-8 text, refused when they are not UTF-8 (as Hydrolog refuses
 * them); a leading byte order mark is dropped.
 *
 * @param {Blob} file the file chosen by the person
 * @returns {Promise<string>} its text
 * @throws {SeriesFileError} when the bytes are not UTF-8 (reason "encoding")
 */
export async function readFileText(file) {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw new SeriesFileError(texts.encoding, "encoding");
  }
}

// --- CSV -------------------------------------------------------------------------------

const START_RECORD = 0;
const START_FIELD = 1;
const IN_FIELD = 2;
const IN_QUOTED_FIELD = 3;
const QUOTE_IN_QUOTED_FIELD = 4;
const EAT_CRNL = 5;

/** The end of a line for the reader (a value no character has). */
const EOL = null;

/**
 * The records of a CSV text as Python's csv.reader reads them (the dialect "excel" with
 * `skipinitialspace`, the text's lines split at \r, \n or \r\n with their ends kept, as
 * io.StringIO(text, newline="") gives them): a quoted cell may hold delimiters, doubled
 * quotes and line breaks; an empty line is an empty record.
 *
 * @param {string} text the text
 * @param {string} delimiter "," or ";"
 * @returns {string[][]} the records
 * @throws {SeriesFileError} when a cell is longer than Python's csv reads (FIELD_LIMIT)
 */
export function csvRecords(text, delimiter) {
  const records = [];
  let fields = [];
  let field = "";
  let state = START_RECORD;
  const save = () => {
    fields.push(field);
    field = "";
  };
  const add = (char) => {
    if (field.length >= FIELD_LIMIT) throw new SeriesFileError(t(texts.fieldLimit, { limit: FIELD_LIMIT }), "invalid_csv");
    field += char;
  };
  const lineEnd = (char) => char === "\n" || char === "\r" || char === EOL;
  const step = (char) => {
    switch (state) {
      case START_RECORD:
        if (char === EOL) return;
        if (char === "\n" || char === "\r") {
          state = EAT_CRNL;
          return;
        }
        state = START_FIELD;
      // falls through: a normal character starts a field
      case START_FIELD:
        if (lineEnd(char)) {
          save();
          state = char === EOL ? START_RECORD : EAT_CRNL;
        } else if (char === '"') state = IN_QUOTED_FIELD;
        else if (char === " ") {
          // spaces at the start of a field are skipped
        } else if (char === delimiter) save();
        else {
          add(char);
          state = IN_FIELD;
        }
        return;
      case IN_FIELD:
        if (lineEnd(char)) {
          save();
          state = char === EOL ? START_RECORD : EAT_CRNL;
        } else if (char === delimiter) {
          save();
          state = START_FIELD;
        } else add(char);
        return;
      case IN_QUOTED_FIELD:
        if (char === EOL) return;
        if (char === '"') state = QUOTE_IN_QUOTED_FIELD;
        else add(char);
        return;
      case QUOTE_IN_QUOTED_FIELD:
        if (char === '"') {
          add(char);
          state = IN_QUOTED_FIELD;
        } else if (char === delimiter) {
          save();
          state = START_FIELD;
        } else if (lineEnd(char)) {
          save();
          state = char === EOL ? START_RECORD : EAT_CRNL;
        } else {
          add(char);
          state = IN_FIELD;
        }
        return;
      default:
        // EAT_CRNL: the rest of a line end; a line split at \r, \n or \r\n has nothing after it
        if (char === EOL) state = START_RECORD;
    }
  };
  for (const [line] of text.matchAll(/[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$/g)) {
    for (const char of line) step(char);
    step(EOL);
    if (state === START_RECORD) {
      records.push(fields);
      fields = [];
    }
  }
  // The text ends inside a quoted cell: the cell and its record end there
  if (state !== START_RECORD) {
    save();
    records.push(fields);
  }
  return records;
}

/**
 * The delimiter of a CSV: a comma, or a semicolon when it splits the header line into more
 * fields.
 *
 * @param {string} header the first line with content
 * @returns {string} "," or ";"
 */
function detectDelimiter(header) {
  let best = ",";
  let bestCount = 1;
  for (const candidate of [",", ";"]) {
    const records = csvRecords(header, candidate);
    const count = records.length ? records[0].length : 0;
    if (count > bestCount) {
      best = candidate;
      bestCount = count;
    }
  }
  return best;
}

/**
 * The lines of cells of a column of lines: every non-blank line of each text cell, once.
 *
 * @param {readonly unknown[]} cells the cells
 * @returns {string[]} the lines, in their first order
 */
function cellLines(cells) {
  const lines = [];
  for (const cell of cells) {
    if (typeof cell !== "string") continue;
    for (const line of splitLines(cell)) {
      const text = strip(line);
      if (text && !lines.includes(text)) lines.push(text);
    }
  }
  return lines;
}

/**
 * A table of a CSV text.
 *
 * @param {string} text the text
 * @returns {object} the table (readSeriesFile)
 * @throws {SeriesFileError} an empty file, no header, duplicate names, a ragged row
 */
function tableFromCsv(text) {
  const lines = splitLines(text).filter((line) => strip(line));
  if (!lines.length) throw new SeriesFileError(texts.empty, "empty");
  const delimiter = detectDelimiter(lines[0]);
  const rows = csvRecords(text, delimiter).filter((row) => row.some((cell) => strip(cell)));
  if (!rows.length) throw new SeriesFileError(texts.empty, "empty");
  const header = rows[0].map(strip);
  const named = header.filter(Boolean);
  if (named.length && named.every((name) => NUMBER.test(name) || isTime(name))) {
    throw new SeriesFileError(texts.noHeader, "no_header", { details: { values: named } });
  }
  const duplicates = [...new Set(named.filter((name, index) => named.indexOf(name) !== index))].sort();
  if (duplicates.length) {
    throw new SeriesFileError(t(texts.duplicateColumns, { columns: duplicates.join(", ") }), "duplicate_column", { details: { columns: duplicates } });
  }
  const keep = header.map((name, index) => (name ? index : -1)).filter((index) => index >= 0);
  const data = new Map(keep.map((index) => [header[index], []]));
  rows.slice(1).forEach((row, at) => {
    if (row.length < header.length || row.slice(header.length).some((cell) => strip(cell))) {
      const details = { row: at + 1, cells: row.length, expected: header.length };
      throw new SeriesFileError(t(texts.raggedRow, details), "ragged_row", { details });
    }
    for (const index of keep) data.get(header[index]).push(strip(row[index]));
  });
  const cited = new Map();
  for (const name of LINE_COLUMNS) {
    if (data.has(name)) {
      cited.set(name, data.get(name));
      data.delete(name);
    }
  }
  return {
    columns: keep.map((index) => header[index]).filter((name) => !cited.has(name)),
    data,
    lines: {
      attribution: cellLines(ATTRIBUTION_COLUMNS.flatMap((name) => cited.get(name) || [])),
      terms_notice: cellLines(cited.get(TERMS_COLUMN) || []),
    },
    series: null,
  };
}

// --- JSON ------------------------------------------------------------------------------

/**
 * The lines of a JSON object: its lists `attribution` and `terms_notice`.
 *
 * @param {object} doc the object
 * @returns {{attribution: string[], terms_notice: string[]}} the lines
 */
function documentLines(doc) {
  const list = (value) => (Array.isArray(value) ? value : []);
  return { attribution: cellLines(list(doc.attribution)), terms_notice: cellLines(list(doc.terms_notice)) };
}

/**
 * The series a document is or carries: itself as hydrolog-series/1, the payload of a
 * hand-off; null for another document.
 *
 * @param {object} doc the document
 * @returns {unknown} the series, null for none
 * @throws {SeriesFileError} a hand-off that carries no series
 */
function seriesPayload(doc) {
  if (doc.schema === SERIES_SCHEMA) return doc;
  if (doc.schema !== HANDOFF_SCHEMA) return null;
  const carried = isObject(doc.payload) ? doc.payload.schema : null;
  if (carried !== SERIES_SCHEMA) {
    const shown = carried ? (typeof carried === "string" ? carried : JSON.stringify(carried)) : texts.noSchema;
    throw new SeriesFileError(t(texts.handoffPayload, { carried: shown }), "handoff_payload", { details: { value: carried ?? null } });
  }
  return doc.payload;
}

/**
 * A text field of a series, refused when it is anything else.
 *
 * @param {object} payload the series
 * @param {string} name the field
 * @returns {string} the text
 * @throws {SeriesFileError} when it is not a text (an empty name too) or not a variable
 */
function seriesField(payload, name) {
  const value = payload[name];
  if (typeof value !== "string" || (name === "name" && !value)) {
    const message = name === "name" ? texts.series.name : t(texts.series.text, { field: name });
    throw new SeriesFileError(message, "type", { details: { field: name } });
  }
  if (name === "variable" && !VARIABLE.test(value)) {
    throw new SeriesFileError(t(texts.series.variable, { value: quoted(value) }), "invalid_value", { details: { field: name, value } });
  }
  return value;
}

/**
 * A non-empty list field of a series whose items are of a kind.
 *
 * @param {object} payload the series
 * @param {string} name the field
 * @param {(item: unknown) => boolean} kind whether an item is of the kind
 * @returns {unknown[]} the list
 * @throws {SeriesFileError} when it is not a non-empty list of the kind
 */
function seriesList(payload, name, kind) {
  const cells = payload[name];
  if (!Array.isArray(cells) || !cells.length) {
    throw new SeriesFileError(t(texts.series.list, { field: name }), "type", { details: { field: name } });
  }
  cells.forEach((cell, index) => {
    if (!kind(cell)) {
      throw new SeriesFileError(t(texts.series.item, { field: name, index, value: quoted(cell) }), "type", { details: { field: name, index } });
    }
  });
  return cells;
}

/**
 * A table of a station's series: the column `date` (step day) or `year` (step year) and
 * its variable, checked as its schema checks it, the lengths of its lists too.
 *
 * @param {unknown} payload the series
 * @param {{attribution: string[], terms_notice: string[]}} lines the lines of its document
 * @returns {object} the table (readSeriesFile)
 * @throws {SeriesFileError} a series its schema refuses
 */
function tableFromSeries(payload, lines) {
  if (!isObject(payload)) throw new SeriesFileError(texts.series.shape, "shape");
  const step = payload.step;
  if (typeof step !== "string" || !Object.hasOwn(SERIES_FIELDS, step)) {
    throw new SeriesFileError(t(texts.series.step, { value: quoted(step) }), "invalid_value", { details: { field: "step" } });
  }
  const allowed = SERIES_FIELDS[step];
  const unknown = Object.keys(payload).filter((name) => !allowed.includes(name));
  if (unknown.length) {
    throw new SeriesFileError(t(texts.series.unknown, { step, fields: listed(unknown) }), "unknown_field", { details: { fields: unknown } });
  }
  const missing = allowed.filter((name) => !Object.hasOwn(payload, name));
  if (missing.length) {
    throw new SeriesFileError(t(texts.series.missing, { step, fields: listed(missing) }), "missing_field", { details: { fields: missing } });
  }
  for (const name of ["name", "unit"]) seriesField(payload, name);
  const variable = seriesField(payload, "variable");
  for (const [name, choices] of Object.entries(SERIES_CHOICES)) {
    if (allowed.includes(name) && !choices.includes(payload[name])) {
      throw new SeriesFileError(t(texts.series.choice, { field: name, value: quoted(payload[name]), choices: choices.join(", ") }), "invalid_value", {
        details: { field: name },
      });
    }
  }
  const key = step === "day" ? "date" : "year";
  const keys = seriesList(payload, `${key}s`, step === "day" ? (cell) => typeof cell === "string" : Number.isInteger);
  const values = seriesList(payload, "values", (cell) => cell === null || typeof cell === "number");
  if (keys.length !== values.length) {
    throw new SeriesFileError(t(texts.series.lengths, { keys: keys.length, field: `${key}s`, values: values.length }), "length_mismatch", {
      details: { [`${key}s`]: keys.length, values: values.length },
    });
  }
  if (variable === key) {
    throw new SeriesFileError(t(texts.series.duplicate, { variable, key }), "duplicate_column", { details: { columns: [key] } });
  }
  return {
    columns: [key, variable],
    data: new Map([
      [key, [...keys]],
      [variable, [...values]],
    ]),
    lines,
    series: {
      value: variable,
      unit: payload.unit.trim() || null,
      date: step === "day" ? key : null,
      year: step === "year" ? key : null,
    },
  };
}

/**
 * A table of a JSON document.
 *
 * @param {unknown} doc the parsed document
 * @returns {object} the table (readSeriesFile)
 * @throws {SeriesFileError} a shape Hydrolog does not read
 */
function tableFromJson(doc) {
  if (Array.isArray(doc)) {
    if (!doc.length) throw new SeriesFileError(texts.emptyList, "empty");
    if (doc.every(isObject)) {
      const columns = [...new Set(doc.flatMap((item) => Object.keys(item)))];
      const data = new Map(columns.map((column) => [column, doc.map((item) => (Object.hasOwn(item, column) ? item[column] : null))]));
      return { columns, data, lines: { attribution: [], terms_notice: [] }, series: null };
    }
    if (doc.every((item) => item === null || typeof item === "number" || typeof item === "string")) {
      return { columns: ["values"], data: new Map([["values", [...doc]]]), lines: { attribution: [], terms_notice: [] }, series: null };
    }
    throw new SeriesFileError(texts.listShape, "shape");
  }
  let lines = { attribution: [], terms_notice: [] };
  let columns = null;
  if (isObject(doc)) {
    lines = documentLines(doc);
    const payload = seriesPayload(doc);
    if (payload !== null) return tableFromSeries(payload, lines);
    columns = Object.keys(doc).filter((name) => name !== "attribution" && name !== TERMS_COLUMN);
  }
  if (columns && columns.length && columns.every((name) => Array.isArray(doc[name]))) {
    if (new Set(columns.map((name) => doc[name].length)).size !== 1) throw new SeriesFileError(texts.raggedColumns, "ragged_columns");
    return { columns, data: new Map(columns.map((name) => [name, [...doc[name]]])), lines, series: null };
  }
  throw new SeriesFileError(texts.shape, "shape");
}

// --- the table -------------------------------------------------------------------------

/**
 * Whether a file is read as JSON: by its suffix (.json, .csv), else by its first character.
 *
 * @param {string} name the file's name
 * @param {string} text its text
 * @returns {boolean} true for JSON
 */
function isJson(name, text) {
  const base = String(name || "").split(/[\\/]/).pop();
  const dot = base.lastIndexOf(".");
  const suffix = dot > 0 && dot < base.length - 1 ? base.slice(dot).toLowerCase() : "";
  if (suffix === ".json") return true;
  if (suffix === ".csv") return false;
  const first = text.replace(LEADING, "")[0];
  return first === "[" || first === "{";
}

/**
 * Read a series file's text into its table, as Hydrolog's read_table reads it.
 *
 * @param {string} text the file's text (readFileText)
 * @param {{name?: string, json?: boolean}} [how] the file's name (its suffix chooses CSV or
 *   JSON) or `json` for a document read as JSON whatever its name (a hand-off)
 * @returns {{columns: string[], rows: number, cells: (column: string) => unknown[],
 *   lines: {attribution: string[], terms_notice: string[]},
 *   series: {value: string, unit: string|null, date: string|null, year:
 *   string|null}|null}} the data columns
 *   in file order (the columns of lines left out), the count of data rows, the cells of a
 *   column (texts of a CSV, JSON values of a JSON document), the file's own lines, and the
 *   columns of a station's series (null for another file)
 * @throws {SeriesFileError} when Hydrolog could not read the file
 */
export function readSeriesFile(text, { name = "", json = false } = {}) {
  const source = String(text);
  let table;
  if (json || isJson(name, source)) {
    let doc;
    try {
      doc = JSON.parse(source);
    } catch (error) {
      throw new SeriesFileError(t(texts.json, { message: error.message }), "invalid_json");
    }
    table = tableFromJson(doc);
  } else {
    table = tableFromCsv(source);
  }
  const { columns, data, lines, series } = table;
  const rows = columns.length ? data.get(columns[0]).length : 0;
  return { columns, rows, cells: (column) => data.get(column) || [], lines, series };
}

// --- columns and cells -------------------------------------------------------------------

/**
 * The unit the numbers of a column are in (Table.unit_for): that of a station's series, else
 * the one the column or the table states (column-units.js statedUnit).
 *
 * @param {{series: object|null, columns: string[], cells: (column: string) => unknown[]}}
 *   table the table
 * @param {string} column the column
 * @param {string|null} unit the unit the numbers are needed in
 * @returns {string|null} the unit, null when the file states none
 */
export function unitOf(table, column, unit) {
  if (table.series && column === table.series.value) return table.series.unit;
  return statedUnit(table.columns, table.cells, column, unit);
}

/**
 * The columns a name finds, as Hydrolog resolves it: the exact name, else every column
 * whose name, or name without its unit, is the name trimmed.
 *
 * @param {string} name the name (an option's value)
 * @param {readonly string[]} columns the file's columns
 * @returns {string[]} the columns, one when the name finds its column
 */
function matching(name, columns) {
  if (columns.includes(name)) return [name];
  const wanted = strip(name);
  return columns.filter((column) => column === wanted || bareName(column) === wanted);
}

/**
 * The column a name finds, as Hydrolog resolves it.
 *
 * @param {string} name the name (an option's value)
 * @param {readonly string[]} columns the file's columns
 * @returns {string|null} the column, null when none or several match
 */
export function resolveColumn(name, columns) {
  const found = name ? matching(name, columns) : [];
  return found.length === 1 ? found[0] : null;
}

/**
 * The name that finds a column: its name without the unit when that finds it alone, else
 * its full name.
 *
 * @param {string} column the column
 * @param {readonly string[]} columns the file's columns
 * @returns {string} the name, e.g. "Qmax" for "Qmax [m3/s]"
 */
export function columnOption(column, columns) {
  const short = bareName(column);
  return short && short !== column && resolveColumn(short, columns) === column ? short : column;
}

/**
 * The column an option names, as Hydrolog resolves it, or its problem.
 *
 * @param {{columns: string[]}} table the table
 * @param {string} name the option's value
 * @param {string} option the option ("value_column", "date_column", "year_column")
 * @returns {string} the column
 * @throws {SeriesFileError} when no column or several match
 */
function findColumn(table, name, option) {
  const matches = matching(name, table.columns);
  if (matches.length === 1) return matches[0];
  const details = { column: name, available: [...table.columns] };
  if (matches.length) {
    throw new SeriesFileError(t(texts.ambiguousColumn, { column: name, matches: listed(matches) }), "ambiguous_column", { option, details });
  }
  throw new SeriesFileError(t(texts.missingColumn, { column: name, available: listed(table.columns) }), "missing_column", { option, details });
}

/**
 * The number of a cell as Hydrolog reads it: NaN for a missing value, null for a cell that
 * is not a number.
 *
 * @param {unknown} cell a cell (a text of a CSV, a JSON value)
 * @returns {number|null} the number, NaN when missing, null when not a number
 */
export function cellNumber(cell) {
  if (cell === null || cell === undefined) return NaN;
  if (typeof cell === "number") return Number.isFinite(cell) ? cell : null;
  if (typeof cell !== "string") return null;
  const text = strip(cell);
  if (MISSING.has(text.toLowerCase())) return NaN;
  if (!NUMBER.test(text)) return null;
  const value = Number(text.replace(",", "."));
  return Number.isFinite(value) ? value : null;
}

/**
 * The ISO date of a cell as Hydrolog reads it: "YYYY-MM-DD" of a real day, a midnight time
 * part dropped.
 *
 * @param {unknown} cell a cell
 * @returns {string|null} the date, null when the cell is no date
 */
export function cellDate(cell) {
  if (typeof cell !== "string") return null;
  const text = strip(cell);
  const found = DATE.exec(text);
  if (!found) return null;
  const [year, month, day] = found.slice(1, 4).map(Number);
  const real = new Date(Date.UTC(2000, month - 1, day));
  real.setUTCFullYear(year);
  const valid = year >= 1 && month >= 1 && month <= 12 && real.getUTCMonth() === month - 1 && real.getUTCDate() === day;
  return valid ? text.slice(0, 10) : null;
}

/**
 * The whole number of a cell (a year), null when it is missing or not one.
 *
 * @param {unknown} cell a cell
 * @returns {number|null} the year
 */
function cellYear(cell) {
  const value = cellNumber(cell);
  return value !== null && Number.isInteger(value) ? value : null;
}

/**
 * The first row of labels (dates or years) that does not come after the one before it.
 *
 * @param {readonly (string|number)[]} labels the labels
 * @returns {number} its index, -1 when they increase strictly
 */
function firstNotAfter(labels) {
  for (let index = 1; index < labels.length; index += 1) if (!(labels[index] > labels[index - 1])) return index;
  return -1;
}

/**
 * The years of a column, as Hydrolog reads `year_column`: whole numbers, strictly
 * increasing.
 *
 * @param {object} table the table
 * @param {string} name the option's value
 * @returns {number[]} the years
 * @throws {SeriesFileError} a missing column, a cell that is no year, years not increasing
 */
function columnYears(table, name) {
  const column = findColumn(table, name, "year_column");
  const years = table.cells(column).map((cell, index) => {
    const year = cellYear(cell);
    if (year === null) {
      const details = { column, row: index + 1, value: cell };
      throw new SeriesFileError(t(texts.badYear, { ...details, value: quoted(cell) }), "bad_year", { option: "year_column", details });
    }
    return year;
  });
  const bad = firstNotAfter(years);
  if (bad >= 0) {
    const details = { row: bad + 1, value: years[bad], previous: years[bad - 1] };
    throw new SeriesFileError(t(texts.yearsNotIncreasing, details), "years_not_increasing", { option: "year_column", details });
  }
  return years;
}

/**
 * The series of a table as a run of Hydrolog reads it (load_series of `input_file` with its
 * column options, then drop_missing): the values of the value column, the dates of the date
 * column or the years of the year column, the missing values left out with their dates
 * and years. A station's series takes its own columns for those not given.
 *
 * @param {ReturnType<typeof readSeriesFile>} table the table
 * @param {{valueColumn?: string|null, dateColumn?: string|null, yearColumn?: string|null}}
 *   [columns] the options naming the columns (null or empty: not given)
 * @returns {{values: number[], dates: string[]|null, years: number[]|null, column: string,
 *   rows: number[], missing: {count: number, total: number, firstDate: string|null}}} the
 *   values (missing ones left out), their dates or years (null when not read), the value
 *   column, the data rows kept (from 0), and the missing values left out of the rows read
 * @throws {SeriesFileError} a column missing or ambiguous, a cell that is no number, date or
 *   year, dates or years not increasing, a file without data rows or values
 */
export function seriesOf(table, { valueColumn = null, dateColumn = null, yearColumn = null } = {}) {
  let value = valueColumn || null;
  let date = dateColumn || null;
  let year = yearColumn || null;
  if (table.series) {
    if (value === null) value = table.series.value;
    if (date === null && year === null) {
      date = table.series.date;
      year = table.series.year;
    }
  }
  if (value === null) {
    if (table.columns.length !== 1) {
      throw new SeriesFileError(t(texts.required, { available: listed(table.columns) }), "required", {
        option: "value_column",
        details: { available: [...table.columns] },
      });
    }
    value = table.columns[0];
  }
  const column = findColumn(table, value, "value_column");
  const cells = table.cells(column);
  const parted = thousandsCell(cells);
  if (parted >= 0) {
    const details = { column, row: parted + 1, value: strip(cells[parted]) };
    throw new SeriesFileError(t(texts.thousands, { ...details, value: quoted(details.value) }), "thousands_separator", { option: "value_column", details });
  }
  const numbers = cells.map((cell, index) => {
    const number = cellNumber(cell);
    if (number === null) {
      const details = { column, row: index + 1, value: cell };
      throw new SeriesFileError(t(texts.badNumber, { ...details, value: quoted(cell) }), "bad_number", { option: "value_column", details });
    }
    return number;
  });
  let dates = null;
  if (date !== null) {
    if (year !== null) throw new SeriesFileError(texts.conflict, "conflict", { option: "year_column" });
    const found = findColumn(table, date, "date_column");
    dates = table.cells(found).map((cell, index) => {
      const iso = cellDate(cell);
      if (iso === null) {
        const details = { column: found, row: index + 1, value: cell };
        throw new SeriesFileError(t(texts.badDate, { ...details, value: quoted(cell) }), "bad_date", { option: "date_column", details });
      }
      return iso;
    });
    const bad = firstNotAfter(dates);
    if (bad >= 0) {
      const details = { row: bad + 1, value: dates[bad], previous: dates[bad - 1] };
      throw new SeriesFileError(t(texts.datesNotIncreasing, details), "dates_not_increasing", { option: "date_column", details });
    }
  }
  const years = year === null ? null : columnYears(table, year);
  if (!numbers.length) throw new SeriesFileError(texts.noRows, "empty", { option: "value_column" });
  const kept = numbers.map((number, index) => (Number.isNaN(number) ? -1 : index)).filter((index) => index >= 0);
  const count = numbers.length - kept.length;
  if (!kept.length) {
    throw new SeriesFileError(t(texts.allMissing, { count }), "all_missing", { option: "value_column", details: { n_values: count, n_missing: count } });
  }
  const first = count ? numbers.findIndex(Number.isNaN) : -1;
  return {
    values: kept.map((index) => numbers[index]),
    dates: dates && kept.map((index) => dates[index]),
    years: years && kept.map((index) => years[index]),
    column,
    rows: kept,
    missing: { count, total: numbers.length, firstDate: dates && first >= 0 ? dates[first] : null },
  };
}

// --- guesses of the columns ---------------------------------------------------------------

/**
 * A guess of the value column: the last column of numbers (missing values allowed, at least
 * one number), the variable of a station's series.
 *
 * @param {ReturnType<typeof readSeriesFile>} table the table
 * @returns {string|null} the column
 */
export function guessValueColumn(table) {
  if (table.series) return table.series.value;
  const numeric = table.columns.filter((column) => {
    const numbers = table.cells(column).map(cellNumber);
    return numbers.some((number) => number !== null && !Number.isNaN(number)) && !numbers.includes(null);
  });
  return numeric.length ? numeric[numeric.length - 1] : null;
}

/**
 * A guess of the date column: the first column of ISO dates (empty cells aside), the date
 * column of a station's daily series; null for annual maxima.
 *
 * @param {ReturnType<typeof readSeriesFile>} table the table
 * @returns {string|null} the column
 */
export function guessDateColumn(table) {
  if (table.series) return table.series.date;
  return (
    table.columns.find((column) => {
      const cells = table.cells(column).filter((cell) => !(cell === null || cell === undefined || (typeof cell === "string" && !strip(cell))));
      return cells.length > 0 && cells.every((cell) => cellDate(cell) !== null);
    }) || null
  );
}

/**
 * The years of a column when every cell is a whole year from 1000 to 2999.
 *
 * @param {ReturnType<typeof readSeriesFile>} table the table
 * @param {string} column the column
 * @returns {number[]|null} the years in file order, null when a cell is no such year
 */
export function yearsOfColumn(table, column) {
  const years = table.cells(column).map(cellYear);
  return years.every((year) => year !== null && year >= 1000 && year <= 2999) ? years : null;
}

/**
 * The year column of a file of annual maxima (Hydrolog's `year_column`): the year column
 * of a station's annual series, else the first column other than the values whose cells
 * are whole years from 1000 to 2999, strictly increasing.
 *
 * @param {ReturnType<typeof readSeriesFile>} table the table
 * @param {string|null} valueColumn the value column (as resolved)
 * @returns {string|null} the column, null when the file has none
 */
export function yearColumn(table, valueColumn) {
  if (table.series) return table.series.year;
  return (
    table.columns.find((column) => {
      if (column === valueColumn) return false;
      const years = yearsOfColumn(table, column);
      return years !== null && firstNotAfter(years) < 0;
    }) || null
  );
}
