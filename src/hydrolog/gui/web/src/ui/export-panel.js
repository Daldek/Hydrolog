// Exports of a result (plan D14):
//   html`<${ExportPanel} spec=${{content, subject, csv: () => text, json: () => obj,
//                               chart: () => svg, cli: {command, options},
//                               report: {command, options}, print, lines}} />`
// The files are named by Nogat DEV-19.21 (fileName): `hydrolog_<content>_<subject>`, the
// content an English word of the section ("hydrograph", "quantiles", the command
// "tc-kirpich"), the subject a person's text reduced by the kit's nameSlug, none when
// empty; the JSON is `<content>-result`, the report `hydrolog_report_<subject>.md`.
// Every file is made in the browser and saved with downloadBlob: CSV and JSON from the
// result, PNG from the chart as shown (the kit's `toPng`, nogat-chart.js: the range shown,
// without the readout), the Markdown report from `report
// generate` run with the result's options and no `output` (the server writes no file: the
// report comes back as the result's `markdown`). The command line is the canonical one of
// the options (api.format, debounced), wrapped at " --" for display and copied as shown;
// Python and MCP show the same options. `print: true` adds „Raport do druku”, the print
// view of css/print.css (print.js). `lines`, the providers' lines of the result
// (attribution.js, Nogat DEV-20.5), go into the CSV as its two trailing columns and under
// the PNG's chart; the JSON has them already, and the report gets them from the option
// `attribution` of the result's options.

import { api, downloadBlob } from "../api.js";
import { csvWithLines, footerLines } from "../attribution.js";
import { nameSlug } from "../../nogat/nogat-handoff.js";
import { toPng } from "../../nogat/nogat-chart.js";
import { html, useEffect, useState } from "../html.js";
import { common, t } from "../labels/common.js";
import { describeError } from "../labels/errors.js";
import { exportLabels as texts } from "../labels/exports.js";
import { printView } from "../print.js";
import { programTitle, splitName } from "../programs.js";
import { Seg } from "./seg.js";
import { toast } from "./toast.js";

/** Delay of the command line after the last change [ms]. */
export const LINE_DELAY_MS = 300;

/**
 * The name of a file the GUI names for the person (Nogat DEV-19.21):
 * `hydrolog_<content>[_<qualifier>…].<extension>`, an empty qualifier left out. A person's
 * text goes in through nameSlug, an identifier as it is.
 *
 * @param {string} content what the file holds, English words joined by "-", e.g. "hydrograph"
 * @param {string[]} qualifiers what tells two such files apart, e.g. ["kamiennik-swierzawa"]
 * @param {string} extension e.g. "csv"
 * @returns {string} e.g. "hydrolog_hydrograph_kamiennik-swierzawa.csv"
 */
export function fileName(content, qualifiers, extension) {
  return `${["hydrolog", content, ...qualifiers.filter(Boolean)].join("_")}.${extension}`;
}

/**
 * The base of the name of a file named after a subject (a received hand-off's network):
 * characters a file system refuses replaced by "-".
 *
 * @param {string} subject e.g. "Kamiennik — Świerzawa"
 * @returns {string} the base of the file name
 */
export function fileBase(subject) {
  const base = String(subject || "")
    .replace(/[\\/:*?"<>|\u0000-\u001f]+/g, "-")
    .replace(/\s+/g, " ")
    .trim();
  return base || "hydrolog";
}

/**
 * Copy a text to the clipboard (a hidden text area where the Clipboard API is missing).
 *
 * @param {string} text the text
 * @returns {Promise<void>} resolves when copied
 */
export function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
  return new Promise((resolve, reject) => {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.className = "offscreen";
    document.body.append(area);
    area.select();
    let done = false;
    try {
      done = document.execCommand("copy");
    } catch {
      done = false;
    }
    area.remove();
    if (done) resolve();
    else reject(new Error("copy"));
  });
}

/**
 * Wrap a command line for display: a break with " \" before an option ("--") outside
 * quotes, when the line grows longer than `width`.
 *
 * @param {string} line the line
 * @param {number} [width=50] the longest line (the panel Wyniki's width at 400 px)
 * @returns {string} the wrapped line; joined, it runs in a POSIX shell as it is
 */
export function wrapLine(line, width = 50) {
  const parts = [];
  let current = "";
  let quote = null;
  const text = String(line || "");
  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    if (quote) {
      if (char === quote) quote = null;
    } else if (char === "'" || char === '"') {
      quote = char;
    } else if (char === " " && text.startsWith("--", index + 1)) {
      parts.push(current);
      current = "";
      continue;
    }
    current += char;
  }
  parts.push(current);
  const lines = [];
  let row = "";
  for (const part of parts) {
    if (row && row.length + 1 + part.length > width) {
      lines.push(row);
      row = part;
    } else {
      row = row ? `${row} ${part}` : part;
    }
  }
  if (row) lines.push(row);
  return lines.join(" \\\n  ");
}

