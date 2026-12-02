// The panel „Dane” of Sieć (plan S4, the mockup's steps; plan 2026-11-10-network-editor,
// D7, D10): 1 the network (a new one, its file loaded from the disk or a hand-off
// („Wczytaj z Hydrografa”, which opens every network here), the subcatchments of a
// hand-off added to it („Dodaj zlewnię z Hydrografa”), or saved as a network or a draft;
// its name and description, then its time step and its rainfall, Hydrogram zlewni's step 2
// bound to the network (plan 2026-11-10-network-wizard, D4: „Brak”, PMAXTP, a design
// hyetograph or a series at the network's step); the files it reads, read in the browser),
// 2 its nodes (a list that chooses a node, with each node's peak after „Oblicz sieć”, and
// „Dodaj węzeł”) and 3 the chosen node: where it came from when it came in a hand-off (plan
// 2026-11-10-network-wizard, D9: its own origin in Hydrograf's words of its element, else
// the hand-off's record, the network's origin), its id, description and downstream link,
// and its settings; a subcatchment made from rainfall has its data in its own panel beside
// this one (D1, D2: „Dane zlewni →”). Before a network is open, step 1 alone: a new
// network, what to load, and the guide's worked example. A field that commits (`change`)
// closes its step of the history.

import { num, plural } from "../../format.js";
import { nodeOriginCard } from "../../handoff/mapping.js";
import { HandoffAdd, HandoffImport, HandoffOrigin, OriginCard } from "../../handoff/handoff-panel.js";
import { Component, html, useRef } from "../../html.js";
import { t } from "../../labels/common.js";
import { hydrograph as rainTexts } from "../../labels/hydrograph.js";
import { network as texts } from "../../labels/network.js";
import { EmptyHint } from "../../ui/empty-hint.js";
import { InfoButton } from "../../ui/info-button.js";
import { MenuButton } from "../../ui/menu.js";
import { RainStep, rainWords } from "../hydrograph/rain-step.js";
import { Row } from "../hydrograph/rows.js";
import { checkedValues, hasOwnRainfall, rainRequirements } from "../hydrograph/state.js";
import { descriptionProblem, KINDS, networkLayout } from "./node-model.js";
import { BrowserFile, controlId, DescriptionField, FieldSlot, NodeForm } from "./node-form.js";

/** The prefix of the ids of step 1's controls. */
const NETWORK_PREFIX = "net";

/** The sources of the network's rainfall (plan 2026-11-10-network-wizard, D4). */
const RAIN_KINDS = Object.freeze(["none", "pmaxtp", "design", "series"]);

/**
 * A step of the panel: a numbered, collapsible section.
 *
 * @param {{number: number, title: any, meta?: any, name: string, children: any,
 *   open?: boolean}} props
 * @returns {object} the step
 */
function Step({ number, title, meta, name, children, open = true }) {
  return html`
    <details class=${`step${name === "node" ? " node-step" : ""}`} data-step=${name} open=${open}>
      <summary>
        <span class="step-num">${number}</span>
        <span class="title">${title}</span>
        ${meta ? html`<span class="meta">${meta}</span>` : null}
        <svg class="chev" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 5l4 4 4-4" /></svg>
      </summary>
      <div class="step-body">${children}</div>
    </details>
  `;
}

/**
 * The counts of the network's nodes by kind, in words: „3 zlewnie (25,00 km²), 2 odcinki,
 * 2 złącza, wylot”.
 *
 * @param {object[]} skeleton the structure
 * @param {Map<string, object>} words the nodes' descriptions
 * @returns {string} the summary
 */
export function networkSummary(skeleton, words) {
  const parts = [];
  for (const kind of KINDS) {
    const nodes = skeleton.filter((node) => node.type === kind);
    if (!nodes.length) continue;
    let part = plural(nodes.length, texts.kinds[kind].forms);
    if (kind === "subcatchment") {
      const areas = nodes.map((node) => (words.get(node.id) || {}).area).filter((area) => typeof area === "number");
      if (areas.length) part += ` (${t(texts.meta.area, { area: num(areas.reduce((sum, area) => sum + area, 0), 2) })})`;
    }
    if (kind === "outlet" && nodes.length === 1) part = texts.kinds.outlet.noun;
    parts.push(part);
  }
  return parts.join(", ");
}

