// A person's series file read in the browser for a form whose series go with `dates` (the
// station commands of „Wszystkie polecenia”: stats, hydrometrics, meteo). The server reads
// no file, so the file's columns become the form's inline options: a series option takes
// one column of the file, `dates` the file's date column, and the series taken from one
// file keep only the rows where every one of their columns has a value (a missing value
// goes with its date, as a run of Hydrolog reading the file leaves it out). The file is
// read as Hydrolog reads it (series-file.js); its providers' lines go into `attribution`.

import { toUnit } from "../column-units.js";
import { inputText } from "../format.js";
import { t } from "../labels/common.js";
import { formTexts } from "../labels/options.js";
import { unitLabel } from "../labels/units.js";
import { cellDate, cellNumber, guessDateColumn, guessValueColumn, resolveColumn, seriesOf, unitOf } from "../series-file.js";

/**
 * The column of an Obserwator series export a series option takes first: the columns
 * Hydrolog's meteo commands read by default (their `*_column` options) and the levels and
 * discharges of a rating curve.
 */
const EXPORT_COLUMNS = Object.freeze({
  precipitation_mm: "P",
  tmean_c: "Tmean",
  tmax_c: "Tmax",
  tmin_c: "Tmin",
  snow_cover_cm: "snow_cover",
  fresh_snow_cm: "fresh_snow",
  water_levels: "H",
  discharges: "Q",
});

/** The commands that compute their `values` in m3/s when these are discharges. */
const IN_M3_PER_S = new Set(["stats baseflow", "stats low-flow-sequences", "stats regime", "stats runoff-volume"]);

/**
 * What gives the numbers of a column of a station's file as an option takes them.
 *
 * @param {string} command the command's name
 * @param {{name: string, unit: string|null}} field the option
 * @param {object} table the file's table
 * @param {string} column the column's name in the file
 * @returns {{convert: (value: number) => number, unit: string|null}} the conversion, and
 *   the unit it gives when that is not the declared one
 * @throws {Error} when the unit the column declares does not convert to the option's
 */
function reading(command, field, table, column) {
  const declared = unitOf(table, column);
  // `values` has no unit of its own: they are discharges only when their column says so
  const unit = field.unit || (field.name === "values" && IN_M3_PER_S.has(command) ? "m3/s" : null);
  const convert = toUnit(declared, unit);
  if (!convert && field.unit) throw new Error(t(formTexts.unitMismatch, { column, unit: declared, expected: unitLabel(unit) }));
  const changes = Boolean(convert) && convert(1) !== 1;
  return { convert: convert || ((value) => value), unit: changes ? unit : null };
}

/**
 * The columns of a file a series can take: numbers, missing values allowed, one number at
 * least.
 *
 * @param {{columns: string[], cells: (column: string) => unknown[]}} table a table of
 *   series-file.js readSeriesFile
 * @returns {string[]} the columns in file order
 */
export function seriesColumns(table) {
  return table.columns.filter((column) => {
    const numbers = table.cells(column).map(cellNumber);
    return !numbers.includes(null) && numbers.some((number) => !Number.isNaN(number));
  });
}

/**
 * The station of a file read for a series option: its date column and the option taking
 * its column of an Obserwator export, else the value column Hydrolog would guess; the
 * options another station of the same file had keep their columns.
 *
 * @param {string} name the file's name
 * @param {object} table the file's table (readSeriesFile)
 * @param {string} option the series option the file was read for
 * @param {object|null} before the form's station until now
 * @returns {{name: string, table: object, dateColumn: string|null, columns: Object<string,
 *   string>}} the station: the file, its date column (null for a file without dates) and
 *   the column of each series option taken from it
 */
export function openStation(name, table, option, before) {
  const same = Boolean(before) && before.name === name && before.table.columns.join("\n") === table.columns.join("\n");
  const columns = same ? { ...before.columns } : {};
  const own = Object.hasOwn(EXPORT_COLUMNS, option) ? resolveColumn(EXPORT_COLUMNS[option], table.columns) : null;
  const column = own || guessValueColumn(table) || seriesColumns(table)[0] || null;
  if (column) columns[option] = column;
  return { name, table, dateColumn: guessDateColumn(table), columns };
}

/**
 * What a station gives the form: the text of each series option taken from the file, in
 * the unit of the option, the dates of the rows kept and the file's providers' lines.
 *
 * @param {{table: object, dateColumn: string|null, columns: Object<string, string>}} station
 *   the station (openStation)
 * @param {string} command the command's name
 * @param {Map<string, {name: string, unit: string|null}>} fields the form's fields by name
 * @returns {{values: Object<string, string>, dates: string|null, rows: number, missing: number,
 *   converted: Array<{column: string, unit: string}>,
 *   lines: {attribution: string[], terms_notice: string[]}}} the series as texts by option,
 *   the dates as text (null without a date column), the count of rows kept and of rows
 *   left out for a missing value, and the columns converted, each with its unit now
 * @throws {SeriesFileError} when Hydrolog could not read a column (series-file.js seriesOf)
 * @throws {Error} when the unit of a column does not convert to its option's
 */
export function stationValues(station, command, fields) {
  const { table, dateColumn } = station;
  const taken = Object.entries(station.columns);
  for (const [, column] of taken) seriesOf(table, { valueColumn: column, dateColumn });
  const converted = [];
  const numbers = taken.map(([option, column]) => {
    const { convert, unit } = reading(command, fields.get(option), table, column);
    if (unit) converted.push({ column, unit: unitLabel(unit) });
    return [option, table.cells(column).map((cell) => convert(cellNumber(cell)))];
  });
  const rows = [];
  for (let row = 0; row < table.rows; row += 1) {
    if (numbers.every(([, cells]) => !Number.isNaN(cells[row]))) rows.push(row);
  }
  const values = Object.fromEntries(numbers.map(([option, cells]) => [option, rows.map((row) => inputText(cells[row])).join("; ")]));
  const dateCells = dateColumn ? table.cells(dateColumn) : null;
  return {
    values,
    dates: dateCells && taken.length ? rows.map((row) => cellDate(dateCells[row])).join("; ") : null,
    rows: rows.length,
    missing: taken.length ? table.rows - rows.length : 0,
    converted,
    lines: table.lines,
  };
}
