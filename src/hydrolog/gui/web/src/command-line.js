// The canonical command line of a call, written in the page as format_command
// (Szkarpawa's) writes it (AGI-2.1): the program ("hydrolog", "statystyk"), the group and
// the command, then the given options in catalog order, each as its flag and value
// (a number in Python's shortest form, "8.2", "1e-05"; a list comma-separated, as JSON
// text when an item holds a comma or is blank; an object as compact JSON; a boolean as
// --flag or --no-flag; a value that starts with "-" joined to its flag by "="), every
// word quoted for a POSIX shell as shlex.quote does. A line is written for any call:
// bounds, choices and required options are the run's to judge.

import { OWN } from "./programs.js";

/** The option types written as numbers (Python floats). */
const NUMERIC = new Set(["number", "number_list", "number_or_list"]);

/** A word shlex.quote leaves as it is: [\w@%+=:,./-] of ASCII. */
const SAFE = /^[A-Za-z0-9_@%+=:,./-]+$/;

/**
 * A word as shlex.quote writes it for a POSIX shell.
 *
 * @param {string} word the word
 * @returns {string} the word, quoted when it needs to be
 */
export function shellQuote(word) {
  if (word === "") return "''";
  if (SAFE.test(word)) return word;
  return `'${word.replace(/'/g, `'"'"'`)}'`;
}

/**
 * A finite number as Python's repr(float) writes it: the shortest digits that give the
 * number back, fixed between 1e-4 and 1e16, else with an exponent of at least two digits
 * ("1e-05", "1.5e+16"); a whole number ends in ".0".
 *
 * @param {number} value the number
 * @returns {string} the text
 */
export function floatRepr(value) {
  if (!Number.isFinite(value)) throw new RangeError(`Not a finite number: ${value}`);
  const sign = value < 0 || Object.is(value, -0) ? "-" : "";
  const [mantissa, power] = Math.abs(value).toExponential().split("e");
  const digits = mantissa.replace(".", "");
  const exponent = Number(power);
  const point = exponent + 1; // the value is 0.<digits> x 10^point
  let text;
  if (value === 0) text = "0.0";
  else if (point <= -4 || point > 16) {
    const rest = digits.slice(1);
    const shown = String(Math.abs(exponent)).padStart(2, "0");
    text = `${digits[0]}${rest ? `.${rest}` : ""}e${exponent < 0 ? "-" : "+"}${shown}`;
  } else if (point <= 0) text = `0.${"0".repeat(-point)}${digits}`;
  else if (point >= digits.length) text = `${digits}${"0".repeat(point - digits.length)}.0`;
  else text = `${digits.slice(0, point)}.${digits.slice(point)}`;
  return sign + text;
}

/**
 * A number of a numeric option as the line writes it: Python's float repr without a
 * trailing ".0" ("50", "8.2", "1e-05").
 *
 * @param {number} value the number
 * @returns {string} the text
 */
function numberText(value) {
  const text = floatRepr(Number(value));
  return text.endsWith(".0") ? text.slice(0, -2) : text;
}

/**
 * A whole number as Python's str(int) writes it.
 *
 * @param {number} value the number
 * @returns {string} the text
 */
function integerText(value) {
  return Number.isInteger(value) ? String(value).replace(/^-0$/, "0") : numberText(value);
}

/**
 * A JSON number as Python's json.dumps writes the value json.loads made of it: a whole
 * number written without a point or an exponent is an int, any other a float.
 *
 * @param {number} value the number
 * @returns {string} the text
 */
function jsonNumber(value) {
  const text = JSON.stringify(value);
  return /^-?\d+$/.test(text) ? text : floatRepr(value);
}

/**
 * A value as Python's json.dumps(value, ensure_ascii=False) writes it, with the given
 * separators of items and of keys.
 *
 * @param {unknown} value a JSON value
 * @param {string} item the separator of items (", " or ",")
 * @param {string} key the separator of a key and its value (": " or ":")
 * @returns {string} the JSON text
 */