/**
 * A value as a Python literal.
 *
 * @param {unknown} value a JSON value
 * @returns {string} the literal
 */
function pythonValue(value) {
  if (value === null || value === undefined) return "None";
  if (value === true) return "True";
  if (value === false) return "False";
  if (Array.isArray(value)) return `[${value.map(pythonValue).join(", ")}]`;
  if (typeof value === "object") {
    return `{${Object.entries(value)
      .map(([key, item]) => `${JSON.stringify(key)}: ${pythonValue(item)}`)
      .join(", ")}}`;
  }
  return JSON.stringify(value);
}

/**
 * The call in Python: the program's run_command with keyword options.
 *
 * @param {string} command the page's name of the command
 * @param {object} options the options as shown
 * @returns {string} the code
 */
function pythonCall(command, options) {
  const { program, command: name } = splitName(command);
  const parts = [JSON.stringify(name), ...Object.entries(options).map(([key, value]) => `${key}=${pythonValue(value)}`)];
  const lines = [];
  let row = "";
  for (const part of parts) {
    const piece = `${part},`;
    if (row && row.length + 1 + piece.length > 72) {
      lines.push(row);
      row = piece;
    } else {
      row = row ? `${row} ${piece}` : piece;
    }
  }
  if (row) lines.push(row);
  return `import ${program}\n\nresult = ${program}.run_command(\n${lines.map((item) => `    ${item}`).join("\n")}\n)`;
}

/**
 * The call through MCP: the tool's name (the command's operation id) and its arguments.
 *
 * @param {string} command the page's name of the command
 * @param {object} options the options as shown
 * @returns {string} the tool and the JSON arguments
 */
function mcpCall(command, options) {
  const { program, command: name } = splitName(command);
  const tool = `${program}_${name.trim().replace(/[\s-]+/g, "_")}`;
  return `${t(texts.call.tool, { tool })}\n${JSON.stringify(options, null, 1).replace(/\n\s*/g, " ")}`;
}

/**
 * The call of a result: the command line, Python or MCP, with a copy button.
 *
 * @param {{command: string, options: object, title?: boolean}} props the command, the
 *   options sent, and whether to show the block's heading
 * @returns {object} the block
 */
export function CommandLine({ command, options, title = true }) {
  const [view, setView] = useState("cli");
  const [line, setLine] = useState(null);
  const [problem, setProblem] = useState(null);
  const key = JSON.stringify([command, options]);
  useEffect(() => {
    if (!command) return undefined;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api
        .format(command, options, { signal: controller.signal })
        .then((text) => {
          setLine(text);
          setProblem(null);
        })
        .catch((error) => {
          if (error && error.name === "AbortError") return;
          setProblem(t(texts.call.failed, { message: error.doc ? describeError(error.doc).text : String(error) }));
        });
    }, LINE_DELAY_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [key]);
  let text = "";
  if (view === "cli") text = line ? wrapLine(line) : "";
  else if (view === "py") text = pythonCall(command, options);
  else text = mcpCall(command, options);
  const copy = () =>
    copyText(text).then(
      () => toast(common.copied),
      () => toast(common.copyFailed, "bad"),
    );
  return html`
    ${title ? html`<h3 class="group-title">${texts.call.title}</h3>` : null}
    <div class="cli">
      <div class="cli-head">
        <${Seg}
          items=${[
            { value: "cli", label: texts.call.cli },
            { value: "py", label: texts.call.python },
            { value: "mcp", label: texts.call.mcp },
          ]}
          value=${view}
          onChange=${setView}
          label=${texts.call.interfaces}
          tiny=${true}
        />
        <button class="btn sm ghost icon" type="button" aria-label=${texts.call.copy} title=${texts.call.copy} disabled=${!text} onClick=${copy}>
          <svg viewBox="0 0 20 20" aria-hidden="true"><rect x="7" y="7" width="10" height="10" rx="2" /><path d="M13 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2" /></svg>
        </button>
      </div>
      <pre class="code" data-view=${view} aria-live="polite">${text || (view === "cli" ? problem || texts.call.pending : "")}</pre>
    </div>
  `;
}

