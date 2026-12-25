// The files a network of Sieć reads, read in the browser (nothing
// of the person's goes to the server or stays there): the rating table of a level pool
// (`rating_file`: the columns storage_m3, outflow_m3s and, when it has one, stage_m) and
// the inflows file of the subcatchments „Z pliku” (`inflows_file`: the times [min] in
// `time_column`, else `time_min`, and the discharges [m³/s] of each subcatchment in the
// column its `value_column` names, else its id). They are read as Hydrolog reads them
// (hydrolog.catalog.inputs: read_table, the CSV with `,` or `;` and a decimal comma or
// the JSON of records, columns or numbers; resolve_column, a name matching a column with
// its `[unit]` too; load_rating and table_hydrograph with the rules of check_rating and
// check_table), so a file Hydrolog refuses is refused here for the same reason, in Polish.
// The numbers of a column that declares its unit (column-units.js) are converted: the run sends
// them without it, so nothing after this module could.
// A run sends their tables inline: a node's `storage_m3`, `outflow_m3s` (and `stage_m`)
// instead of its `rating_file`, a subcatchment's `times_min` and `discharge_m3s` instead
// of its column (inlineDocument); the providers' lines of a file in use (its attribution
// columns or fields, DEV-20.5) go with the run, as Hydrolog cites them when it reads it.
// The section keeps each file's text by its name (state.js `files`), so a reload computes
// as before; a node names its rating file by the name, or a path whose last part it is.

import { isTime } from "../../column-times.js";
import { bareName, reading, statedUnit, unitsLike } from "../../column-units.js";
import { exact, inputText, plural, thousandsCell } from "../../format.js";
import { t } from "../../labels/common.js";
import { network as texts } from "../../labels/network.js";

/** A number of a cell as Hydrolog reads it (catalog/inputs.py `_NUMBER`). */
const NUMBER = /^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?$/;

/** The cells Hydrolog reads as a missing value (`_MISSING_TOKENS`, compared in lower case). */
const MISSING = new Set(["", "nan", "na", "n/a", "null", "none"]);

/** The columns of the attribution lines of a table (DEV-20.5; the first two of Obserwator 3.0.x or older). */
const ATTRIBUTION_COLUMNS = ["attribution_source", "attribution_processed", "attribution"];

/** The column of the terms notice of a table. */
const TERMS_COLUMN = "terms_notice";

/** The largest deviation of a step from the mean step of a regular table, relative to it. */
const STEP_TOLERANCE = 1e-6;

/** The longest cell a message shows, and the most names it lists. */
const SHOWN_CHARS = 60;
const MAX_LISTED = 20;

/** The documents Hydrolog reads as a station's series (ADR-0068). */
const SERIES_SCHEMA = "hydrolog-series/1";
const HANDOFF_SCHEMA = "nogat-handoff/1";

/** Python's whitespace (`str.isspace`), which its `strip` removes. */
const SPACE = "\\t-\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const STRIPPED = new RegExp(`^[${SPACE}]+|[${SPACE}]+$`, "g");
const LEADING = new RegExp(`^[${SPACE}]+`);

/** Python's line boundaries (`str.splitlines`). */
const LINE_BREAK = /\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/;

/** The states of Python's CSV reader (Modules/_csv.c) that its dialect here reaches. */
const START_RECORD = 0;
const START_FIELD = 1;
const IN_FIELD = 2;
const IN_QUOTED_FIELD = 3;
const QUOTE_IN_QUOTED_FIELD = 4;
const EAT_CRNL = 5;

/** The end of a line, as the CSV reader is told it. */
const EOL = null;

/**
 * A file the network cannot read: the reason in Polish, with Hydrolog's `details.reason`
 * of the same refusal and the row and column it names (1-based data rows, the column as
 * the file names it, or the name asked for when no column matches), as its details do.
 */
export class FileProblem extends Error {
  /**
   * @param {string} message the reason in Polish
   * @param {string} reason Hydrolog's reason
   * @param {{row?: number, column?: string}} [details] the row and the column
   */
  constructor(message, reason, details = {}) {
    super(message);
    this.reason = reason;
    this.details = details;
  }
}

/**
 * A problem of a file.
 *
 * @param {string} reason Hydrolog's reason
 * @param {string} text the template of the Polish message
 * @param {object} [values] its values; `row` and `column` are the problem's details too
 * @returns {FileProblem} the problem
 */
