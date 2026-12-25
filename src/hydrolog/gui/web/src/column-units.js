// The unit a column of a person's file states, as Hydrolog reads it (its module
// catalog/_columns.py): in square brackets at the end of the name (`outflow_m3s [l/s]`), in
// parentheses (`Q (l/s)`), at the end of the name itself (`Q_l_per_s`, `czas_h`) or in a
// column `unit` beside it, in one of many spellings. Hydrolog's table of the forms
// (hydrolog.testing.file_forms) holds both to the same reading. A page that takes numbers
// from a person's file takes them through `reading`: it sends the numbers without their
// header, so nothing after it could convert them.

/**
 * The units of the quantities of a person's files, each with its factor to the quantity's
 * base unit as a numerator and a denominator: a division by 1000 rounds once, a product
 * with 0.001 twice.
 */
const UNITS = Object.freeze({
  m3: ["volume", 1, 1],
  "m3/s": ["discharge", 1, 1],
  "l/s": ["discharge", 1, 1000],
  "ft3/s": ["discharge", 55306341, 1953125000],
  m: ["length", 1, 1],
  mm: ["length", 1, 1000],
  cm: ["length", 1, 100],
  km: ["length", 1000, 1],
  in: ["length", 127, 5000],
  ft: ["length", 381, 1250],
  mi: ["length", 201168, 125],
  s: ["time", 1, 1],
  min: ["time", 60, 1],
  h: ["time", 3600, 1],
  d: ["time", 86400, 1],
});

/** Other units a column may state: none of them measures what these files hold. */
const OTHERS = ["m2", "km2", "ha", "acre", "k", "degc", "degf"];

/** Other spellings of the units, in lower case. */
const SPELLINGS = Object.freeze({
  "m3/s": "m3_per_s m3/sec m3/sek m3s cms cumec cumecs",
  "l/s": "l_per_s l/sec l/sek dm3/s dm3/sek ls lps",
  "ft3/s": "ft3_per_s ft3/sec ft3s cfs cusec cusecs",
  s: "sec secs second seconds sek sekunda sekundy sekund",
  min: "mins minute minutes minuta minuty minut",
  h: "hr hrs hour hours godz godzina godziny godzin hod hodina hodiny hodin",
  d: "day days doba doby dób dzień dzien dni den dny dnů",
  mm: "millimetre millimetres millimeter millimeters milimetr milimetry",
  cm: "centimetre centimetres centimeter centimeters centymetr centymetry",
  m: "metre metres meter meters metr metry",
  km: "kilometre kilometres kilometer kilometers kilometr kilometry",
  in: "inch inches",
  ft: "foot feet",
  mi: "mile miles",
  degc: "c",
  degf: "f",
});

/** Every spelling with its unit. */
const TEXTS = new Map(
  [...Object.keys(UNITS), ...OTHERS].flatMap((unit) => [unit, ...(SPELLINGS[unit] || "").split(" ").filter(Boolean)].map((text) => [text, unit])),
);

/** The units beside which the brackets may hold another remark (`stage_m [m n.p.m.]`). */
const REMARKED = new Set(["m", "min"]);

const SUPERSCRIPTS = "⁰¹²³⁴⁵⁶⁷⁸⁹";
const PER = "(?:s|sec|sek|min|h|hr|godz|d|day|doba|dobę|a|yr|year|rok)";
const NEGATIVE_POWER = new RegExp(`(?:(?<=\\d)|\\s+)(${PER})\\s*\\^?-1$`);
const RATE = new RegExp(`^[\\p{L}\\p{N}]+/(?:${PER}|m2|km2|ha)$`, "u");
/** A rate at the end of a name, also without its sign: `P_mm_h`, `Q_m3h`. */
const RATE_END = new RegExp(
  `(?:^|_)([\\p{L}\\p{N}]+(?:/|_per_)${PER}|[mc]m_(?:h|hr|godz)|(?:l_|(?:dm3|hm3|ft3|m3)_?)(?:h|hr|godz|min|d|day|doba))$`,
  "u",
);
const GROUPS = /\[([^\]]*)\]|\(([^()]*)\)|\{([^{}]*)\}/g;
const BRACKETS_LAST = /\[([^\]]*)\]\s*$/;
const PARENTHESES_LAST = /\(([^()]*)\)\s*$/;
const SEPARATORS = /[\s_,;:–-]+/g;

