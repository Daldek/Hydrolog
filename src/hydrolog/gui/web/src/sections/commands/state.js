// State of „Wszystkie polecenia”: the catalog (the list of the commands it offers, of
// Hydrolog's and of Statystyk's analyses, and each command's document), the groups and the
// search, and the inputs kept in the browser under "hydrolog-gui/commands/1": the chosen
// command, the group and the search, and the values of each command's form (no results),
// every command by the page's name of it (programs.js). A first visit chooses no command;
// a command opened for the first time has an empty form. Inputs stored before Statystyk
// took over Hydrolog's general statistics (0.14.0, Nogat ECO-108) are read as those of
// their replacements; those of the meteorological statistics, which moved to Meteorolog,
// are dropped.

import { api } from "../../api.js";
import { fold } from "../../format.js";
import { useEffect, useState } from "../../html.js";
import { describeError } from "../../labels/errors.js";
import { groupTitle } from "../../labels/groups.js";
import { commandEntry, fieldModel } from "../../forms/model.js";
import { loadState, saveState, usePersistentState } from "../../persist.js";
import { commandPath } from "../../programs.js";

/** The key of the section's inputs. */
export const SECTION = "commands";

/**
 * Hydrolog's statistics that Statystyk took over in 0.14.0 (Nogat ECO-108), by their old
 * name: the page's name of each one's replacement, which runs with the same options.
 * Hydrolog 0.15.0 has no command of these names; the page keeps them for the addresses
 * (PATH_ALIASES) and the stored inputs (upgraded) that still name them.
 */
export const MOVED_COMMANDS = Object.freeze({
  "stats flood-frequency": "statystyk series frequency",
  "stats mann-kendall": "statystyk series trend",
  "stats homogeneity": "statystyk series homogeneity",
  "stats harmonics": "statystyk series harmonics",
  "stats seasonality": "statystyk series seasonality",
  "stats threshold-events": "statystyk series threshold-events",
  "stats duration-curve": "statystyk series duration-curve",
  "stats daily": "statystyk aggregate daily",
  "stats monthly": "statystyk aggregate monthly",
});

/**
 * The group of Hydrolog's meteorological statistics, which moved to Meteorolog in 0.14.0
 * (`meteorolog climate <verb>`): the page no longer offers them, and an address of the
 * group says where they went.
 */
export const METEO_GROUP = "meteo";

/**
 * The paths of commands that published addresses still name (old: current, the words
 * joined by "/"): those before 0.11.1 and
 * those of MOVED_COMMANDS. A permanent alias, read as the command and replaced in the
 * address, never written or offered.
 */
export const PATH_ALIASES = Object.freeze({
  "precip/hietogram": "precip/hyetograph",
  ...Object.fromEntries(
    Object.entries(MOVED_COMMANDS).map(([old, name]) => [old.replace(" ", "/"), commandPath(name).join("/")]),
  ),
});

/**
 * The current path of a route path that names a command by its old path (PATH_ALIASES).
 *
 * @param {string[]} path the route's path
 * @returns {string[]|null} the current path; null when the path is not an old one
 */
export function aliasedPath(path) {
  const joined = path.join("/");
  return Object.hasOwn(PATH_ALIASES, joined) ? PATH_ALIASES[joined].split("/") : null;
}

/**
 * The command a route's path names: the offered command whose address it is.
 *
 * @param {string[]} names the page's names of the commands offered
 * @param {string[]} path the route's path, [group, verb]
 * @returns {string|null} the command's name, null when none has that address
 */
export function commandAt(names, path) {
  if (path.length !== 2) return null;
  const wanted = path.join("/");
  return names.find((name) => commandPath(name).join("/") === wanted) || null;
}

/**
 * The inputs of a first visit: no command chosen.
 *
 * @returns {{command: string|null, group: string, query: string, values: object}} the state
 */
export function initialState() {
  return { command: null, group: "", query: "", values: {} };
}

/**
 * Stored inputs made current: a command of MOVED_COMMANDS is its replacement (the chosen
 * one and the values of its form, unless the replacement has values of its own), and the
 * meteorological statistics (METEO_GROUP) are dropped: neither chosen nor the group.
 *
 * @param {unknown} stored the stored inputs
 * @returns {unknown} the inputs (the same object when already current)
 */
export function upgraded(stored) {
  if (!stored || typeof stored !== "object" || !stored.values || typeof stored.values !== "object") return stored;
  const meteo = (name) => typeof name === "string" && name.split(" ")[0] === METEO_GROUP;
  const moved = (name) => (typeof name === "string" && Object.hasOwn(MOVED_COMMANDS, name) ? MOVED_COMMANDS[name] : name);
  const names = Object.keys(stored.values);
  if (!names.some((name) => meteo(name) || moved(name) !== name) && !meteo(stored.command) && moved(stored.command) === stored.command && stored.group !== METEO_GROUP) {
    return stored;
  }
  const values = {};
  for (const name of names) {
    const now = moved(name);
    if (meteo(name) || (now !== name && Object.hasOwn(stored.values, now))) continue;
    values[now] = stored.values[name];
  }
  return {
    ...stored,
    command: meteo(stored.command) ? null : moved(stored.command),
    group: stored.group === METEO_GROUP ? "" : stored.group,
    values,
  };
}

