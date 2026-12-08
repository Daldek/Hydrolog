// The programs whose commands the page runs (Nogat ECO-108): Hydrolog, the page's own, and
// Statystyk, whose statistics the page offers, each at its API relative to the page. The
// page names a command of another program as its command line starts, "statystyk series
// frequency" (as a moved command's `replaced_by` names it), and one of Hydrolog's without
// the program, "uh nash"; every table of the page keyed by a command uses these names.

/** The page's own program, whose commands the page names without it. */
export const OWN = "hydrolog";

/** The base of each program's API, relative to the page. */
export const API_BASES = Object.freeze({ hydrolog: "api/v1/", statystyk: "statystyk/api/v1/" });

/**
 * The program and the catalog's name of a command the page names.
 *
 * @param {string} name "statystyk series frequency", or "uh nash" for Hydrolog's
 * @returns {{program: string, command: string}} the program and "<group> <verb>"
 */
export function splitName(name) {
  const words = String(name).trim().split(/\s+/);
  if (words.length > 2 && Object.hasOwn(API_BASES, words[0])) {
    return { program: words[0], command: words.slice(1).join(" ") };
  }
  return { program: OWN, command: words.join(" ") };
}

/**
 * The page's name of a program's command.
 *
 * @param {string|null|undefined} program the program ("statystyk"); none is Hydrolog
 * @param {string} command the catalog's name, "<group> <verb>"
 * @returns {string} e.g. "statystyk series frequency", "uh nash"
 */
export function pageName(program, command) {
  return !program || program === OWN ? command : `${program} ${command}`;
}

/**
 * The page's name of the command of a result envelope (`<tool>-result/1`).
 *
 * @param {{tool?: string, command?: string}|null} envelope the envelope
 * @returns {string|null} its command's name, null without one
 */
export function envelopeName(envelope) {
  return envelope && envelope.command ? pageName(envelope.tool, envelope.command) : null;
}

/**
 * The page's name of the command of a catalog document (`<program>-commands/1` holding
 * one command), or of its entry alone (Hydrolog's).
 *
 * @param {object} doc the document or the entry
 * @returns {string} its command's name
 */
export function docName(doc) {
  const entry = doc && Array.isArray(doc.commands) ? doc.commands[0] : doc;
  const schema = doc && typeof doc.schema === "string" ? doc.schema : "";
  const program = /^([a-z][a-z0-9]*)-commands\/1$/.exec(schema);
  return pageName(program ? program[1] : OWN, entry.name);
}

/**
 * The words of a command's address in „Wszystkie polecenia”: its group and verb, without
 * the program (the groups of the programs do not collide).
 *
 * @param {string} name the page's name of the command
 * @returns {string[]} [group, verb]
 */
export function commandPath(name) {
  return splitName(name).command.split(" ");
}

/**
 * A program's name as the texts write it.
 *
 * @param {string|null|undefined} program the program; none is Hydrolog
 * @returns {string} "Hydrolog", "Statystyk"
 */
export function programTitle(program) {
  const name = program || OWN;
  return name.charAt(0).toUpperCase() + name.slice(1);
}