/** The ends of names that are units by chance: `T_in` may be an inlet. */
const NO_ENDS = new Set(["in", "mi", "c", "f", "k", "acre"]);

/** The ends of names that state a unit: `l/s`, `l_per_s`, `l_s`. */
const ENDS = new Map(
  [...TEXTS].flatMap(([text, unit]) => [text, text.replace("/", "_per_"), text.replace("/", "_")].map((end) => [end, unit])).filter(([end]) => !NO_ENDS.has(end)),
);

/** A text with plain digits and signs in lower case. */
function signed(text) {
  return text
    .replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹]/g, (sign) => SUPERSCRIPTS.indexOf(sign))
    .replace(/[⁻−]/g, "-")
    .replace(/[·⋅×*]/g, " ")
    .toLowerCase();
}

/** A unit's text in one spelling: `m³ s⁻¹` and `M3 / S` as `m3/s`. */
function plain(text) {
  return signed(text)
    .trim()
    .replace(/\s+/g, " ")
    .replace(/\.+$/, "")
    .replace(/°/g, "deg")
    .replace(NEGATIVE_POWER, "/$1")
    .replaceAll("^", "")
    .replace(/\s*\/\s*| per /g, "/");
}

/** Whether a text is a unit: one of the table, or a rate (`mm/d`). */
function isUnit(text) {
  return TEXTS.has(plain(text)) || RATE.test(plain(text));
}

/** What a unit measures, undefined for one that is not of UNITS. */
function quantityOf(unit) {
  return Object.hasOwn(UNITS, unit) ? UNITS[unit][0] : undefined;
}

/**
 * The unit a text of a unit names.
 *
 * @param {string} text the text (`dm3/s`, `godz.`)
 * @returns {string|null} the unit as UNITS names it (`l/s`, `h`), null for another text
 */
export function unitOfText(text) {
  return TEXTS.get(plain(text)) ?? null;
}

/**
 * A column's name without the unit in brackets at its end.
 *
 * @param {string} column the column's name in the file
 * @returns {string} the name
 */
export function bareName(column) {
  let last = BRACKETS_LAST.exec(column);
  if (!last) {
    last = PARENTHESES_LAST.exec(column);
    if (last && !isUnit(last[1])) last = null;
  }
  return (last ? column.slice(0, last.index) : column).trim();
}

/**
 * The words of a column's name in lower case, its unit in brackets left out.
 *
 * @param {string} column the column's name in the file
 * @returns {string[]} the words
 */
export function wordsOf(column) {
  return bareName(column).toLowerCase().replace(SEPARATORS, "_").replace(/^[_.]+|[_.]+$/g, "").split("_");
}

/**
 * The unit that the end of a column's name states. An end counts when it is a unit of what
 * is needed, or a rate, which no name has by chance; a depth or a level at the end of a
 * discharge counts too. A single letter counts for a time alone, and `_in` never: `P_m` and
 * `T_in` may be a mean and an inlet.
 */
function unitAtTheEnd(column, unit) {
  const quantity = quantityOf(unit);
  const name = signed(bareName(column)).replace(SEPARATORS, "_").replace(/^_+|_+$/g, "");
  const parts = name.split("_");
  for (let start = 0; start < parts.length; start += 1) {
    const end = parts.slice(start).join("_");
    const found = ENDS.get(end);
    if (found === undefined || (end.length === 1 && quantity !== "time")) continue;
    if (quantityOf(found) === quantity || end.includes("/") || end.includes("_per_")) return found;
    if (quantity === "discharge" && (found === "mm" || found === "cm")) return found;
  }
  const rate = RATE_END.exec(name);
  return rate ? rate[1] : null;
}

/**
 * The unit a column declares.
 *
 * @param {string} column the column's name in the file
 * @param {string|null} [unit] the unit the numbers are needed in; the end of the name is
 *   read only when it is given
 * @returns {string|null} the text in its brackets, else a unit in its parentheses or at the
 *   end of its name; null without one
 */