function problem(reason, text, values = {}) {
  const details = {};
  if (values.row !== undefined) details.row = values.row;
  if (values.column !== undefined) details.column = values.column;
  return new FileProblem(t(text, values), reason, details);
}

/**
 * A text without Python's whitespace around it.
 *
 * @param {string} text the text
 * @returns {string} the text stripped
 */
function strip(text) {
  return String(text).replace(STRIPPED, "");
}

/**
 * A cell as a message shows it: at most SHOWN_CHARS characters.
 *
 * @param {unknown} value the cell
 * @returns {string} the text
 */
function shown(value) {
  const text = String(value);
  return text.length <= SHOWN_CHARS ? text : `${text.slice(0, SHOWN_CHARS - 1)}…`;
}

/**
 * Names as a message lists them: the first MAX_LISTED.
 *
 * @param {string[]} names the names
 * @returns {string} "a, b, ...", "–" without any
 */
function listed(names) {
  if (!names.length) return "–";
  return names.slice(0, MAX_LISTED).join(", ") + (names.length > MAX_LISTED ? ", ..." : "");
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
 * The last part of a path: a node's `rating_file` names its file by it.
 *
 * @param {string} path a file name or a path ("tabele/zbiornik.csv")
 * @returns {string} "zbiornik.csv"
 */
export function baseName(path) {
  return String(path).split(/[\\/]/).pop();
}

/**
 * The file a node's value names among the files read: the same name, else the last part
 * of its path.
 *
 * @param {Object<string, string>} files the files read, their text by name
 * @param {string} name the node's value
 * @returns {string|null} the file's name, null when none was read
 */
export function fileOf(files, name) {
  if (typeof name !== "string" || !name.trim()) return null;
  if (Object.hasOwn(files, name)) return name;
  const base = baseName(name);
  return Object.hasOwn(files, base) ? base : null;
}

/**
 * Read a person's file as UTF-8 text, a leading BOM dropped, as Hydrolog reads its input
 * files.
 *
 * @param {Blob} file the file
 * @returns {Promise<string>} its text
 * @throws {FileProblem} when the file is not UTF-8
 */
export async function readText(file) {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw problem("encoding", texts.read.encoding);
  }
}

/**
 * The lines of a list of cells or of a document's field: every non-blank text line of its
 * strings, stripped (hydrolog._attribution `_split`).
 *
 * @param {unknown[]} cells the cells
 * @returns {string[]} the lines
 */
function splitLines(cells) {
  const lines = [];
  for (const cell of cells) {
    if (typeof cell !== "string") continue;
    for (const line of cell.split(LINE_BREAK)) if (strip(line)) lines.push(strip(line));
  }
  return [...new Set(lines)];
}

// --- reading a table: hydrolog.catalog.inputs.read_table ---------------------------------

/**
 * Whether a file is JSON: by its suffix (.json, .csv), else by its first character.
 *
 * @param {string} name the file's name
 * @param {string} text its text
 * @returns {boolean} true for JSON
 */
function isJson(name, text) {
  const base = baseName(name);
  const dot = base.lastIndexOf(".");
  const suffix = dot > 0 && dot < base.length - 1 ? base.slice(dot).toLowerCase() : "";
  if (suffix === ".json") return true;
  if (suffix === ".csv") return false;
  return ["[", "{"].includes(text.replace(LEADING, "").slice(0, 1));
}

/**
 * The lines of a text as Python's `io.StringIO(text, newline="")` gives them to the CSV
 * reader: each with its own end (\n, \r or \r\n).
 *
 * @param {string} text the text
 * @returns {string[]} the lines
 */
function readerLines(text) {
  const lines = [];
  let start = 0;
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (char !== "\n" && char !== "\r") continue;
    if (char === "\r" && text[index + 1] === "\n") index += 1;
    lines.push(text.slice(start, index + 1));
    start = index + 1;
  }
  if (start < text.length) lines.push(text.slice(start));
  return lines;
}

/**
 * The rows of a CSV text as Python's `csv.reader` reads them with Hydrolog's dialect: the
 * delimiter given, `"` quoting with `""` inside, spaces after a delimiter skipped, not
 * strict (a quote in an unquoted field is a character, the end of the text closes a
 * quoted field).
 *
 * @param {string} text the text
 * @param {string} delimiter "," or ";"
 * @returns {string[][]} the rows, an empty line an empty row
 */