/**
 * The note of the last load: the files read, or why a file was refused.
 *
 * @param {{note: {error: boolean, title?: string, lines: string[]}|null}} props the note
 * @returns {object|null} the note
 */
function LoadNote({ note }) {
  if (!note) return null;
  return html`<div class=${note.error ? "form-errors" : "note"} role=${note.error ? "alert" : "status"} data-note="load">
    ${note.error ? html`<strong>${note.title}</strong>` : null}
    ${note.lines.length === 1 && !note.error ? note.lines[0] : html`<ul>${note.lines.map((line) => html`<li>${line}</li>`)}</ul>`}
  </div>`;
}

/**
 * Step 1 before a network is open (a first visit, or after „Wyczyść”): a new network, a
 * hand-off or a network file with the files it reads.
 *
 * @param {{note: object|null, onLoad: (event: Event) => void, onNew: () => void}} props
 *   the note of the last load and the handlers of the file input and of „Nowa sieć”
 * @returns {object} the panel's body
 */
export function EmptyNetwork({ note, onLoad, onNew }) {
  const fileInput = useRef(null);
  return html`
    <div class="steps">
      <${Step} number=${1} name="network" title=${texts.steps.network}>
        <${EmptyHint} text=${texts.file.empty} anchor="example-network" name="network" />
        <div class="btn-row">
          <${NewButton} onNew=${onNew} />
          <${HandoffImport} into="network" />
          <button class="btn sm" type="button" data-action="load" onClick=${() => fileInput.current.click()}>
            <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 14V4M6 8l4-4 4 4M4 16h12" /></svg>
            ${texts.file.load}
          </button>
          <input ref=${fileInput} type="file" multiple hidden data-input="network" onChange=${onLoad} />
        </div>
        <${LoadNote} note=${note} />
      </${Step}>
    </div>
  `;
}

/**
 * „Nowa sieć” (D10): an empty network to build on the canvas.
 *
 * @param {{onNew: () => void}} props the handler
 * @returns {object} the button
 */
function NewButton({ onNew }) {
  return html`<button class="btn sm" type="button" data-action="new" title=${texts.file.newTitle} onClick=${onNew}>
    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3h7l3 3v11H5z" /><path d="M10 8v6M7 11h6" /></svg>
    ${texts.file.newNetwork}
  </button>`;
}

/**
 * Step 1: the network.
 *
 * @param {object} props see DataPanel
 * @returns {object} the step
 */
