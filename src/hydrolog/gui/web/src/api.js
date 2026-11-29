// Client of `hydrolog server` (ADR-0075, the Latarnik plan's G4): every computation is a
// call of the catalog's route `api/v1/<group>/<verb>` (a GET with the options in the
// query, or a POST with them as a JSON object, as the command's `rest` says), answered
// with the hydrolog-result/1 envelope; an error is a problem document that is also
// hydrolog-error/1, its title in Polish (Accept-Language). Every URL is relative to the
// page (document.baseURI), so the GUI works at "/" and under any prefix a host mounts it
// at. Beside the API the page reads its own routes: api/terms (the regulamin, the
// operator's address, the deployment's GUIs), api/feedback, api/stats and schemas/.
//
// Nothing of the person's is kept on the server: no session, no uploaded file, no
// output written there. The page reads a file in the browser and sends its data inline;
// what it saves it builds itself (downloadBlob).

import { commandLine } from "./command-line.js";
import { errorTitleForStatus } from "./labels/errors.js";

/** The base of the API's routes, relative to the page. */
const API = "api/v1/";

/** The schema of a command's answer. */
const RESULT_SCHEMA = "hydrolog-result/1";

/** Commands the GUI does not offer: a server in the server, server settings, the guides
 * and the batch, whose calls would reach the commands left out here. */
const EXCLUDED = new Set(["gui serve", "config show", "commands guide", "commands batch"]);

/** Groups the GUI does not offer: the views it reads for itself. */
const EXCLUDED_GROUPS = new Set(["view"]);

/** The notice of a run that a newer run of its channel replaced. */
const SUPERSEDED = Object.freeze({ level: "info", code: "superseded", message: "A newer run of the same channel replaced this one." });

/** The run in flight of each channel: what replaces it. */
const channels = new Map();

/**
 * A failed request: the HTTP status (0 when the server was not reached) and the
 * hydrolog-error/1 document of the answer (a stand-in when the answer had none).
 */