function csvRows(text, delimiter) {
  const rows = [];
  let fields = [];
  let field = "";
  let state = START_RECORD;
  const save = () => {
    fields.push(field);
    field = "";
  };
  const end = (char) => char === EOL || char === "\n" || char === "\r";
  const step = (char) => {
    if (state === START_RECORD) {
      if (char === EOL) return;
      if (char === "\n" || char === "\r") {
        state = EAT_CRNL;
        return;
      }
      state = START_FIELD;
    }
    if (state === START_FIELD) {
      if (end(char)) {
        save();
        state = char === EOL ? START_RECORD : EAT_CRNL;
      } else if (char === '"') state = IN_QUOTED_FIELD;
      else if (char === " ") {
        // a space at the start of a field is skipped (skipinitialspace)
      } else if (char === delimiter) save();
      else {
        field += char;
        state = IN_FIELD;
      }
    } else if (state === IN_FIELD) {
      if (end(char)) {
        save();
        state = char === EOL ? START_RECORD : EAT_CRNL;
      } else if (char === delimiter) {
        save();
        state = START_FIELD;
      } else field += char;
    } else if (state === IN_QUOTED_FIELD) {
      if (char === EOL) return;
      if (char === '"') state = QUOTE_IN_QUOTED_FIELD;
      else field += char;
    } else if (state === QUOTE_IN_QUOTED_FIELD) {
      if (char === '"') {
        field += char;
        state = IN_QUOTED_FIELD;
      } else if (char === delimiter) {
        save();
        state = START_FIELD;
      } else if (end(char)) {
        save();
        state = char === EOL ? START_RECORD : EAT_CRNL;
      } else {
        field += char;
        state = IN_FIELD;
      }
    } else if (state === EAT_CRNL && char === EOL) {
      state = START_RECORD;
    }
  };
  for (const line of readerLines(text)) {
    for (const char of line) step(char);
    step(EOL);
    if (state === START_RECORD) {
      rows.push(fields);
      fields = [];
    }
  }
  if (state !== START_RECORD && (field.length > 0 || state === IN_QUOTED_FIELD)) {
    save();
    rows.push(fields);
  }
  return rows;
}

/**
 * The delimiter of a CSV file: ";" when it splits the header into more fields than ","
 * does, else "," (`_detect_delimiter`).
 *
 * @param {string} header the first non-blank line
 * @returns {string} the delimiter
 */
function delimiterOf(header) {
  let best = ",";
  let count = 1;
  for (const candidate of [",", ";"]) {
    const [row = []] = csvRows(header, candidate);
    if (row.length > count) {
      best = candidate;
      count = row.length;
    }
  }
  return best;
}

/**
 * A table of a CSV text (`_table_from_csv`): a header of unique names, rows of its width,
 * the cells stripped; blank rows and unnamed columns are left out, and the attribution
 * columns give the table's lines.
 *
 * @param {string} text the text
 * @returns {{columns: string[], data: Object<string, string[]>, lines: object}} the table
 * @throws {FileProblem} when Hydrolog would refuse the file
 */
function csvTable(text) {
  const first = text.split(LINE_BREAK).find((line) => strip(line));
  if (first === undefined) throw problem("empty", texts.read.empty);
  const rows = csvRows(text, delimiterOf(first)).filter((row) => row.some((cell) => strip(cell)));
  if (!rows.length) throw problem("empty", texts.read.empty);
  const header = rows[0].map(strip);
  const named = header.filter(Boolean);
  if (named.length && named.every((name) => NUMBER.test(name) || isTime(name))) throw problem("no_header", texts.read.noHeader);
  const duplicates = [...new Set(named.filter((name, index) => named.indexOf(name) !== index))].sort();
  if (duplicates.length) throw problem("duplicate_column", texts.read.duplicateColumns, { columns: duplicates.join(", ") });
  const keep = header.map((name, index) => (name ? index : -1)).filter((index) => index >= 0);
  const data = Object.fromEntries(keep.map((index) => [header[index], []]));
  rows.slice(1).forEach((row, at) => {
    if (row.length < header.length || row.slice(header.length).some((cell) => strip(cell))) {
      throw problem("ragged_row", texts.read.raggedRow, { row: at + 1, cells: plural(row.length, texts.read.cellForms), expected: plural(header.length, texts.read.columnForms) });
    }
    for (const index of keep) data[header[index]].push(strip(row[index]));
  });
  const cited = [...ATTRIBUTION_COLUMNS, TERMS_COLUMN].filter((name) => Object.hasOwn(data, name));
  const lines = {
    attribution: splitLines(ATTRIBUTION_COLUMNS.flatMap((name) => data[name] || [])),
    terms_notice: splitLines(data[TERMS_COLUMN] || []),
  };
  for (const name of cited) delete data[name];
  return { columns: keep.map((index) => header[index]).filter((name) => !cited.includes(name)), data, lines };
}