function NetworkStep({ state, forms, problems, summary, files, note, actions, pmaxtp, onNetwork, onRun, onLoad, onCompanions, onSave, onNew, canSave, complete }) {
  const fileInput = useRef(null);
  const companions = useRef(null);
  const layout = networkLayout(forms);
  const prefix = NETWORK_PREFIX;
  const network = state.network;
  const set = (key, value) => onNetwork({ ...network, [key]: value });
  const render = (slot) => html`<${FieldSlot} key=${slot.key} slot=${slot} values=${network} problems=${problems} prefix=${prefix} onValue=${set} />`;
  const values = checkedValues(network);
  const valuesField = forms.rain.options.fields.find((field) => field.name === "values") || null;
  const name = (state.source && state.source.name) || "";
  const { ratings, inflows } = files.use;
  const needsInflows = inflows.nodes.length > 0;
  const showInflows = needsInflows || Boolean(state.inflowsFile);
  return html`
    <div class="handoff network-file" data-network-file=${name}>
      <svg class="file-ico" viewBox="0 0 20 20" aria-hidden="true"><path d="M5 3h7l3 3v11H5z" /><path d="M12 3v3h3" /></svg>
      <div>
        <strong>${name}</strong>: ${texts.file.document} <code>hydrolog-network/1</code>
        <span class="muted">${summary}</span>
      </div>
    </div>
    ${state.source && state.source.handoff ? html`<${HandoffOrigin} received=${state.source.handoff} small=${true} />` : null}
    <div class="btn-row">
      <${NewButton} onNew=${onNew} />
      <${HandoffImport} into="network" />
      <${HandoffAdd} onAdd=${actions.addHandoff} />
      <button class="btn sm" type="button" data-action="load" onClick=${() => fileInput.current.click()}>
        <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 14V4M6 8l4-4 4 4M4 16h12" /></svg>
        ${texts.file.load}
      </button>
      <input ref=${fileInput} type="file" multiple hidden data-input="network" onChange=${onLoad} />
      <button class="btn sm ghost" type="button" data-action="companions" title=${texts.file.companionsTitle} onClick=${() => companions.current.click()}>${texts.file.companions}</button>
      <input ref=${companions} type="file" multiple hidden data-input="companions" onChange=${onCompanions} />
      <button
        class="btn sm ghost"
        type="button"
        data-action="save"
        data-draft=${complete ? "false" : "true"}
        title=${complete ? texts.file.saveTitle : texts.file.draftTitle}
        disabled=${!canSave}
        onClick=${onSave}
      >
        ${complete ? texts.file.save : texts.file.draft}
      </button>
    </div>
    <${LoadNote} note=${note} />
    <p class="note">${texts.file.structure}</p>
    ${layout.slots.filter((slot) => slot.key === "name").map(render)}
    <${DescriptionField}
      id=${controlId(prefix, "description")}
      label=${texts.form.networkDescription}
      value=${network.description}
      error=${problems.description || descriptionProblem(network.description)}
      onInput=${(text) => set("description", text)}
    />
    <div class="form">
      <${Row}
        prefix=${prefix}
        name="timestep_min"
        value=${network.timestep_min}
        error=${problems.timestep_min}
        onInput=${(text) => set("timestep_min", text)}
        placeholder="5"
        info=${html`<${InfoButton} id="rain-timestep" values=${values} />`}
      />
    </div>
    <p class="note">${texts.form.networkStep}</p>
    ${layout.slots.filter((slot) => slot.key !== "name" && slot.key !== "timestep_min").map(render)}
    <${RainStep}
      prefix=${prefix}
      title=${texts.form.networkRainfall}
      kinds=${RAIN_KINDS}
      inputs=${network}
      errors=${problems}
      warnings=${{}}
      required=${rainRequirements(network)}
      set=${(patch) => onNetwork({ ...network, ...patch })}
      pmaxtp=${pmaxtp}
      timestep=${null}
      infoValues=${values}
      valuesField=${valuesField}
    />
    <h4 class="sub-title">${texts.files.title}</h4>
    ${showInflows
      ? html`
          <div class="slot" data-key="inflows_file">
            <${BrowserFile}
              id=${controlId(prefix, "inflows_file")}
              label=${texts.files.inflows}
              name="inflows_file"
              hint=${texts.files.inflowsHint}
              value=${state.inflowsFile}
              names=${files.names}
              problem=${needsInflows ? inflows.problem : null}
              required=${needsInflows}
              onInput=${(value) => onRun({ inflowsFile: value })}
              onRead=${files.onRead}
            />
          </div>
          <div class="slot" data-key="time_column">
            <${FieldSlot}
              slot=${{ key: "time_column", field: forms.timeColumn }}
              values=${{ time_column: state.timeColumn }}
              problems=${{}}
              prefix=${prefix}
              onValue=${(_, value) => onRun({ timeColumn: value })}
            />
          </div>
          ${needsInflows ? html`<p class="note">${t(texts.files.inflowsFor, { nodes: inflows.nodes.join(", ") })}</p>` : null}
        `
      : null}
    ${ratings.length
      ? html`<ul class="file-status" data-files="ratings">
          ${ratings.map((item) => {
            const look = !item.file ? "missing" : item.reason ? "bad" : "ok";
            return html`<li data-rating=${item.name} class=${look}>
              <code>${item.node}</code> ${texts.files.rating} <code>${item.name}</code>:
              <span class=${look === "ok" ? "ok-mark" : "bad-mark"}>${look === "missing" ? texts.files.absent : item.reason || texts.files.present}</span>
            </li>`;
          })}
        </ul>`
      : null}
    <p class="note">${ratings.length || showInflows ? texts.files.browser : texts.files.none}</p>
  `;
}