export function declaredUnit(column, unit = null) {
  const last = BRACKETS_LAST.exec(column);
  if (last) {
    const text = last[1].trim();
    if (text) return text;
  } else {
    const groups = [...column.matchAll(GROUPS)].map((group) => (group[1] ?? group[2] ?? group[3]).trim());
    const text = groups.reverse().find(isUnit);
    if (text) return text;
  }
  return unit && Object.hasOwn(UNITS, unit) ? unitAtTheEnd(column, unit) : null;
}

/** The names of a column with the unit of each row's value. */
const UNIT_COLUMNS = new Set(["unit", "units", "jednostka", "jednostki", "uom"]);

/**
 * The unit a table states for a column of values: the one the column declares, else that of
 * the table's column `unit`.
 *
 * @param {readonly string[]} columns the table's columns
 * @param {(column: string) => readonly unknown[]} cells the cells of a column
 * @param {string} column the column
 * @param {string|null} unit the unit the numbers are needed in
 * @returns {string|null} the unit, several joined with a comma (which `reading` refuses)
 *   when the rows have different ones, null when the file states none
 */
export function statedUnit(columns, cells, column, unit) {
  const declared = declaredUnit(column, unit);
  if (declared !== null || !unit || quantityOf(unit) === "time") return declared;
  const beside = columns.find((name) => UNIT_COLUMNS.has(name.toLowerCase()));
  if (beside === undefined || beside === column) return null;
  const known = new Set(cells(beside).map((cell) => unitOfText(String(cell ?? ""))).filter((found) => found !== null));
  return known.size ? [...known].sort().join(", ") : null;
}

/**
 * What converts a value from a unit to another, null when they measure different things.
 */
function conversion(from, unit) {
  const [quantity, up, down] = UNITS[from];
  const [wanted, over, under] = UNITS[unit];
  if (quantity !== wanted) return null;
  // the factor in its lowest terms, so that a power of ten rounds once
  const [times, by] = lowest(up * under, down * over);
  return (value) => (value * times) / by;
}

/**
 * The units that convert to a unit, for a message.
 *
 * @param {string} unit a unit of UNITS
 * @returns {string[]} the texts
 */
export function unitsLike(unit) {
  return Object.keys(UNITS).filter((text) => UNITS[text][0] === UNITS[unit][0]);
}

/**
 * How a page takes the numbers of a column in the unit it needs, by Hydrolog's rule: a
 * known unit of the same quantity converts, any other text is refused. Beside a stage and a
 * time the brackets may hold a remark: then the unit is their first word (`cm n.p.m.`), or
 * the end of the column's name (`time_min [UTC]`).
 *
 * @param {string|null} declared the unit the numbers are in (declaredUnit), null unknown
 * @param {string|null|undefined} unit the unit needed; one that is not of UNITS converts nothing
 * @param {string} [column] the column's name, for a remark
 * @returns {{convert: (value: number) => number, changed: boolean, unread: boolean}|null}
 *   the conversion, whether it changes the numbers, and whether the text was a remark;
 *   null when the column is refused
 */
export function reading(declared, unit, column = "") {
  const same = { convert: (value) => value, changed: false, unread: false };
  if (declared === null || !Object.hasOwn(UNITS, unit)) return same;
  let from = unitOfText(declared);
  const remark = from === null && REMARKED.has(unit);
  if (remark) {
    from = unitOfText(declared.split(/\s/)[0]);
    if (from === null || quantityOf(from) !== quantityOf(unit)) {
      const name = bareName(column);
      from = name.endsWith(`_${unit}`) ? unit : unitAtTheEnd(name, unit);
    }
  }
  const convert = from !== null && Object.hasOwn(UNITS, from) ? conversion(from, unit) : null;
  if (!convert) return null;
  const changed = convert(1) !== 1;
  return { convert, changed, unread: remark && !changed };
}

/** A fraction in its lowest terms. */
function lowest(over, under) {
  let [a, b] = [over, under];
  while (b) [a, b] = [b, a % b];
  return [over / a, under / a];
}