/**
 * The columns of a station's series (`_table_from_series`): its date or year and its
 * variable. A series is never a table of times or a rating table, so reading one ends in
 * the missing column, as in Hydrolog.
 *
 * @param {unknown} payload the series
 * @returns {{columns: string[], data: Object<string, unknown[]>}} the table
 */
function seriesTable(payload) {
  const series = isObject(payload) ? payload : {};
  const key = series.step === "year" ? "year" : "date";
  const variable = typeof series.variable === "string" && series.variable !== key ? series.variable : "values";
  const keys = Array.isArray(series[`${key}s`]) ? series[`${key}s`] : [];
  const values = Array.isArray(series.values) ? series.values : [];
  if (keys.length !== values.length) throw problem("length_mismatch", texts.read.raggedColumns);
  return { columns: [key, variable], data: { [key]: keys, [variable]: values } };
}

/**
 * A table of a JSON document (`_table_from_json`): a list of records (the union of their
 * keys), an object of equal-length columns (its `attribution` and `terms_notice` the
 * table's lines), a list of numbers (the column "values") or a station's series.
 *
 * @param {unknown} doc the document
 * @returns {{columns: string[], data: Object<string, unknown[]>, lines: object}} the table
 * @throws {FileProblem} when Hydrolog would refuse the file
 */
function jsonTable(doc) {
  const none = { attribution: [], terms_notice: [] };
  if (Array.isArray(doc)) {
    if (!doc.length) throw problem("empty", texts.read.emptyList);
    if (doc.every(isObject)) {
      const columns = [...new Set(doc.flatMap((item) => Object.keys(item)))];
      const data = Object.fromEntries(columns.map((column) => [column, doc.map((item) => (Object.hasOwn(item, column) ? item[column] : null))]));
      return { columns, data, lines: none };
    }
    if (doc.every((item) => item === null || typeof item === "number" || typeof item === "string")) {
      return { columns: ["values"], data: { values: [...doc] }, lines: none };
    }
    throw problem("shape", texts.read.shape);
  }
  if (!isObject(doc)) throw problem("shape", texts.read.shape);
  const lines = {
    attribution: splitLines(Array.isArray(doc.attribution) ? doc.attribution : []),
    terms_notice: splitLines(Array.isArray(doc.terms_notice) ? doc.terms_notice : []),
  };
  if (doc.schema === SERIES_SCHEMA) return { ...seriesTable(doc), lines };
  if (doc.schema === HANDOFF_SCHEMA) {
    const carried = isObject(doc.payload) ? doc.payload.schema : undefined;
    if (carried !== SERIES_SCHEMA) throw problem("handoff_payload", texts.read.handoffPayload, { carried: carried ? shown(carried) : "–" });
    return { ...seriesTable(doc.payload), lines };
  }
  const columns = Object.keys(doc).filter((key) => key !== "attribution" && key !== "terms_notice");
  if (!columns.length || !columns.every((key) => Array.isArray(doc[key]))) throw problem("shape", texts.read.shape);
  if (new Set(columns.map((key) => doc[key].length)).size !== 1) throw problem("ragged_columns", texts.read.raggedColumns);
  return { columns, data: Object.fromEntries(columns.map((key) => [key, [...doc[key]]])), lines };
}

/**
 * Read a file's text as Hydrolog's read_table reads a CSV or JSON file: JSON by the
 * suffix .json or a first `[` or `{` (not with .csv), else CSV.
 *
 * @param {string} text the file's text (readText)
 * @param {string} name the file's name
 * @returns {{columns: string[], data: Object<string, unknown[]>, lines: {attribution:
 *   string[], terms_notice: string[]}}} the columns in file order (the attribution ones
 *   left out), the cells by column (texts of a CSV, JSON values), and the providers' lines
 * @throws {FileProblem} when Hydrolog would refuse the file
 */