/**
 * A node of the list: a button that chooses it (the list's one handler takes its click),
 * drawn again only when what it shows changes (`look`), so a network of hundreds of nodes
 * redraws the rows an edit touched.
 *
 * @param {{look: string, id: string, type: string, meta: string, on: boolean, wrong:
 *   boolean, peak: string}} props what it shows as one text; the node's id, type and
 *   description, whether it is chosen, whether its values have a problem, and its peak
 */
class NodeItem extends Component {
  shouldComponentUpdate(next) {
    return next.look !== this.props.look;
  }

  render({ id, type, meta, on, wrong, peak }) {
    return html`<li>
      <button type="button" class=${on ? "sel" : ""} data-node=${id} aria-pressed=${on ? "true" : "false"}>
        <i class=${`ng t-${type}`} aria-hidden="true"></i>
        <code>${id}</code>
        <span>${meta}</span>
        ${wrong ? html`<span class="nq bad-mark" title=${texts.list.wrong}>!</span>` : html`<span class="nq">${peak}</span>`}
      </button>
    </li>`;
  }
}

/**
 * Step 2: the list of nodes, a node chosen by its button, and „Dodaj węzeł” (D7: an
 * element of the five types beside the chosen node, unconnected).
 *
 * @param {{skeleton: object[], words: Map<string, object>, values: Map<string, object>|null,
 *   wrong: Set<string>, selected: string|null, onSelect: (id: string) => void, onAdd:
 *   (type: string) => void}} props
 * @returns {object} the list
 */
