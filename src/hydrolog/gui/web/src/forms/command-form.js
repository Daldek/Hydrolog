// The form of one catalog command, generated from its commands-1 entry:
//   html`<${CommandForm} command=${doc} values=${values} onChange=${set} errors=${errors} hide=${[]} />`
// A message of `errors` stands under its field; one without a shown field (key "#form",
// an option the form does not show) stands above the form. In a form with `dates`, a series
// field reads a person's series file in the browser (forms/station.js): its column fills
// the field, the file's date column the dates, its providers' lines `attribution`.

import { plural } from "../format.js";
import { html, useMemo, useState } from "../html.js";
import { ChoiceField, CheckField } from "../controls/choice-field.js";
import { JsonField } from "../controls/json-field.js";
import { NumberField } from "../controls/number-field.js";
import { ChipsField, DatesField, SeriesField } from "../controls/series-field.js";
import { TextField } from "../controls/text-field.js";
import { richText, splitReason } from "../controls/field.js";
import { t } from "../labels/common.js";
import { errors as errorTexts } from "../labels/errors.js";
import { formTexts } from "../labels/options.js";
import { readFileText, readSeriesFile } from "../series-file.js";
import { Seg } from "../ui/seg.js";
import { fieldModel, isActive, isRequired, ONE_OF_KEY, oneOfKeyText } from "./model.js";
import { openStation, seriesColumns, stationValues } from "./station.js";

/** The key of `errors` for a message that belongs to no field. */
export const FORM_ERROR = "#form";

const CONTROLS = {
  number: NumberField,
  integer: NumberField,
  choice: ChoiceField,
  boolean: CheckField,
  series: SeriesField,
  dates: DatesField,
  chips: ChipsField,
  json: JsonField,
  objects: JsonField,
  text: TextField,
};

/**
 * What the form says of a station's file under the series taken from it: the dates read
 * from its date column, or its name, and the rows left out for a missing value.
 *
 * @param {{name: string, dateColumn: string|null}} station the station (forms/station.js)
 * @param {{dates: string|null, rows: number, missing: number}} read what it gave the form
 * @returns {string} the note
 */
function stationNote(station, read) {
  const parts = [
    read.dates === null
      ? t(formTexts.stationFile, { file: station.name })
      : t(formTexts.stationDates, { dates: plural(read.rows, formTexts.dateForms), column: station.dateColumn, file: station.name }),
  ];
  for (const item of read.converted) parts.push(t(formTexts.stationConverted, item));
  if (read.missing) parts.push(t(formTexts.stationMissing, { rows: plural(read.missing, formTexts.rowForms) }));
  return parts.join(" · ");
}

/**
 * The head of a command's form: its name as the page names it („statystyk series trend”
 * for another program's), Polish summary and effects (whether it uses the network; a run
 * from the page writes no file, so whether the command can is not shown).
 *
 * @param {{entry: object, name: string}} props the command entry and its page's name
 * @returns {object} the head
 */
function CommandHead({ entry, name }) {
  const polish = (entry.i18n && entry.i18n.pl) || {};
  const effects = entry.effects || {};
  return html`
    <div class="cmd-head">
      <h3><code>${name}</code></h3>
      <p>${richText(polish.summary || entry.summary)}</p>
      <div class="chips">
        <span class="chip">${effects.network ? formTexts.effects.network : formTexts.effects.offline}</span>
        <span class="chip">${t(formTexts.effects.mcp, { id: entry.operation_id })}</span>
      </div>
    </div>
  `;
}

/**
 * The messages that stand above the form: those of no shown field.
 *
 * @param {{messages: Array<string|{title?: string, text: string}>}} props the messages
 * @returns {object|null} the box
 */
function FormErrors({ messages }) {
  if (!messages.length) return null;
  const titled = messages.find((message) => typeof message === "object" && message.title);
  return html`
    <div class="form-errors" role="alert">
      <strong>${titled ? titled.title : errorTexts.aboveForm}</strong>
      <ul>
        ${messages.map((message) => {
          const { text, reason } = splitReason(typeof message === "object" ? message.text : message);
          return html`<li>${richText(text)}${reason ? html` <span class="reason">· ${reason}</span>` : null}</li>`;
        })}
      </ul>
    </div>
  `;
}

/**
 * The form of one catalog command.
 *
 * @param {{command: object, values?: object, onChange: (values: object) => void,
 *   errors?: Object<string, string|{title: string, text: string}>, hide?: string[],
 *   labels?: Object<string, string>, head?: boolean, idPrefix?: string,
 *   formId?: string, onSubmit?: () => void}} props the hydrolog-commands/1 document (or its
 *   entry), the values, the change handler (all values), messages by option name, options
 *   the caller supplies itself, label overrides, whether to show the head, the prefix of
 *   control ids, the form's id (for a submit button outside it) and the submit handler
 * @returns {object} the form
 */