export function readTable(text, name) {
  const body = String(text).replace(/^\ufeff/, "");
  if (!isJson(name, body)) return csvTable(body);
  let doc;
  try {
    doc = JSON.parse(body);
  } catch (error) {
    throw problem("invalid_json", texts.read.invalidJson, { message: String((error && error.message) || error) });
  }
  return jsonTable(doc);
}

/**
 * The columns of a table a name matches: the same name, else every column whose name
 * without its unit in brackets is the name.
 *
 * @param {{columns: string[], data: object}} table the table
 * @param {string} name the name
 * @returns {string[]} the columns' names in the file
 */
function matchingColumns(table, name) {
  if (Object.hasOwn(table.data, name)) return [name];
  const wanted = strip(name);
  return table.columns.filter((column) => column === wanted || bareName(column) === wanted);
}

/**
 * A column of a table by its name: the same name, else the one column whose name without
 * its unit in brackets is the name (Table.resolve_column).
 *
 * @param {{columns: string[], data: object}} table the table
 * @param {string} name the name
 * @returns {string} the column's name in the file
 * @throws {FileProblem} when no column or several match
 */
export function resolveColumn(table, name) {
  const matches = matchingColumns(table, name);
  if (matches.length === 1) return matches[0];
  if (matches.length) throw problem("ambiguous_column", texts.read.ambiguousColumn, { column: name, columns: listed(matches) });
  throw problem("missing_column", texts.read.missingColumn, { column: name, columns: listed(table.columns) });
}

/**
 * The number of a cell (`_to_float`): NaN for a missing one (null, a blank cell, "nan",
 * "NA", "n/a", "null", "none"); a decimal comma is a dot.
 *
 * @param {unknown} cell the cell
 * @returns {number|null} the number, null when the cell is not one
 */
function cellNumber(cell) {
  if (cell === null || cell === undefined) return Number.NaN;
  if (typeof cell === "number") return Number.isFinite(cell) ? cell : null;
  if (typeof cell !== "string") return null;
  const text = strip(cell);
  if (MISSING.has(text.toLowerCase())) return Number.NaN;
  if (!NUMBER.test(text)) return null;
  const value = Number(text.replace(",", "."));
  return Number.isFinite(value) ? value : null;
}

/**
 * A column of a table as numbers (Table.numbers).
 *
 * @param {{data: object}} table the table
 * @param {string} column the column's name in the file
 * @returns {number[]} the numbers, NaN for a missing cell
 * @throws {FileProblem} when a cell is not a number, or its mark may part thousands
 */
function numbers(table, column) {
  const parted = thousandsCell(table.data[column]);
  if (parted >= 0) {
    throw problem("thousands_separator", texts.read.thousands, { row: parted + 1, column, value: strip(table.data[column][parted]) });
  }
  return table.data[column].map((cell, row) => {
    const value = cellNumber(cell);
    if (value === null) throw problem("bad_number", texts.read.badNumber, { row: row + 1, column, value: shown(cell) });
    return value;
  });
}

/**
 * A column of a table as numbers in a unit (Table.numbers_in): those of a column in
 * another unit of the same quantity are converted, one of another quantity is refused.
 *
 * @param {{columns: string[], data: object}} table the table
 * @param {string} column the column's name in the file
 * @param {string} unit the unit needed ("m3/s")
 * @param {string[]} notes where a remark that is no known unit is said, the numbers taken
 *   as they are
 * @returns {number[]} the numbers, NaN for a missing cell
 * @throws {FileProblem} when a cell is not a number, or the unit does not convert
 */
function numbersIn(table, column, unit, notes) {
  const values = numbers(table, column);
  const declared = statedUnit(table.columns, (name) => table.data[name], column, unit);
  const read = reading(declared, unit, column);
  if (!read) throw problem("unit_mismatch", texts.read.unitMismatch, { column, declared, unit, units: unitsLike(unit).join(", ") });
  if (read.unread) notes.push(t(texts.read.unitNotRead, { column, declared, unit }));
  return read.changed ? values.map(read.convert) : values;
}

/**
 * The index of the first item that is true.
 *
 * @param {number} length the count of items
 * @param {(index: number) => boolean} test the test
 * @returns {number} the index, -1 when none is
 */
