// State of „Wszystkie polecenia”: the catalog (the list and each command's document), the
// groups and the search, and the inputs kept in the browser under
// "hydrolog-gui/commands/1": the chosen command, the group and the search, and the
// values of each command's form (no results). A first visit chooses no command; a command
// opened for the first time has an empty form.

import { api } from "../../api.js";
import { fold } from "../../format.js";
import { useEffect, useState } from "../../html.js";
import { describeError } from "../../labels/errors.js";
import { groupTitle } from "../../labels/groups.js";
import { commandEntry, fieldModel } from "../../forms/model.js";

/** The key of the section's inputs. */
export const SECTION = "commands";

/**
 * The paths of commands before 0.11.1 (old: current, the words joined by "/"), which
 * published addresses still name: a permanent alias (plan 2026-12-02-english-identifiers,
 * E4, E16), read as the command and replaced in the address, never written or offered.
 */
export const PATH_ALIASES = Object.freeze({ "precip/hietogram": "precip/hyetograph" });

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
 * The inputs of a first visit: no command chosen.
 *
 * @returns {{command: string|null, group: string, query: string, values: object}} the state
 */
export function initialState() {
  return { command: null, group: "", query: "", values: {} };
}

/**
 * The group of a command: the first word of its name.
 *
 * @param {string} name e.g. "uh nash"
 * @returns {string} e.g. "uh"
 */
function groupOf(name) {
  return String(name).split(" ")[0];
}

/**
 * The groups of the list, in catalog order, each with its Polish title and commands.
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
