// The units a column of a file declares in square brackets at the end of its name
// (`outflow_m3s [l/s]`), as Hydrolog reads them: Nogat's units table (Szkarpawa,
// nogat_formulas.py UNITS) with the spellings Hydrolog takes beside its own
// (catalog/inputs.py `_UNIT_SPELLINGS`).

/**
 * The units of the quantities of a person's files, each with its factor to the quantity's
 * base unit as a numerator and a denominator: a division by 1000 rounds once, a product
 * with 0.001 twice.
 */
const UNITS = Object.freeze({
  m3: ["volume", 1, 1],
  dam3: ["volume", 1000, 1],
  hm3: ["volume", 1000000, 1],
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
  ms: ["time", 1, 1000],
  s: ["time", 1, 1],
  min: ["time", 60, 1],
  h: ["time", 3600, 1],
  d: ["time", 86400, 1],
});

/** The other units of the table: none of them measures what these files hold. */
const OTHERS = new Set([
  "m2", "km2", "ha", "acre", "m3/s/mm", "m3_per_s_per_mm", "m/s", "m_per_s", "mm/h", "mm_per_h",
  "m/m", "m_per_m", "m/km", "m_per_km", "mm/cm", "mm_per_cm", "%", "percent", "1/m", "per_m",
  "1/m2", "per_m2", "1/km2", "per_km2", "deg", "K", "degC", "degF", "degC/m", "degC_per_m",
  "degC/d", "degC_per_d", "kg/m3", "kg_per_m3", "g/kg", "g_per_kg", "PSU", "dbar", "hPa", "W/m2",
  "W_per_m2", "J/cm2", "J_per_cm2", "1/h", "per_h", "mo", "a", "okta", "0/1", "B",
  "s/m^(1/3)",
]);

/** Other spellings of a unit: those of Hydrolog, and the keys of the table. */
const SPELLINGS = Object.freeze({
  "m³/s": "m3/s",
  m3_per_s: "m3/s",
  "L/s": "l/s",
  l_per_s: "l/s",
  ft3_per_s: "ft3/s",
  "m³": "m3",
  "dam³": "dam3",
  "hm³": "hm3",
});

/** The units of the options whose columns are converted. */
const CONVERTED = new Set(["m3/s", "m3", "m", "mm", "min"]);

/** Those beside which the brackets may hold another remark: "stage_m [m a.s.l.]", "time_min [UTC]". */
const REMARKED = new Set(["m3", "m", "min"]);

/** The unit at the end of a column's name. */
const DECLARED = /\[([^\]]*)\]\s*$/;

/**
 * The unit a column declares.
 *
 * @param {string} column the column's name in the file
 * @returns {string|null} the text in its brackets, null without one
 */
export function declaredUnit(column) {
  const found = DECLARED.exec(column);
  return (found && found[1].trim()) || null;
}

/**
 * What a declared unit is beside the unit the values are needed in.
 *
 * @param {string} declared the text of the file
 * @param {string} unit a unit of UNITS
 * @returns {{known: boolean, convert: ((value: number) => number)|null}} whether the table
 *   has it, and what converts a value from it, null when it measures something else
 */
export function conversion(declared, unit) {
  const text = Object.hasOwn(SPELLINGS, declared) ? SPELLINGS[declared] : declared;
  if (!Object.hasOwn(UNITS, text)) return { known: OTHERS.has(text), convert: null };
  const [quantity, up, down] = UNITS[text];
  const [wanted, over, under] = UNITS[unit];
  if (quantity !== wanted) return { known: true, convert: null };
  // the factor in its lowest terms, so that a power of ten rounds once
  const [times, by] = lowest(up * under, down * over);
  return { known: true, convert: (value) => (value * times) / by };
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

/** A fraction in its lowest terms. */
function lowest(over, under) {
  let [a, b] = [over, under];
  while (b) [a, b] = [b, a % b];
  return [over / a, under / a];
}

/**
 * What gives numbers in the unit of an option, by Hydrolog's rule: a known unit of the
 * quantity converts, one of another quantity does not, and a text that is no known unit
 * does not either, but beside a storage, a stage or a time, where it is another remark.
 *
 * @param {string|null} declared the unit the numbers are in (declaredUnit), null unknown
 * @param {string|null} unit the option's unit
 * @returns {((value: number) => number)|null} the conversion; null when the declared unit
 *   does not convert
 */
export function toUnit(declared, unit) {
  const same = (value) => value;
  if (declared === null || !CONVERTED.has(unit)) return same;
  const { known, convert } = conversion(declared, unit);
  return convert || (REMARKED.has(unit) && !known ? same : null);
}