function first(length, test) {
  for (let index = 0; index < length; index += 1) if (test(index)) return index;
  return -1;
}

/**
 * Read a rating table as Hydrolog's load_rating reads a `rating_file`: the columns
 * storage_m3 and outflow_m3s and, when the table has one, stage_m, checked by the rules of
 * check_rating (at least two rows, finite values, storage and outflow not negative, no
 * column decreasing, no row repeating the one before it), each column in its own unit.
 *
 * @param {{columns: string[], data: object}} table the table (readTable)
 * @param {string[]} [notes] where a unit of the storage or the stage that is not known is said
 * @returns {{storage_m3: number[], outflow_m3s: number[], stage_m?: number[]}} the table
 * @throws {FileProblem} when Hydrolog would refuse it
 */
export function ratingOf(table, notes = []) {
  const columns = { storage_m3: resolveColumn(table, "storage_m3"), outflow_m3s: resolveColumn(table, "outflow_m3s") };
  // a table without a stage column has none; one whose name matches several columns is refused
  if (matchingColumns(table, "stage_m").length) columns.stage_m = resolveColumn(table, "stage_m");
  const values = {
    storage_m3: numbersIn(table, columns.storage_m3, "m3", notes),
    outflow_m3s: numbersIn(table, columns.outflow_m3s, "m3/s", notes),
    ...(columns.stage_m ? { stage_m: numbersIn(table, columns.stage_m, "m", notes) } : {}),
  };
  const names = Object.keys(values);
  const rows = values.storage_m3.length;
  if (rows < 2) throw problem("too_short", texts.read.tooShortRating, { column: columns.storage_m3 });
  for (const name of names) {
    const at = first(rows, (index) => !Number.isFinite(values[name][index]));
    if (at >= 0) throw problem("not_finite", texts.read.notFinite, { row: at + 1, column: columns[name] });
  }
  for (const name of names.slice(0, 2)) {
    const at = first(rows, (index) => values[name][index] < 0);
    if (at >= 0) throw problem("negative", texts.read.negative, { row: at + 1, column: columns[name], value: inputText(values[name][at]) });
  }
  for (const name of names) {
    const at = first(rows - 1, (index) => values[name][index + 1] - values[name][index] < 0) + 1;
    if (at > 0) {
      throw problem("decreasing", texts.read.decreasing, {
        row: at + 1,
        above: at,
        column: columns[name],
        value: inputText(values[name][at]),
        previous: inputText(values[name][at - 1]),
      });
    }
  }
  const repeated = first(rows - 1, (index) => values.storage_m3[index + 1] === values.storage_m3[index] && values.outflow_m3s[index + 1] === values.outflow_m3s[index]) + 1;
  if (repeated > 0) throw problem("repeated_row", texts.read.repeatedRow, { row: repeated + 1, above: repeated, column: columns.outflow_m3s });
  return values;
}

/**
 * Read a hydrograph from two columns of a table as Hydrolog's table_hydrograph reads a
 * subcatchment's column of an `inflows_file`, checked by the rules of check_table (at
 * least two ordinates, finite values, times strictly increasing at a regular step,
 * discharges not negative). A time in another unit than the minute is converted too.
 *
 * @param {{columns: string[], data: object}} table the table (readTable)
 * @param {string} timeColumn the column of the times [min] ("" for time_min)
 * @param {string} valueColumn the column of the discharges [m³/s]
 * @param {string[]} [notes] where a unit of the times that is not known is said
 * @returns {{times_min: number[], discharge_m3s: number[]}} the hydrograph
 * @throws {FileProblem} when Hydrolog would refuse it
 */