export class ApiError extends Error {
  /**
   * @param {number} status HTTP status, 0 without an answer
   * @param {{code: string, title?: string, message?: string, details?: object}} doc the error
   */
  constructor(status, doc) {
    super(doc.message || doc.title || `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.doc = doc;
  }
}

/**
 * Resolve a path against the page.
 *
 * @param {string} path relative path, e.g. "api/v1/server"
 * @returns {string} the absolute URL
 */
function resolve(path) {
  return new URL(path, document.baseURI).href;
}

/**
 * The URL path of a command: "route level-pool" gives "route/level-pool".
 *
 * @param {string} name the command's name, "<group> <verb>"
 * @returns {string} "<group>/<verb>", each part percent-encoded
 */
function commandPath(name) {
  const words = String(name).trim().split(/\s+/);
  if (words.length !== 2) throw new TypeError(`Not a command name: ${name}`);
  return words.map(encodeURIComponent).join("/");
}

/**
 * Read a JSON body, or null when the answer is not JSON.
 *
 * @param {Response} response the answer
 * @returns {Promise<any>} the document or null
 */
async function readJson(response) {
  const type = response.headers.get("Content-Type") || "";
  if (!type.includes("json")) return null;
  try {
    return await response.json();
  } catch {
    return null;
  }
}

/**
 * Send a request; a non-2xx answer throws ApiError, an aborted one the AbortError.
 *
 * @param {string} method HTTP method
 * @param {string} path relative path
 * @param {{json?: unknown, signal?: AbortSignal, keepalive?: boolean, stored?: boolean}}
 *   [init] the JSON body, a signal, whether it may outlive the page, and whether the
 *   browser may answer it from its cache (a GET of the API, which says how long)
 * @returns {Promise<Response>} the successful answer
 */
async function request(method, path, init = {}) {
  const headers = { "Accept-Language": "pl" };
  let body;
  if (init.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(init.json);
  }
  let response;
  try {
    response = await fetch(resolve(path), {
      method,
      body,
      headers,
      signal: init.signal,
      keepalive: Boolean(init.keepalive),
      cache: init.stored ? "default" : "no-store",
    });
  } catch (error) {
    if (error && error.name === "AbortError") throw error;
    throw new ApiError(0, {
      code: "network_error",
      title: errorTitleForStatus(0),
      message: String((error && error.message) || error),
    });
  }
  if (!response.ok) {
    const doc = await readJson(response);
    throw new ApiError(
      response.status,
      doc && typeof doc.code === "string"
        ? doc
        : { code: "http_error", title: errorTitleForStatus(response.status), message: `HTTP ${response.status}` },
    );
  }
  return response;
}

/**
 * GET a JSON document the browser may keep as long as the server says.
 *
 * @param {string} path relative path
 * @returns {Promise<any>} the document
 */
async function getJson(path) {
  return (await request("GET", path, { stored: true })).json();
}

/**
 * Save a blob on the person's disk as a download, and count the download (DEV-15.11):
 * every file the page saves goes through here.
 *
 * @param {Blob} blob the content
 * @param {string} name the file name
 */
export function downloadBlob(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.hidden = true;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  api.count("download");
}

/** Documents that do not change while the server runs, fetched once. */
const cache = new Map();

/**
 * Fetch a document once; a failed fetch is not kept, so the next call tries again.
 *
 * @param {string} key the document's key
 * @param {() => Promise<any>} fetcher what fetches it
 * @returns {Promise<any>} the document
 */
function cached(key, fetcher) {
  let found = cache.get(key);
  if (!found) {
    found = fetcher();
    cache.set(key, found);
    found.catch(() => cache.delete(key));
  }
  return found;
}

/**
 * The whole command list of the server (hydrolog-command-list/1 of `commands list`,
 * every page of it), each entry with its `rest` (null: not served).
 *
 * @returns {Promise<{schema: string, commands: object[]}>} the list
 */
function catalog() {
  return cached("commands list", async () => {
    let envelope = await getJson(`${API}commands/list`);
    const list = { ...envelope.result, commands: [...envelope.result.commands] };
    while (envelope.page && envelope.page.next_cursor) {
      envelope = await getJson(`${API}commands/list?cursor=${encodeURIComponent(envelope.page.next_cursor)}`);
      list.commands.push(...envelope.result.commands);
    }
    return list;
  });
}

/**
 * The route of a command: its `rest` in the command list.
 *
 * @param {string} name "<group> <verb>"
 * @returns {Promise<{method: string, path: string, key: boolean}|null>} the route, null
 *   for a command the server does not serve
 */
async function routeOf(name) {
  const entry = (await catalog()).commands.find((command) => command.name === name);
  if (!entry) {
    throw new ApiError(404, { code: "not_found", title: errorTitleForStatus(404), message: `No command '${name}'`, details: { command: name } });
  }
  return entry.rest || null;
}

/**
 * The query of a GET: each given option as text (a boolean "true" or "false").
 *
 * @param {object} options the options
 * @returns {string} "?name=value&…", or "" without options
 */
function queryOf(options) {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(options || {})) {
    if (value === null || value === undefined) continue;
    query.set(name, String(value));
  }
  const text = query.toString();
  return text ? `?${text}` : "";
}

/**
 * The cancelled envelope of a run a newer run of its channel replaced (AGI-4.2).
 *
 * @param {string} name the command
 * @param {boolean} check whether it was a plan
 * @returns {object} the hydrolog-result/1 envelope with the notice `superseded`
 */
function superseded(name, check) {
  return { schema: RESULT_SCHEMA, tool: "hydrolog", command: name, check, status: "cancelled", result: null, notices: [{ ...SUPERSEDED }] };
}

/** The API of the GUI, every call relative to the page. */
export const api = {
  /**
   * The server's description (nogat-server/1 of GET api/v1/server): its version, its
   * GUI, its regulamin.
   *
   * @returns {Promise<{schema: string, services: object[]}>} the document
   */
  server() {
    return cached("server", () => getJson(`${API}server`));
  },

  /**
   * The providers' complete lines and the lines Nogat retired (`view attribution`).
   *
   * @returns {Promise<{providers: object, retired_lines: object}>} the result
   */
  attribution() {
    return cached("view attribution", async () => (await api.run("view attribution", {})).result);
  },

  /**
   * The deployment of the page: the address of the regulamin (null on a GUI that is not
   * public), the operator's e-mail address and the table of the deployment's GUIs.
   *
   * @returns {Promise<{terms: string|null, operator_email: string|null, gui: object|null}>}
   *   the answer of GET api/terms
   */
  async terms() {
    return (await request("GET", "api/terms")).json();
  },

  /**
   * The command list without the commands the GUI leaves out (not served, or not
   * offered: EXCLUDED, EXCLUDED_GROUPS).
   *
   * @returns {Promise<{commands: Array<{name: string, operation_id: string, summary: string, families: string[], read_only: boolean}>}>}
   */
  async commands() {
    const list = await catalog();
    const offered = (command) => command.rest && !EXCLUDED.has(command.name) && !EXCLUDED_GROUPS.has(command.name.split(" ")[0]);
    return { ...list, commands: list.commands.filter(offered) };
  },

  /**
   * One command's catalog document (hydrolog-commands/1 holding that command).
   *
   * @param {string} name "<group> <verb>", e.g. "uh nash"
   * @returns {Promise<{schema: string, commands: object[]}>} the document
   */
  command(name) {
    return cached(`commands schema ${name}`, async () => (await api.run("commands schema", { command: name })).result);
  },

  /**
   * A JSON Schema of Hydrolog, e.g. "hydrolog-network-1.schema.json" (a file of the page).
   *
   * @param {string} file the schema's file name
   * @returns {Promise<object>} the schema
   */
  schema(file) {
    return cached(`schema ${file}`, () => getJson(`schemas/${encodeURIComponent(file)}`));
  },

  /**
   * Run a command at its route; a newer run of the same channel replaces an older one,
   * whose request is dropped and which then ends with the cancelled envelope.
   *
   * @param {string} name "<group> <verb>"
   * @param {object} options the options, never a path (the server refuses it)
   * @param {{channel?: string, check?: boolean, signal?: AbortSignal}} [run] the channel
   *   ("polecenia", "hydrogram", …), plan mode and an abort signal
   * @returns {Promise<object>} the hydrolog-result/1 envelope (status "ok" or "cancelled")
   * @throws {ApiError} with the status and the problem document
   */
  async run(name, options, run = {}) {
    const check = Boolean(run.check);
    const controller = new AbortController();
    const mine = { replaced: false, replace: () => {} };
    mine.replace = () => {
      mine.replaced = true;
      controller.abort();
    };
    if (run.channel) {
      const older = channels.get(run.channel);
      if (older) older.replace();
      channels.set(run.channel, mine);
    }
    if (run.signal) {
      if (run.signal.aborted) controller.abort();
      else run.signal.addEventListener("abort", () => controller.abort(), { once: true });
    }
    try {
      const route = await routeOf(name);
      if (mine.replaced) return superseded(name, check);
      if (run.signal && run.signal.aborted) throw new DOMException("The run was aborted", "AbortError");
      if (!route) {
        throw new ApiError(403, {
          code: "forbidden",
          title: errorTitleForStatus(403),
          message: `The server does not serve '${name}'`,
          details: { reason: "not_served", command: name },
        });
      }
      const path = `${API}${commandPath(name)}`;
      const response =
        route.method === "GET"
          ? await request("GET", `${path}${queryOf(options)}`, { signal: controller.signal, stored: true })
          : await request("POST", `${path}${check ? "?check=true" : ""}`, { json: options || {}, signal: controller.signal });
      return await response.json();
    } catch (error) {
      if (mine.replaced && error && error.name === "AbortError") return superseded(name, check);
      throw error;
    } finally {
      if (run.channel && channels.get(run.channel) === mine) channels.delete(run.channel);
    }
  },

  /**
   * The command line of a call, written in the page (command-line.js).
   *
   * @param {string} name "<group> <verb>"
   * @param {object} options the options as given
   * @param {{signal?: AbortSignal}} [init] an abort signal
   * @returns {Promise<string>} the line, "hydrolog <group> <verb> --option value …"
   */
  async format(name, options, init = {}) {
    const doc = await api.command(name);
    if (init.signal && init.signal.aborted) throw new DOMException("The line was aborted", "AbortError");
    return commandLine(doc.commands[0], options || {});
  },

  /**
   * Send a report of „Zgłoś uwagę”.
   *
   * @param {{message: string, context: {view: string, station: string|null, parameters:
   *   object, app_version: string}}} report the message (1 to 5000 characters) and its
   *   context; any other field is refused (400 validation_error, unknown_field)
   * @returns {Promise<{id: number, status: string}>} the id of the stored report
   * @throws {ApiError} with the status and the hydrolog-error/1 document
   */
  async feedback(report) {
    const response = await request("POST", "api/feedback", { json: report });
    return response.json();
  },

  /**
   * Count an event in the server's anonymous daily totals (DEV-15.11): "download" for a
   * file saved on the person's disk, "station" for a station's series opened. Fire and
   * forget: it never throws and nothing waits for it.
   *
   * @param {"download"|"station"} event the event
   */
  count(event) {
    request("POST", `api/stats/${encodeURIComponent(event)}`, { keepalive: true }).catch(() => {});
  },
};
