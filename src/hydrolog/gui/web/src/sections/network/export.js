// The exports of Sieć (plan D14), every file written in the browser: the hydrograph of the
// chosen node as Hydrolog's own table `hydrolog_node-hydrograph_<id>.csv` (what `route
// network --output-dir` writes: `time_min,discharge_m3s`, every number as Python's repr
// writes it, command-line.js floatRepr, so every `route` command and a hydraulic model
// read it back) and every node's as columns of one table (an `inflows_file` of another
// network), the network's document and the envelope of the last run as JSON, the
// schematic as drawn as PNG, Hydrolog's own schematic, the SVG of the run
// (`include_schematic`: the drawing `--schematic` writes, its footer and lines included),
// and the print view. The CSVs carry the run's providers' lines in their two trailing
// columns as Hydrolog writes them (csv_with_attribution), the document and the PNG the
// network's (Nogat DEV-20.5). The files are named by Nogat DEV-19.21:
// `hydrolog_<content>_<network>[_<node id>]` (namePart, ui/export-panel.js fileName).

import { csvWithLines, footerLines, linesFields, linesOf } from "../../attribution.js";
import { floatRepr } from "../../command-line.js";
import { t } from "../../labels/common.js";
import { exportLabels } from "../../labels/exports.js";
import { network as texts } from "../../labels/network.js";
import { fileName } from "../../ui/export-panel.js";
import { namePart } from "./state.js";

/**
 * A node's hydrograph as Hydrolog's table (Hydrograph.to_table): `time_min,discharge_m3s`,
 * a row per ordinate, comma separated, LF line ends, UTF-8.
 *
 * @param {{times_min: number[], discharge_m3s: number[]}} node a node of the result
 * @returns {string} the CSV text
 */
function nodeCsv(node) {
  const lines = ["time_min,discharge_m3s"];
  node.times_min.forEach((time, index) => lines.push(`${floatRepr(time)},${floatRepr(node.discharge_m3s[index])}`));
  return `${lines.join("\n")}\n`;
}

/**
 * Every node's hydrograph as a column of one table on the union of their times (a node
 * whose hydrograph ended earlier has empty cells there), the numbers as in Hydrolog's
 * tables.
 *
 * @param {object} result hydrolog-route-network/1 with the hydrographs
 * @returns {string} the CSV text: time_min and one column per node, in the order of the
 *   calculation
 */
function networkCsv(result) {
  const byId = new Map((result.nodes || []).map((node) => [node.id, node]));
  const order = (result.order || []).filter((id) => byId.has(id) && Array.isArray(byId.get(id).times_min));
  const key = (time) => Math.round(time * 1e6) / 1e6;
  const times = new Map();
  const columns = order.map((id) => {
    const node = byId.get(id);
    const values = new Map();
    node.times_min.forEach((time, index) => {
      times.set(key(time), time);
      values.set(key(time), node.discharge_m3s[index]);
    });
    return values;
  });
  const sorted = [...times.keys()].sort((a, b) => a - b);
  const quote = (id) => (/[",\n\r]/.test(id) ? `"${id.replace(/"/g, '""')}"` : id);
  const lines = [["time_min", ...order.map(quote)].join(",")];
  for (const at of sorted) {
    lines.push([floatRepr(times.get(at)), ...columns.map((values) => (values.has(at) ? floatRepr(values.get(at)) : ""))].join(","));
  }
  return `${lines.join("\n")}\n`;
}

/**
 * The exports of the section now: what each saves, and whether it can.
 *
 * @param {{state: object, document: object|null, valid: boolean, run: object|null,
 *   selected: string|null, schematicSvg: {current: SVGSVGElement|null}, lines: object|null}}
 *   at the state, the network's document and whether it is complete, the last run, the
 *   chosen node, the drawn schematic and the providers' lines of the network (networkLines)
 * @returns {Array<{id: string, format: string, label: string, title: string,
 *   disabled?: string, text?: () => string, type?: string, name?: string,
 *   svg?: () => SVGSVGElement|null, footer?: string[], print?: boolean}>} the exports
 */
export function exportItems({ state, document, valid, run, selected, schematicSvg, lines = null }) {
  const part = namePart(state);
  const result = run && run.envelope.status === "ok" ? run.envelope.result : null;
  const node = result && selected ? (result.nodes || []).find((item) => item.id === selected) : null;
  const drawing = result && typeof result.schematic_svg === "string" ? result.schematic_svg : null;
  const noRun = texts.exports.afterRun;
  const ran = run ? linesOf(run.envelope) : null;
  return [
    {
      id: "csv-node",
      format: "CSV",
      label: selected ? t(texts.exports.node, { id: selected }) : texts.exports.nodeNone,
      title: texts.exports.nodeTitle,
      disabled: node && Array.isArray(node.times_min) ? null : noRun,
      text: () => csvWithLines(nodeCsv(node), ran),
      type: "text/csv;charset=utf-8",
      name: fileName("node-hydrograph", [part, selected], "csv"),
    },
    {
      id: "csv-all",
      format: "CSV",
      label: texts.exports.all,
      title: texts.exports.allTitle,
      disabled: result ? null : noRun,
      text: () => csvWithLines(networkCsv(result), ran),
      type: "text/csv;charset=utf-8",
      name: fileName("network-nodes", [part], "csv"),
    },
    {
      id: "json-network",
      format: "JSON",
      label: texts.exports.network,
      title: texts.exports.networkTitle,
      disabled: document && valid ? null : texts.exports.invalid,
      text: () => `${JSON.stringify({ ...document, ...linesFields(lines) }, null, 2)}\n`,
      type: "application/json",
      name: fileName("network", [part], "json"),
    },
    {
      id: "json-result",
      format: "JSON",
      label: texts.exports.result,
      title: texts.exports.resultTitle,
      disabled: run ? null : noRun,
      text: () => `${JSON.stringify(run.envelope, null, 2)}\n`,
      type: "application/json",
      name: fileName("network-result", [part], "json"),
    },
    {
      id: "png",
      format: "PNG",
      label: texts.exports.png,
      title: texts.exports.pngTitle,
      disabled: schematicSvg.current ? null : texts.exports.noSchematic,
      svg: () => schematicSvg.current,
      footer: footerLines(lines),
      name: fileName("network-schematic", [part], "png"),
    },
    {
      id: "svg",
      format: "SVG",
      label: texts.exports.svg,
      title: texts.exports.svgTitle,
      disabled: drawing ? null : noRun,
      text: () => drawing,
      type: "image/svg+xml",
      name: fileName("network-schematic", [part], "svg"),
    },
    {
      id: "print",
      format: exportLabels.print.format,
      label: exportLabels.print.label,
      title: exportLabels.print.title,
      print: true,
    },
  ];
}
