// The time of the rows of a person's file, as Hydrolog reads it (its module
// catalog/_columns.py, rows_in_time): numbers with a unit of time (`time_min`, `t [h]`,
// `czas_h`), dates in several orders, or hours of the clock, which go on over midnight.
// Hydrolog's table of the forms (hydrolog.testing.file_forms) holds both to the same reading.

import { bareName, declaredUnit, reading, unitOfText, wordsOf } from "./column-units.js";

const DAY = 1440;

/** The words of the names of a column of times. */
const TIME_NAMES = ["time", "times", "date", "datetime", "timestamp", "data", "czas", "termin", "datum", "cas", "čas", "i", "a", "and"];

/** The names of a column with the hour of the day, which begins again at midnight. */
const OF_THE_DAY = new Set(["hour", "godz", "godzina", "hod", "hodina"]);

const CLOCK = "(?<h>\\d{1,2})[:.](?<min>\\d{2})(?::(?<s>\\d{2})(?:[.,]\\d+)?)?\\s*(?<half>[ap]\\.?m\\.?)?";
const CLOCK_ALONE = new RegExp(`^${CLOCK.replace("[:.]", ":")}$`, "i");
const MOMENT = new RegExp(`^(?<a>\\d{1,4})(?<mark>[-./])\\s?(?<b>\\d{1,2})\\k<mark>\\s?(?<c>\\d{1,4})(?:(?:T|,?\\s+)${CLOCK})?$`, "i");
const COMPACT = /^(?<a>\d{4})(?<b>\d{2})(?<c>\d{2})(?:[T ]?(?<h>\d{2}):?(?:(?<min>\d{2}):?(?<s>\d{2})?)?)?$/;
const ONE_ZONE = /(?<=\d)\s*(?:UTC|GMT|CET)$/i;

/** An ISO 8601 date and time with its zone. */
const ZONED = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)(Z|[+-]\d{2}:?\d{2})$/;

/**
 * Whether a cell is a date or an hour of the clock, so that its row is no header.
 *
 * @param {string} cell the cell
 * @returns {boolean} true for `2024-07-01 06:00`, `01.07.2024`, `6:00`
 */
export function isTime(cell) {
  const text = cell.trim().replace(ONE_ZONE, "");
  return MOMENT.test(text) || CLOCK_ALONE.test(text) || ZONED.test(text);
}

/** The steps between numbers. */
function stepsOf(minutes) {
  return minutes.slice(1).map((time, row) => time - minutes[row]);
}

/** The minutes of a clock's match, NaN when it is no time; 24:00 is the midnight after. */
function clockMinutes({ h, min, s, half }) {
  if (h === undefined) return 0;
  const hour = Number(h);
  if (hour > (half ? 12 : 24) || Number(min || 0) > 59 || Number(s || 0) > 59) return Number.NaN;
  const day = half ? (hour % 12) + (/^p/i.test(half) ? 12 : 0) : hour;
  return day * 60 + Number(min || 0) + Number(s || 0) / 60;
}

/** The minutes of a date whose parts stand in an order ("dmy"), NaN when it is no date. */
function dateMinutes(parts, order) {
  const field = { [order[0]]: parts.a, [order[1]]: parts.b, [order[2]]: parts.c };
  if (field.y.length !== 4) return Number.NaN;
  const at = new Date(Date.UTC(Number(field.y), Number(field.m) - 1, Number(field.d)));
  if (at.getUTCMonth() !== Number(field.m) - 1 || at.getUTCDate() !== Number(field.d)) return Number.NaN;
  return at.getTime() / 60000 + clockMinutes(parts);
}

/** The times of dates, null when they are none or may be read as two. */
function moments(cells, named) {
  const texts = cells.map((text) => text.replace(ONE_ZONE, ""));
  let found = texts.map((text) => MOMENT.exec(text));
  if (named && !found.some(Boolean)) found = texts.map((text) => COMPACT.exec(text));
  if (found.every(Boolean)) {
    const orders = found[0].groups.mark === "." ? ["ymd", "dmy"] : ["ymd", "dmy", "mdy"];
    const read = orders.map((order) => found.map((match) => dateMinutes(match.groups, order))).filter((times) => times.every(Number.isFinite));
    const alike = (times) => stepsOf(times).every((step, row) => step === stepsOf(read[0])[row]);
    return read.length && read.every(alike) ? read[0] : null;
  }
  const zoned = texts.map((text) => ZONED.exec(text)).map((match) => (match ? Date.parse(`${match[1]}T${match[2]}${match[3]}`) / 60000 : Number.NaN));
  return zoned.every(Number.isFinite) ? zoned : null;
}