export function pythonJson(value, item = ", ", key = ": ") {
  if (value === null || value === undefined) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") return jsonNumber(value);
  if (typeof value === "string") return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map((entry) => pythonJson(entry, item, key)).join(item)}]`;
  const entries = Object.entries(value).filter(([, entry]) => entry !== undefined);
  return `{${entries.map(([name, entry]) => `${JSON.stringify(name)}${key}${pythonJson(entry, item, key)}`).join(item)}}`;
}

/**
 * The catalog's type of an option from its hydrolog-commands/1 entry, which gives one
 * JSON type per option: "array" with its `items` is a list of numbers, strings or
 * objects, and "number" is a number or a list of numbers (number_or_list) when the
 * value is a list.
 *
 * @param {{type: string, items?: string}} option the option of the catalog document
 * @param {unknown} value its value
 * @returns {string} "number", "integer", "number_list", "number_or_list",
 *   "string_list", "object_list", "object", "boolean" or "string"
 */
export function kindOf(option, value) {
  if (option.type === "array") return { number: "number_list", string: "string_list", object: "object_list" }[option.items] || "string_list";
  if (option.type === "number" && Array.isArray(value)) return "number_or_list";
  return option.type;
}

/**
 * The command-line text of an option's value.
 *
 * @param {string} kind the option's catalog type (kindOf)
 * @param {unknown} value its value
 * @returns {string} the text
 */
function valueText(kind, value) {
  if (kind === "number") return numberText(value);
  if (kind === "integer") return integerText(Number(value));
  if (kind === "number_list") return [].concat(value).map(numberText).join(",");
  if (kind === "number_or_list") {
    if (!Array.isArray(value)) return numberText(value);
    if (value.length === 1) return `[${numberText(value[0])}]`;
    return value.map(numberText).join(",");
  }
  if (kind === "string_list") {
    const items = [].concat(value).map(String);
    const json = items.some((entry) => entry.includes(",") || !entry.trim()) || (items.length > 0 && items[0].trimStart().startsWith("["));
    return json ? pythonJson(items) : items.join(",");
  }
  if (kind === "object" || kind === "object_list") return pythonJson(value, ",", ":");
  return String(value);
}

/**
 * The canonical line of a call (format_command without run flags).
 *
 * @param {{name: string, options: Array<{name: string, type: string, items?: string}>}}
 *   command the command's entry of its program's commands-1 document
 * @param {object} [options] the option values by name; null and undefined are not given
 * @param {string} [program] the command's program, Hydrolog by default
 * @returns {string} the line, e.g. "hydrolog tc kirpich --length-km 8.2 --slope-m-per-m 0.023"
 * @throws {Error} an option the command does not have, or a number that is not finite
 */
export function commandLine(command, options = {}, program = OWN) {
  const known = new Map(command.options.map((option) => [option.name, option]));
  for (const name of Object.keys(options || {})) {
    if (!known.has(name)) throw new Error(`Unknown option '${name}' for command '${command.name}'`);
  }
  const words = [program, ...command.name.split(/\s+/)];
  for (const option of command.options) {
    const value = options ? options[option.name] : undefined;
    if (value === null || value === undefined) continue;
    const flag = `--${option.name.replace(/_/g, "-")}`;
    if (option.type === "boolean") {
      words.push(value ? flag : `--no-${flag.slice(2)}`);
      continue;
    }
    const kind = kindOf(option, value);
    if (NUMERIC.has(kind) && [].concat(value).some((entry) => typeof entry !== "number")) {
      throw new Error(`Option '${option.name}' must be a number`);
    }
    const rendered = valueText(kind, value);
    if (rendered.startsWith("-")) words.push(`${flag}=${rendered}`);
    else words.push(flag, rendered);
  }
  return words.map(shellQuote).join(" ");
}