/**
 * The title of the JSON export: the schema of the envelope and the program that gave it.
 *
 * @param {{schema?: string, tool?: string}} envelope the envelope exported
 * @returns {string} e.g. „Dokument wyniku statystyk-result/1, jak go zwrócił Statystyk”
 */
function jsonTitle(envelope) {
  return t(texts.json.title, { schema: envelope.schema, program: programTitle(envelope.tool) });
}

/**
 * The export buttons: CSV, JSON, PNG, the Markdown report and the print view; the CSV and
 * the PNG carry the spec's `lines`. The files are `hydrolog_<content>_<subject>.csv` and
 * `.png`, `hydrolog_<content>-result_<subject>.json` and `hydrolog_report_<subject>.md`.
 *
 * @param {{spec: object}} props the export spec
 * @returns {object} the buttons
 */
export function ExportButtons({ spec }) {
  const part = nameSlug(spec.subject);
  const [busy, setBusy] = useState(false);
  const saveCsv = () => {
    const name = fileName(spec.content, [part], "csv");
    downloadBlob(new Blob([csvWithLines(spec.csv(), spec.lines || null)], { type: "text/csv;charset=utf-8" }), name);
    toast(t(texts.saved, { name }));
  };
  const saveJson = () => {
    const name = fileName(`${spec.content}-result`, [part], "json");
    downloadBlob(new Blob([`${JSON.stringify(spec.json(), null, 2)}\n`], { type: "application/json" }), name);
    toast(t(texts.saved, { name }));
  };
  const savePng = async () => {
    const svg = spec.chart();
    if (!svg) return;
    try {
      const blob = await toPng(svg, { scale: 2, footer: footerLines(spec.lines || null) });
      const name = fileName(spec.content, [part], "png");
      downloadBlob(blob, name);
      toast(t(texts.saved, { name }));
    } catch (error) {
      toast(t(texts.pngFailed, { message: String((error && error.message) || error) }), "bad");
    }
  };
  const makeReport = async () => {
    const name = fileName("report", [part], "md");
    setBusy(true);
    try {
      const envelope = await api.run(spec.report.command, spec.report.options, { channel: "report" });
      if (envelope.status === "ok") {
        downloadBlob(new Blob([envelope.result.markdown], { type: "text/markdown;charset=utf-8" }), name);
        toast(t(texts.saved, { name }));
      }
    } catch (error) {
      toast(error.doc ? describeError(error.doc).text : String(error), "bad");
    } finally {
      setBusy(false);
    }
  };
  return html`
    <div class="btn-row export-row">
      ${spec.csv
        ? html`<button class="btn" type="button" title=${texts.csv.title} onClick=${saveCsv}><span class="fmt">${texts.csv.format}</span>${texts.csv.label}</button>`
        : null}
      ${spec.json
        ? html`<button class="btn" type="button" title=${jsonTitle(spec.json())} onClick=${saveJson}><span class="fmt">${texts.json.format}</span>${texts.json.label}</button>`
        : null}
      ${spec.chart
        ? html`<button class="btn" type="button" title=${texts.png.title} onClick=${savePng}><span class="fmt">${texts.png.format}</span>${texts.png.label}</button>`
        : null}
      ${spec.report
        ? html`<button class="btn" type="button" title=${texts.report.title} disabled=${busy} onClick=${makeReport}><span class="fmt">${texts.report.format}</span>${texts.report.label}</button>`
        : null}
      ${spec.print
        ? html`<button class="btn" type="button" title=${texts.print.title} onClick=${printView}><span class="fmt">${texts.print.format}</span>${texts.print.label}</button>`
        : null}
    </div>
  `;
}

/**
 * The export panel of a result.
 *
 * @param {{spec: {content: string, subject?: string, csv?: () => string, json?: () => object,
 *   chart?: () => SVGSVGElement|null, cli?: {command: string, options: object},
 *   report?: {command: string, options: object}, print?: boolean,
 *   lines?: {attribution: string[], terms_notice: string[]}}}} props the export spec
 * @returns {object} the panel
 */
export function ExportPanel({ spec }) {
  return html`
    <div class="export-panel">
      ${spec.cli ? html`<${CommandLine} command=${spec.cli.command} options=${spec.cli.options} />` : null}
      <${ExportButtons} spec=${spec} />
    </div>
  `;
}