/** Hours of the clock as times that go on over midnight. */
function overMidnight(minutes) {
  let days = 0;
  return minutes.map((time, row) => {
    if (row && time - minutes[row - 1] < -DAY / 2) days += 1;
    return time + days * DAY;
  });
}

/** The unit of time a column's name states, null without one, and whether it names a time. */
function timeOfName(column) {
  const words = wordsOf(column);
  // a letter alone is a quantity: H, a stage
  const named = words[0].length > 1 && words.every((word) => TIME_NAMES.includes(word) || reading(word, "min") !== null);
  const declared = declaredUnit(column);
  let unit = declared === null ? null : unitOfText(declared.split(/\s/)[0]); // "h UTC"
  // T_min is a temperature
  if (unit === null && (named || /^t[\s_,;:–-]/.test(bareName(column)))) unit = unitOfText(words.at(-1));
  return { unit: unit !== null && reading(unit, "min") ? unit : null, named };
}

/**
 * Whether a column holds times by its name: `t [h]`, `czas`, `time_min`.
 *
 * @param {string} column the column's name in the file
 * @returns {boolean} true for the name of a time
 */
export function namesTime(column) {
  const { unit, named } = timeOfName(column);
  return named || unit !== null;
}

/** The times of one column: whether its name is that of a time, and what they are read from. */
function readingOf(column, cells, numbers) {
  const texts = cells.map((cell) => String(cell).trim());
  const { unit, named } = timeOfName(column);
  const values = unit === null ? null : numbers(column);
  if (values) {
    const minutes = values.map(reading(unit, "min").convert);
    if (!minutes.every(Number.isFinite)) return null;
    const clock = OF_THE_DAY.has(wordsOf(column).at(-1)) && minutes.every((time) => time <= DAY);
    return { minutes, named, kind: clock ? "clock" : "numbers" };
  }
  const clocks = texts.map((text) => CLOCK_ALONE.exec(text));
  if (clocks.every(Boolean)) {
    const minutes = clocks.map((match) => clockMinutes(match.groups));
    return minutes.every(Number.isFinite) ? { minutes, named, kind: "clock" } : null;
  }
  const minutes = moments(texts, named);
  return minutes && { minutes, named, kind: "dates" };
}

/**
 * The column of a table that gives the time of its rows: one with a unit of time, of dates
 * or of hours of the clock; a column of days and one of hours give the time together. A
 * column whose name is not that of a time counts only when its times never turn back, or
 * always do.
 *
 * @param {readonly string[]} columns the columns that may give it
 * @param {(column: string) => readonly unknown[]} cells the cells of a column
 * @param {(column: string) => number[]|null} numbers a column as numbers, NaN where missing;
 *   null when a cell is none
 * @returns {{column: string, minutes: number[]}|null} the column and the time of each row
 *   [min] from any beginning, which decreases where a row is earlier than the one before it;
 *   null when no column gives it, or all rows have the same
 */
export function rowsInTime(columns, cells, numbers) {
  const found = [];
  for (const column of columns) {
    const own = cells(column);
    if (!own.length || own.some((cell) => cell === null || cell === undefined || !String(cell).trim())) continue;
    const read = readingOf(column, own, numbers);
    if (read) found.push({ column, ...read });
  }
  const days = found.find(({ kind, minutes }) => kind === "dates" && stepsOf(minutes).every((step) => step % DAY === 0));
  const repeated = Boolean(days) && stepsOf(days.minutes).includes(0);
  const choices = [];
  for (const { column, minutes, named, kind } of found) {
    let times = minutes;
    if (kind === "clock") times = repeated ? minutes.map((time, row) => days.minutes[row] + time) : overMidnight(minutes);
    const steps = stepsOf(times);
    const turns = steps.some((step) => step < 0) && steps.some((step) => step > 0);
    if (steps.some((step) => step !== 0) && (named || !turns)) choices.push({ column, minutes: times });
  }
  return choices.find(({ minutes }) => !stepsOf(minutes).includes(0)) || choices[0] || null;
}