export function hydrographOf(table, timeColumn, valueColumn, notes = []) {
  const timeName = resolveColumn(table, timeColumn || "time_min");
  const valueName = resolveColumn(table, valueColumn || "discharge_m3s");
  const times = numbersIn(table, timeName, "min", notes);
  const values = numbersIn(table, valueName, "m3/s", notes);
  const count = times.length;
  if (count < 2) throw problem("too_short", texts.read.tooShortHydrograph, { column: timeName });
  for (const [column, list] of [
    [timeName, times],
    [valueName, values],
  ]) {
    const at = first(count, (index) => !Number.isFinite(list[index]));
    if (at >= 0) throw problem("not_finite", texts.read.notFinite, { row: at + 1, column });
  }
  const steps = times.slice(1).map((time, index) => time - times[index]);
  const back = first(steps.length, (index) => steps[index] <= 0) + 1;
  if (back > 0) {
    throw problem("not_increasing", texts.read.notIncreasing, { row: back + 1, column: timeName, value: inputText(times[back]), previous: inputText(times[back - 1]) });
  }
  const mean = (times[count - 1] - times[0]) / (count - 1);
  const odd = first(steps.length, (index) => Math.abs(steps[index] - mean) > STEP_TOLERANCE * mean) + 1;
  if (odd > 0) {
    throw problem("irregular_step", texts.read.irregularStep, { row: odd + 1, column: timeName, found: exact(steps[odd - 1]), expected: exact(mean) });
  }
  const negative = first(count, (index) => values[index] < 0);
  if (negative >= 0) throw problem("negative", texts.read.negative, { row: negative + 1, column: valueName, value: inputText(values[negative]) });
  return { times_min: times, discharge_m3s: values };
}

// --- what the network reads -----------------------------------------------------------

/**
 * The files the network reads: the rating file of every level pool with its table in a
 * file, and the subcatchments that take their discharges from the inflows file.
 *
 * @param {{skeleton: object[], nodes: Object<string, object>}} state the section's state
 * @returns {{ratings: Array<{node: string, name: string}>, inflows: string[]}} the rating
 *   files by node (as the node names them), and the subcatchments „Z pliku”
 */
export function neededFiles(state) {
  const ratings = [];
  const inflows = [];
  for (const node of state.skeleton) {
    const values = state.nodes[node.id] || {};
    if (node.type === "subcatchment" && values["#variant"] === "file") inflows.push(node.id);
    if (node.type === "reservoir" || (node.type === "reach" && values["#method"] === "level-pool")) {
      const name = values["level-pool.rating_file"];
      if (values["level-pool.#table"] === 1 && typeof name === "string" && name.trim()) ratings.push({ node: node.id, name: name.trim() });
    }
  }
  return { ratings, inflows };
}

/**
 * Read every file the section keeps, once per text.
 *
 * @param {Object<string, string>} files the texts by name
 * @returns {Map<string, {table: object|null, problem: string|null}>} each file's table, or
 *   why it cannot be read
 */
export function readFiles(files) {
  const read = new Map();
  for (const [name, text] of Object.entries(files || {})) {
    try {
      read.set(name, { table: readTable(text, name), problem: null });
    } catch (error) {
      if (!(error instanceof FileProblem)) throw error;
      read.set(name, { table: null, problem: error.message });
    }
  }
  return read;
}

/**
 * The value of a reader of a table, or its problem.
 *
 * @param {() => object} reader what reads the value
 * @returns {{value: object|null, problem: string|null}} the value or the problem
 */
function attempt(reader) {
  try {
    return { value: reader(), problem: null };
  } catch (error) {
    if (!(error instanceof FileProblem)) throw error;
    return { value: null, problem: error.message };
  }
}

/**
 * What the network takes from the files read: each node's rating table, each
 * subcatchment's hydrograph from its column of the inflows file, the problems of the
 * files that are missing or that Hydrolog would refuse (in Polish: `problem` names its
 * node and file, for the lists; `reason` is the reader's own, for the file's field, null
 * for a file not read), the units it could not read (`notes`), and the providers' lines of
 * the files in use.
 *
 * @param {{skeleton: object[], nodes: object, files?: Object<string, string>,
 *   inflowsFile?: string, timeColumn?: string}} state the section's state
 * @param {Map<string, {table: object|null, problem: string|null}>} read the files read (readFiles)
 * @returns {{ratings: Array<{node: string, name: string, file: string|null, problem:
 *   string|null, reason: string|null, rating: object|null}>, inflows: {nodes: string[],
 *   file: string|null, problem: string|null, reason: string|null, columns: Object<string,
 *   {column: string, problem: string|null, reason: string|null, series: object|null}>},
 *   problems: string[], notes: string[], lines: {attribution: string[], terms_notice:
 *   string[]}}} the use
 *   of the files
 */
