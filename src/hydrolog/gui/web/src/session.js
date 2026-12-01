// The page's document, read once at its start and shared by every view: the version of
// the server (nogat-server/1), the complete lines of every provider and the lines Nogat
// retired (the catalog's `view attribution`), and the deployment (api/terms: the
// address of the regulamin, the operator's e-mail address for „Zgłoś uwagę” and the
// table of the deployment's GUIs for the app menu). The page keeps no session on the
// server; the name is the view's.

import { api } from "./api.js";
import { useEffect, useState } from "./html.js";

let session = null;
let pending = null;
const listeners = new Set();

/**
 * The page's document of the three answers.
 *
 * @param {object} server nogat-server/1
 * @param {{providers?: object, retired_lines?: object}} view the result of `view attribution`
 * @param {{terms?: string|null, operator_email?: string|null, gui?: object|null}} deployment
 *   the answer of api/terms
 * @returns {{version: string|null, attribution: object, retired_lines: object, terms:
 *   string|null, operator_email: string|null, gui: object|null}} the document
 */
function documentOf(server, view, deployment) {
  const services = server && Array.isArray(server.services) ? server.services : [];
  const own = services.find((service) => service && service.tool === "hydrolog") || {};
  const object = (value) => (value && typeof value === "object" && !Array.isArray(value) ? value : null);
  return {
    version: typeof own.version === "string" ? own.version : null,
    attribution: object(view && view.providers) || {},
    retired_lines: object(view && view.retired_lines) || {},
    terms: typeof deployment.terms === "string" ? deployment.terms : null,
    operator_email: typeof deployment.operator_email === "string" ? deployment.operator_email : null,
    gui: object(deployment.gui),
  };
}

/**
 * Read the page's document again and tell every view.
 *
 * @returns {Promise<object|null>} the document, the last one (or null) on failure
 */
export function refreshSession() {
  pending = Promise.all([api.server(), api.attribution(), api.terms()])
    .then(([server, view, deployment]) => {
      session = documentOf(server, view, deployment);
      for (const listener of [...listeners]) listener(session);
      return session;
    })
    .catch(() => session)
    .finally(() => {
      pending = null;
    });
  return pending;
}

/**
 * The page's document, read once and shared.
 *
 * @returns {object|null} {version, attribution, retired_lines, terms, operator_email,
 *   gui}, null until it arrives
 */
export function useSession() {
  const [doc, setDoc] = useState(session);
  useEffect(() => {
    listeners.add(setDoc);
    if (!session && !pending) refreshSession();
    return () => listeners.delete(setDoc);
  }, []);
  return doc;
}