function NodeList({ skeleton, words, values, wrong, selected, onSelect, onAdd }) {
  const choose = (event) => {
    const button = event.target.closest("button[data-node]");
    if (button && event.currentTarget.contains(button)) onSelect(button.dataset.node);
  };
  return html`
    ${skeleton.length
      ? html`<ul class="node-list" aria-label=${texts.list.label} onClick=${choose}>
          ${skeleton.map((node) => {
            const on = node.id === selected;
            const value = values ? values.get(node.id) : null;
            const meta = (words.get(node.id) || { meta: "" }).meta || texts.kinds[node.type].noun;
            const bad = wrong.has(node.id);
            const peak = value ? num(value.peak_m3s, 1) : "";
            const look = JSON.stringify([node.id, node.type, meta, on, bad, peak]);
            return html`<${NodeItem} key=${node.id} look=${look} id=${node.id} type=${node.type} meta=${meta} on=${on} wrong=${bad} peak=${peak} />`;
          })}
        </ul>`
      : html`<p class="muted" data-list="empty">${texts.list.empty}</p>`}
    <div class="btn-row">
      <${MenuButton}
        label=${html`<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 4v12M4 10h12" /></svg>${texts.list.add}`}
        title=${texts.list.addTitle}
        menuLabel=${texts.list.addMenu}
        items=${KINDS.map((type) => ({
          label: html`<span class="menu-kind"><i class=${`ng t-${type}`} aria-hidden="true"></i>${texts.kinds[type].title}</span>`,
          sub: texts.palette.hints[type],
          onSelect: () => onAdd(type),
        }))}
      />
    </div>
    ${skeleton.length ? html`<p class="note">${texts.list.note}</p>` : null}
  `;
}

/**
 * The panel „Dane” of Sieć.
 *
 * @param {object} props the section's state and handlers: `state`, `forms`, `words`,
 *   `values` (each node's result), `origins` (where each node's inputs came from:
 *   handoff/mapping.js networkOrigins), `problems` (by node, and `network`), `summary`,
 *   `files` (the files read in the browser: their `names`, what the network takes from
 *   them as `use`, files.js fileUse, and `onRead`, which reads one more and gives the name
 *   it is kept by), `note` (of the last load), `pmaxtp` (the depth of the
 *   network's PMAXTP, whether it is being fetched and how to fetch it again: usePmaxtp),
 *   `canSave` (whether there is a node to save), `complete` (whether it is a network or a
 *   draft), `offer` (a junction offered in „Odpływa do”), `actions` (the section's edits
 *   of the structure), and the handlers `onNetwork`, `onRun`, `onNode`, `onCommit` (a
 *   field committed), `onSelect`, `onPanel` (the chosen subcatchment's panel), `onLoad`,
 *   `onCompanions`, `onSave`, `onNew`, `onIdDone`
 * @returns {object} the panel's body
 */
export function DataPanel(props) {
  const { state, forms, words, values, origins, problems, files, onSelect, onNode, onCommit, onPanel, actions, offer, onIdDone } = props;
  const node = state.skeleton.find((item) => item.id === state.selected) || null;
  const to = node ? (state.skeleton.find((item) => item.from && item.from.includes(node.id)) || {}).id || null : null;
  const wrong = new Set(Object.keys(problems.nodes).filter((id) => Object.keys(problems.nodes[id]).length));
  const counts = KINDS.filter((kind) => kind !== "outlet" && kind !== "junction")
    .map((kind) => {
      const count = state.skeleton.filter((item) => item.type === kind).length;
      return count ? plural(count, texts.kinds[kind].forms) : null;
    })
    .filter(Boolean)
    .join(" · ");
  const word = node ? words.get(node.id) : null;
  const card = node ? nodeOriginCard(node, (origins || {})[node.id]) : null;
  return html`
    <div class="steps" onChange=${onCommit}>
      <${Step} number=${1} name="network" title=${texts.steps.network} meta=${plural(state.skeleton.length, texts.nodeForms)}>
        <${NetworkStep} ...${props} problems=${problems.network} />
      </${Step}>
      <${Step} number=${2} name="nodes" title=${texts.steps.nodes} meta=${counts}>
        <${NodeList}
          skeleton=${state.skeleton}
          words=${words}
          values=${values}
          wrong=${wrong}
          selected=${state.selected}
          onSelect=${(id) => onSelect(id, false)}
          onAdd=${(type) => actions.addBeside(type)}
        />
      </${Step}>
      ${node
        ? html`<${Step} number=${3} name="node" title=${word ? word.title : node.id} meta=${word ? word.meta : ""}>
            ${node.origin
              ? card
                ? html`<${OriginCard} card=${card} input=${node.type === "subcatchment" ? "watershed" : "node"} />`
                : html`<${HandoffOrigin} received=${node.origin} small=${true} />`
              : null}
            <${NodeForm}
              key=${node.id}
              forms=${forms}
              node=${node}
              to=${to}
              skeleton=${state.skeleton}
              values=${state.nodes[node.id] || {}}
              problems=${problems.nodes[node.id] || {}}
              onPanel=${onPanel}
              files=${files}
              offer=${offer && offer.from === node.id ? offer : null}
              actions=${actions}
              onIdDone=${onIdDone}
              onChange=${(next) => onNode(node.id, next)}
            />
          </${Step}>`
        : null}
    </div>
  `;
}

/**
 * The network's rainfall in words for the subcatchments that take it („Jak w sieci”): its
 * source and the summary of its step.
 *
 * @param {object} network the network's values
 * @param {number|null} depth the depth of its PMAXTP [mm], null while unknown
 * @returns {string|null} e.g. „Opad sieci z kroku 1 · Hietogram: 30 mm · 1 h.”, null when
 *   the network has no rainfall („Brak”)
 */
export function networkRainWords(network, depth) {
  if (!hasOwnRainfall(network)) return null;
  return t(texts.form.networkRain, { source: rainTexts.rain.sources[network.rain_source], words: rainWords(network, depth) });
}

/**
 * Bring the network's rainfall in step 1 into view and focus its source, opening the step
 * („Opad sieci w kroku 1” of a subcatchment that takes it).
 */
export function showNetworkRain() {
  const part = document.getElementById(`${NETWORK_PREFIX}-rain`);
  if (!part) return;
  const step = part.closest("details");
  if (step && !step.open) step.open = true;
  part.scrollIntoView({ block: "start" });
  const source = part.querySelector('[role="radio"][aria-checked="true"]') || part.querySelector('[role="radio"]');
  if (source) source.focus({ preventScroll: true });
}