export function fileUse(state, read) {
  const files = isObject(state.files) ? state.files : {};
  const needed = neededFiles(state);
  const problems = [];
  const notes = new Set();
  const note = (name, told) => told.forEach((message) => notes.add(t(texts.files.fileProblem, { name, message })));
  const used = new Set();
  const ratings = needed.ratings.map(({ node, name }) => {
    const file = fileOf(files, name);
    const found = file === null ? null : read.get(file);
    const item = { node, name, file: found ? file : null, problem: null, reason: null, rating: null };
    if (!found) item.problem = t(texts.files.ratingMissing, { node, name });
    else {
      const told = [];
      const outcome = found.problem ? { value: null, problem: found.problem } : attempt(() => ratingOf(found.table, told));
      if (!outcome.problem) note(file, told);
      item.rating = outcome.value;
      item.reason = outcome.problem;
      if (outcome.problem) item.problem = t(texts.files.ratingBroken, { node, name: file, message: outcome.problem });
      else used.add(file);
    }
    if (item.problem) problems.push(item.problem);
    return item;
  });
  const chosen = typeof state.inflowsFile === "string" && Object.hasOwn(files, state.inflowsFile) ? state.inflowsFile : null;
  const inflows = { nodes: needed.inflows, file: chosen, problem: null, reason: null, columns: {} };
  if (needed.inflows.length) {
    const found = chosen === null ? null : read.get(chosen);
    if (!found) inflows.problem = texts.files.inflowsMissing;
    else if (found.problem) {
      inflows.reason = found.problem;
      inflows.problem = t(texts.files.inflowsBroken, { name: chosen, message: found.problem });
    }
    if (inflows.problem) problems.push(inflows.problem);
    const timeColumn = strip(state.timeColumn || "");
    for (const id of needed.inflows) {
      const values = state.nodes[id] || {};
      const column = strip(values.value_column ?? "") || id;
      const item = { column, problem: null, reason: null, series: null };
      if (found && found.table) {
        const told = [];
        const outcome = attempt(() => hydrographOf(found.table, timeColumn, column, told));
        if (!outcome.problem) note(chosen, told);
        item.series = outcome.value;
        item.reason = outcome.problem;
        if (outcome.problem) {
          item.problem = t(texts.files.columnBroken, { node: id, name: chosen, message: outcome.problem });
          problems.push(item.problem);
        }
      }
      inflows.columns[id] = item;
    }
    if (found && found.table) used.add(chosen);
  }
  const sets = [...used].map((name) => read.get(name).table.lines);
  const lines = {
    attribution: [...new Set(sets.flatMap((set) => set.attribution))],
    terms_notice: [...new Set(sets.flatMap((set) => set.terms_notice))],
  };
  return { ratings, inflows, problems, notes: [...notes], lines };
}

/**
 * A node with fields left out and others added before its description and position (the
 * canonical order of ADR-0023).
 *
 * @param {object} node a node of the document
 * @param {string[]} drop the fields left out
 * @param {object} add the fields added
 * @returns {object} the node
 */
function withFields(node, drop, add) {
  const { description, position, ...rest } = node;
  for (const name of drop) delete rest[name];
  const made = { ...rest, ...add };
  if (description !== undefined) made.description = description;
  if (position !== undefined) made.position = position;
  return made;
}

/**
 * The network's document as a run sends it, inline: each rating file's table in its node
 * (`storage_m3`, `outflow_m3s` and `stage_m` instead of `rating_file`) and each column of
 * the inflows file in its subcatchment (`times_min` and `discharge_m3s` instead of
 * `value_column`). A node whose file has a problem stays as it is (the run waits for it).
 *
 * @param {object} document hydrolog-network/1 of the section's inputs
 * @param {object} use the use of the files (fileUse)
 * @returns {object} hydrolog-network/1 with the tables inline
 */
export function inlineDocument(document, use) {
  const ratings = new Map(use.ratings.filter((item) => item.rating).map((item) => [item.node, item.rating]));
  const series = use.inflows.columns;
  return {
    ...document,
    nodes: document.nodes.map((node) => {
      if (typeof node.rating_file === "string" && ratings.has(node.id)) return withFields(node, ["rating_file"], ratings.get(node.id));
      const own = Object.hasOwn(series, node.id) ? series[node.id].series : null;
      if (node.type === "subcatchment" && own && node.times_min === undefined && node.watershed === undefined) {
        return withFields(node, ["value_column"], { times_min: own.times_min, discharge_m3s: own.discharge_m3s });
      }
      return node;
    }),
  };
}