export function CommandForm({
  command,
  values = {},
  onChange,
  errors = {},
  hide = [],
  labels,
  head = true,
  idPrefix,
  formId,
  onSubmit,
}) {
  const model = useMemo(() => fieldModel(command, { labels, hide, values }), [command, values, labels, hide.join("|")]);
  const entry = model.command;
  const prefix = idPrefix || `cf-${entry.operation_id || entry.name.replace(/\W+/g, "-")}`;
  const [moreOpen, setMoreOpen] = useState(null);
  const [station, setStation] = useState(null);
  const byName = new Map(model.fields.map((field) => [field.name, field]));
  const shown = new Set(model.fields.filter((field) => isActive(model, field)).map((field) => field.name));
  const loose = Object.entries(errors)
    .filter(([name, message]) => message && (name === FORM_ERROR || !shown.has(name)))
    .map(([, message]) => message);

  const set = (name, value) => onChange({ ...values, [name]: value });
  // A form with `dates` takes a person's series file for its series (forms/station.js)
  const datesField = model.fields.find((field) => field.kind === "dates" && isActive(model, field)) || null;
  const takeStation = (next) => {
    const read = stationValues(next, entry.name, byName);
    const updates = { ...values, ...read.values };
    if (read.dates !== null) updates[datesField.name] = read.dates;
    const lines = [...read.lines.attribution, ...read.lines.terms_notice];
    const attribution = byName.get("attribution");
    if (lines.length && attribution && isActive(model, attribution)) {
      updates.attribution = [...new Set([...(Array.isArray(values.attribution) ? values.attribution : []), ...lines])];
    }
    setStation({ ...next, note: stationNote(next, read), candidates: seriesColumns(next.table) });
    onChange(updates);
  };
  const sourceOf = (field) => {
    if (!datesField || field.kind !== "series") return null;
    return {
      columns: station ? station.candidates : [],
      column: (station && station.columns[field.name]) || "",
      note: station ? station.note : null,
      read: async (file) => {
        const table = readSeriesFile(await readFileText(file), { name: file.name });
        const next = openStation(file.name, table, field.name, station);
        if (!next.columns[field.name]) throw new Error(formTexts.noNumbers);
        try {
          takeStation(next);
        } catch (failure) {
          // the file stays, so another of its columns can be taken
          const { [field.name]: _, ...columns } = next.columns;
          takeStation({ ...next, columns });
          throw failure;
        }
      },
      choose: (column) => {
        const columns = { ...station.columns };
        if (column) columns[field.name] = column;
        else delete columns[field.name];
        takeStation({ ...station, columns });
      },
    };
  };
  const typed = (field, value) => {
    if (station && station.columns[field.name]) {
      const columns = { ...station.columns };
      delete columns[field.name];
      setStation({ ...station, columns });
    }
    set(field.name, value);
  };
  const renderField = (field) => {
    const Control = CONTROLS[field.kind] || TextField;
    return html`<${Control}
      key=${field.name}
      field=${field}
      id=${`${prefix}-${field.name}`}
      value=${values[field.name]}
      error=${typeof errors[field.name] === "object" ? errors[field.name].text : errors[field.name]}
      required=${isRequired(model, field, values)}
      disabled=${Boolean(field.disabledBy)}
      onInput=${(value) => typed(field, value)}
      source=${sourceOf(field)}
    />`;
  };
  const renderName = (name) => {
    if (name === ONE_OF_KEY) return renderOneOf();
    const field = byName.get(name);
    return field && isActive(model, field) ? renderField(field) : null;
  };
  const renderOneOf = () => {
    const choice = model.oneOf;
    const group = choice.groups.find((item) => item.index === choice.chosen);
    const legendId = `${prefix}-one-of`;
    return html`
      <fieldset class="one-of" key=${ONE_OF_KEY}>
        <legend id=${legendId}>${choice.title} <span class="key">${oneOfKeyText(choice.count)}</span></legend>
        <${Seg}
          items=${choice.groups.map((item) => ({ value: item.index, label: item.label, title: item.members.join(" + ") }))}
          value=${choice.chosen}
          onChange=${(index) => set(ONE_OF_KEY, index)}
          labelledBy=${legendId}
          full=${true}
        />
        <div class="pane" data-pane=${String(choice.chosen)}>
          ${group.names.map((name) => renderField(byName.get(name)))}
        </div>
      </fieldset>
    `;
  };
  const errorInMore = (section) => section.names.some((name) => errors[name]);
  const rules = (entry.i18n && entry.i18n.pl && entry.i18n.pl.rules) || [];

  return html`
    <form
      class="cmd-form"
      id=${formId}
      novalidate
      onSubmit=${(event) => {
        event.preventDefault();
        if (onSubmit) onSubmit();
      }}
    >
      ${head ? html`<${CommandHead} entry=${entry} name=${model.name} />` : null}
      <${FormErrors} messages=${loose} />
      ${model.groups.map((section) => {
        if (section.id === "main") return section.names.map(renderName);
        if (section.id === "more") {
          const open = errorInMore(section) || (moreOpen === null ? section.open : moreOpen);
          return html`
            <details class="more" key="more" open=${open} onToggle=${(event) => setMoreOpen(event.currentTarget.open)}>
              <summary>${section.title} <span class="meta">${section.names.length}</span></summary>
              ${open ? section.names.map(renderName) : null}
            </details>
          `;
        }
        return html`
          <fieldset class="form-section" key=${section.id}>
            <legend>${section.title}</legend>
            ${section.names.map(renderName)}
          </fieldset>
        `;
      })}
      ${rules.length
        ? html`<p class="note">${formTexts.rules}: ${richText(rules.join(" "))}</p>`
        : null}
    </form>
  `;
}