/**
 * The section's inputs, stored after every change (persist.js), those stored before 0.14.0
 * made current first (upgraded).
 *
 * @returns {[object, Function, () => void, boolean]} as usePersistentState
 */
export function useSectionState() {
  // Before usePersistentState reads the store: the initializers of hooks run in order
  useState(() => {
    const stored = loadState(SECTION);
    const current = upgraded(stored);
    if (current !== stored) saveState(SECTION, current);
    return null;
  });
  return usePersistentState(SECTION, initialState);
}

/**
 * The group of a command: the first word of its catalog name.
 *
 * @param {string} name the page's name, e.g. "uh nash", "statystyk series trend"
 * @returns {string} e.g. "uh", "series"
 */
function groupOf(name) {
  return commandPath(name)[0];
}

/**
 * The groups of the list, in its order, each with its Polish title and commands.
 *
 * @param {Array<{name: string}>} commands the command list
 * @returns {Array<{group: string, title: string|null, commands: object[]}>} the groups
 */
export function groupsOf(commands) {
  const groups = [];
  for (const command of commands) {
    const group = groupOf(command.name);
    let found = groups.find((item) => item.group === group);
    if (!found) {
      found = { group, title: groupTitle(group), commands: [] };
      groups.push(found);
    }
    found.commands.push(command);
  }
  return groups;
}

/** The searched text of each command's document, made once. */
const searched = new WeakMap();

/**
 * What a search finds a command by: its name, operation id, Polish summary and
 * description, the names of the options its form offers and their allowed values.
 *
 * @param {{name: string, operation_id?: string, summary?: string}} item the list's entry
 * @param {object|null} doc the command's catalog document, when it arrived
 * @returns {string} the folded text
 */
export function searchText(item, doc) {
  if (doc && searched.has(doc)) return searched.get(doc);
  const parts = [item.name, item.operation_id || "", item.summary || ""];
  const entry = doc ? commandEntry(doc) : null;
  if (entry) {
    const polish = (entry.i18n && entry.i18n.pl) || {};
    parts.push(polish.summary || "", polish.description || "");
    for (const field of fieldModel(entry).fields) {
      parts.push(field.name);
      for (const choice of field.choices) parts.push(choice.value);
    }
  }
  const text = fold(parts.join(" ").replace(/[_-]/g, " "));
  if (doc) searched.set(doc, text);
  return text;
}

/**
 * The commands a group and a search leave.
 *
 * @param {object[]} commands the command list
 * @param {Map<string, object>} docs the catalog documents by name
 * @param {string} group a group's name, "" for all
 * @param {string} query the search's words
 * @returns {object[]} the commands left
 */
export function filterCommands(commands, docs, group, query) {
  const words = fold(query).replace(/[_-]/g, " ").split(/\s+/).filter(Boolean);
  return commands.filter((item) => {
    if (group && groupOf(item.name) !== group) return false;
    if (!words.length) return true;
    const text = searchText(item, docs.get(item.name) || null);
    return words.every((word) => text.includes(word));
  });
}

/**
 * The catalog: the command list, then every command's document (its Polish summary and
 * options, for the list and the search), fetched once. A document that fails to load is
 * recorded with its message, so the chosen command's form says so instead of waiting; a
 * reload asks again (a failed fetch is not cached).
 *
 * @returns {{commands: object[]|null, docs: Map<string, object>, failed: Map<string,
 *   string>, error: string|null}} the list (null until it arrives), the documents by name,
 *   the messages of the documents that failed by name and a loading error of the list
 */
export function useCatalog() {
  const [catalog, setCatalog] = useState({ commands: null, docs: new Map(), failed: new Map(), error: null });
  useEffect(() => {
    let alive = true;
    api
      .commands()
      .then((list) => {
        if (!alive) return;
        const commands = list.commands || [];
        setCatalog((old) => ({ ...old, commands }));
        for (const item of commands) {
          api
            .command(item.name)
            .then((doc) => {
              if (alive) setCatalog((old) => ({ ...old, docs: new Map(old.docs).set(item.name, doc) }));
            })
            .catch((error) => {
              const message = error && error.doc ? describeError(error.doc).text : String((error && error.message) || error);
              if (alive) setCatalog((old) => ({ ...old, failed: new Map(old.failed).set(item.name, message) }));
            });
        }
      })
      .catch((error) => {
        if (alive) setCatalog((old) => ({ ...old, error: error.doc ? describeError(error.doc).text : String(error) }));
      });
    return () => {
      alive = false;
    };
  }, []);
  return catalog;
}
