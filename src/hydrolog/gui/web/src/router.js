// The route lives in the hash, relative to the page, so it survives any prefix the GUI is
// mounted at: "#commands" opens a section, "#commands/uh/nash" a section with a path
// (here the command uh nash). The sections' ids were Polish before 0.11.1: an old id is a
// permanent alias of its section (plan 2026-12-02-english-identifiers, E4), read as the
// section and replaced in the address by the current id without a new history entry.

import { useLayoutEffect, useState } from "./html.js";

/** The sections in the order of the rail. */
export const SECTION_ORDER = Object.freeze([
  "hydrograph",
  "network",
  "statistics",
  "calculators",
  "commands",
]);

/**
 * The ids of the sections before 0.11.1 (old: current), which published addresses still
 * name. An alias is read, never written or offered in a link, and never removed.
 */
export const SECTION_ALIASES = Object.freeze({
  hydrogram: "hydrograph",
  siec: "network",
  statystyka: "statistics",
  kalkulatory: "calculators",
  polecenia: "commands",
});

/**
 * A part of a hash decoded; a broken escape stays as it is.
 *
 * @param {string} part e.g. "a%20b"
 * @returns {string} e.g. "a b"
 */
function decoded(part) {
  try {
    return decodeURIComponent(part);
  } catch {
    return part;
  }
}

/**
 * The current id of a section's id, an old one (SECTION_ALIASES) included.
 *
 * @param {string} section a section's id
 * @returns {string} the current id; any other text as it is
 */
function currentId(section) {
  return Object.hasOwn(SECTION_ALIASES, section) ? SECTION_ALIASES[section] : section;
}

/**
 * Read a route from a hash; a section's old id gives the section.
 *
 * @param {string} hash e.g. "#commands/uh/nash"
 * @returns {{section: string, path: string[]}} the section ("" when none) and the path
 */
export function parseHash(hash) {
  const [section = "", ...path] = String(hash || "")
    .replace(/^#/, "")
    .split("/")
    .map(decoded);
  return { section: currentId(section), path: path.filter(Boolean) };
}

/**
 * The hash of a route that names its section by an old id, with the current id.
 *
 * @param {string} hash e.g. "#siec/W3"
 * @returns {string|null} e.g. "#network/W3" (the path as written); null when the hash
 *   names no old id
 */
export function aliasTarget(hash) {
  const [section, ...path] = String(hash || "")
    .replace(/^#/, "")
    .split("/");
  const id = decoded(section);
  return currentId(id) === id ? null : `#${[encodeURIComponent(currentId(id)), ...path].join("/")}`;
}

/**
 * Write a route as a hash.
 *
 * @param {string} section the section's id
 * @param {string[]} [path] further parts
 * @returns {string} e.g. "#commands/uh/nash"
 */
export function routeHash(section, path = []) {
  return `#${[section, ...path].map(encodeURIComponent).join("/")}`;
}

/**
 * Go to a route.
 *
 * @param {string} section the section's id
 * @param {string[]} [path] further parts
 * @param {{replace?: boolean}} [how] replace the history entry instead of adding one
 */
export function navigate(section, path = [], how = {}) {
  const hash = routeHash(section, path);
  if (window.location.hash === hash) return;
  if (how.replace) {
    window.history.replaceState(window.history.state, "", hash);
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  } else {
    window.location.hash = hash;
  }
}

/** Replace an address that names its section by an old id (aliasTarget) in the history. */
function replaceAlias() {
  const target = aliasTarget(window.location.hash);
  if (target !== null) window.history.replaceState(window.history.state, "", target);
}

/**
 * The current route, updated on every hash change; an address with a section's old id is
 * replaced by the current one first.
 *
 * @returns {{section: string, path: string[]}} the route
 */
export function useRoute() {
  const [route, setRoute] = useState(() => parseHash(window.location.hash));
  useLayoutEffect(() => {
    replaceAlias();
    const update = () => {
      replaceAlias();
      setRoute(parseHash(window.location.hash));
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}
