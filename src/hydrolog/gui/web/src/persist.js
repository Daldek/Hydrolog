// Inputs kept in the browser between visits: one localStorage key per section,
// "hydrolog-gui/<section>/1", holding inputs only (no results). A missing key is a first
// visit, which starts empty (no section opens an example); „Wyczyść” removes the key.
// Every stored shape is version 1 until the first release (Nogat REL-1.4). The sections'
// ids were Polish before 0.11.1 (plan 2026-12-02-english-identifiers, E1): the key of a
// section's old id moves to the key of its id at the first read, with the names the
// section reads since renamed in its value (RENAMED_NAMES).

import { useCallback, useEffect, useRef, useState } from "./html.js";

/** The id of each section before 0.11.1 (section: old id), the name of its older keys. */
const EARLIER_IDS = Object.freeze({
  hydrograph: "hydrogram",
  network: "siec",
  statistics: "statystyka",
  calculators: "kalkulatory",
  commands: "polecenia",
});

/**
 * The highest version of a section's stored shape before Nogat REL-1.4 set every id to 1,
 * by the section's old id (EARLIER_IDS): its key holds the current shape and moves to
 * version 1; a lower key above 1 held an older shape (Hydrogram zlewni's five steps with
 * the shipped example, the stored examples of 2026-11-04, Statystyka's one distribution
 * and fit method a run, Sieć's rainfall of the schema's form), and so did the key of
 * version 1 beside it, so neither is read.
 */
const BEFORE = Object.freeze({ hydrogram: 2, siec: 3, statystyka: 3, kalkulatory: 2, polecenia: 2 });

/**
 * The names a value stored before 0.11.1 holds that the sections read under another one
 * since (plan 2026-12-02-english-identifiers, E16): the option `hietogram_type` and the
 * command `precip hietogram` (old: new).
 */
const RENAMED_NAMES = Object.freeze({ hietogram_type: "hyetograph_type", "precip hietogram": "precip hyetograph" });

/**
 * The storage key of a section's inputs.
 *
 * @param {string} name section or part ("commands", "layout")
 * @returns {string} "hydrolog-gui/<name>/1"
 */
export function storageKey(name) {
  return `hydrolog-gui/${name}/1`;
}

/**
 * A stored value with the names of RENAMED_NAMES renamed: an object's key (the new name
 * wins when the object holds both), a value that is one of them, and one of them in quotes
 * inside a text (the keys a section keeps of its inputs, a hand-off's or a rainfall's, are
 * JSON texts compared with those it computes now).
 *
 * @param {unknown} value a value read from storage (JSON)
 * @returns {unknown} the value with the new names
 */
function renamedNames(value) {
  if (Array.isArray(value)) return value.map(renamedNames);
  if (typeof value === "string") {
    if (Object.hasOwn(RENAMED_NAMES, value)) return RENAMED_NAMES[value];
    let text = value;
    for (const [old, name] of Object.entries(RENAMED_NAMES)) text = text.replaceAll(`"${old}"`, `"${name}"`);
    return text;
  }
  if (!value || typeof value !== "object") return value;
  const renamed = {};
  for (const [key, item] of Object.entries(value)) {
    const name = Object.hasOwn(RENAMED_NAMES, key) ? RENAMED_NAMES[key] : key;
    if (name !== key && Object.hasOwn(value, name)) continue;
    renamed[name] = renamedNames(item);
  }
  return renamed;
}

/**
 * Move a section's inputs stored under its id before 0.11.1 (EARLIER_IDS) to its key:
 * first the keys of that id before Nogat REL-1.4 to its version 1 (older shapes removed),
 * then that key to the section's own with the names of RENAMED_NAMES renamed. The
 * section's own key, when it is already there, wins; the old keys are removed either
 * way. Storage errors reach the caller.
 *
 * @param {string} name section or part
 */
function moveEarlier(name) {
  if (!Object.hasOwn(EARLIER_IDS, name)) return;
  const old = EARLIER_IDS[name];
  const storage = window.localStorage;
  const earlier = [];
  for (let version = 2; version <= BEFORE[old]; version += 1) earlier.push(`hydrolog-gui/${old}/${version}`);
  if (earlier.some((key) => storage.getItem(key) !== null)) {
    const current = storage.getItem(earlier[earlier.length - 1]);
    if (current === null) storage.removeItem(storageKey(old));
    else storage.setItem(storageKey(old), current);
    for (const key of earlier) storage.removeItem(key);
  }
  const text = storage.getItem(storageKey(old));
  if (text === null) return;
  if (storage.getItem(storageKey(name)) === null) {
    let moved = text;
    try {
      moved = JSON.stringify(renamedNames(JSON.parse(text)));
    } catch {
      // Not JSON: moved as it is, and read as no inputs (loadState)
    }
    storage.setItem(storageKey(name), moved);
  }
  storage.removeItem(storageKey(old));
}

/**
 * Read stored inputs.
 *
 * @template T
 * @param {string} name section or part
 * @param {T} [fallback] what a first visit (or unreadable data) gives
 * @returns {T} the stored value or the fallback
 */
export function loadState(name, fallback = undefined) {
  try {
    moveEarlier(name);
    const text = window.localStorage.getItem(storageKey(name));
    return text === null ? fallback : JSON.parse(text);
  } catch {
    return fallback;
  }
}

/**
 * Store inputs; a full or blocked storage is ignored (the page still works).
 *
 * @param {string} name section or part
 * @param {unknown} value JSON-compatible value
 */
export function saveState(name, value) {
  try {
    moveEarlier(name);
    window.localStorage.setItem(storageKey(name), JSON.stringify(value));
  } catch {
    // Private mode or a full storage: the inputs live until the page closes.
  }
}

/**
 * Remove stored inputs.
 *
 * @param {string} name section or part
 */
export function clearState(name) {
  try {
    moveEarlier(name);
    window.localStorage.removeItem(storageKey(name));
  } catch {
    // Nothing stored or storage blocked.
  }
}

/**
 * State of a component that is stored under the section's key after every change.
 *
 * @template T
 * @param {string} name section or part
 * @param {() => T} initial the value of a first visit
 * @returns {[T, (next: T | ((old: T) => T)) => void, () => void, boolean]} the value, its
 *   setter, a reset to the first-visit value (the key removed), and whether the value was
 *   read from storage
 */
export function usePersistentState(name, initial) {
  const fromStorage = useRef(null);
  const [value, setValue] = useState(() => {
    const stored = loadState(name);
    fromStorage.current = stored !== undefined;
    return stored !== undefined ? stored : initial();
  });
  const skipSave = useRef(false);
  useEffect(() => {
    if (skipSave.current) {
      skipSave.current = false;
      return;
    }
    saveState(name, value);
  }, [name, value]);
  const reset = useCallback(() => {
    clearState(name);
    skipSave.current = true;
    setValue(initial());
  }, [name, initial]);
  return [value, setValue, reset, fromStorage.current];
}
