// The guide's page: the theme switch of the app's top bar (Auto, Jasny, Ciemny), the same
// component, so the choice is the app's ("nogat-theme"); ../theme-init.js has applied it
// before the first paint. On a public GUI the contents on the left end with the app's
// small link „Regulamin” (Nogat DEV-15.7, ../src/ui/terms.js, a new tab), drawn when
// GET ../api/terms names the regulamin; elsewhere, or when the answer fails, there is
// none. The ids of the page were Polish before 0.11.1: an address with an old id (a
// bookmark, a link of an older page) shows the part of its new id, which replaces the old
// one in the address without a new history entry (ANCHOR_ALIASES). The rest of the page
// is static HTML.

import { html, render } from "../src/html.js";
import { TermsLink, termsOf } from "../src/ui/terms.js";
import { ThemeSwitch } from "../src/ui/top-bar.js";

/**
 * The ids of the page before 0.11.1 (old: current), which published links still name:
 * permanent aliases (plan 2026-12-02-english-identifiers, E4 and Appendix B), never
 * written or offered in a link.
 */
export const ANCHOR_ALIASES = Object.freeze({
  tresc: "content",
  "na-start": "getting-started",
  "na-start-title": "getting-started-title",
  "czym-jest": "what-it-is",
  "czym-jest-title": "what-it-is-title",
  "czego-oczekiwac": "what-to-expect",
  "czego-oczekiwac-title": "what-to-expect-title",
  pytania: "questions",
  "pytania-title": "questions-title",
  kto: "who",
  "kto-title": "who-title",
  "trzy-kroki": "three-steps",
  "trzy-kroki-title": "three-steps-title",
  slowniczek: "glossary",
  "slowniczek-title": "glossary-title",
  ekran: "screen",
  "ekran-title": "screen-title",
  powiekszenie: "zoom",
  hydrogram: "hydrograph",
  "hydrogram-title": "hydrograph-title",
  przyklad: "example-hydrograph",
  siec: "network",
  "siec-title": "network-title",
  "elementy-sieci": "network-elements",
  "budowanie-sieci": "network-building",
  "klawisze-schematu": "schematic-keys",
  "przyklad-siec": "example-network",
  "siec-z-hydrografa": "network-from-hydrograf",
  statystyka: "statistics",
  "statystyka-title": "statistics-title",
  "przyklad-statystyka": "example-statistics",
  kalkulatory: "calculators",
  "kalkulatory-title": "calculators-title",
  "przyklad-kalkulatory": "example-calculators",
  polecenia: "commands",
  "polecenia-title": "commands-title",
  "przyklad-polecenia": "example-commands",
  "analizy-stacji": "station-analyses",
  "analizy-stacji-title": "station-analyses-title",
  "analizy-stacji-dane": "station-analyses-data",
  "analizy-stacji-polecenia": "station-analyses-commands",
  "analizy-stacji-okres": "station-analyses-period",
  "przyklad-stacja": "example-station",
  "analizy-stacji-zrodla": "station-analyses-sources",
  eksport: "export",
  "eksport-title": "export-title",
  "zrodla-danych": "data-sources",
  przekazanie: "handoff",
  telefon: "phone",
  "telefon-title": "phone-title",
  "twoje-dane": "your-data",
  problemy: "troubleshooting",
  "problemy-title": "troubleshooting-title",
  uruchomienie: "running-locally",
  "uruchomienie-title": "running-locally-title",
  metody: "methods",
  "metody-title": "methods-title",
  "metody-czas-koncentracji": "methods-concentration-time",
  "metoda-tc-kirpich": "method-tc-kirpich",
  "metoda-tc-nrcs": "method-tc-nrcs",
  "metoda-tc-giandotti": "method-tc-giandotti",
  "metoda-tc-faa": "method-tc-faa",
  "metoda-tc-kerby": "method-tc-kerby",
  "metoda-tc-kerby-kirpich": "method-tc-kerby-kirpich",
  "metody-opad-projektowy": "methods-design-rainfall",
  "metoda-rain-source": "method-rain-source",
  "metoda-rain-euler-ii": "method-rain-euler-ii",
  "metoda-rain-timestep": "method-rain-timestep",
  "metody-opad-efektywny": "methods-effective-rainfall",
  "metoda-losses-scs-cn": "method-losses-scs-cn",
  "metody-hydrogram-jednostkowy": "methods-unit-hydrograph",
  "metoda-uh-scs": "method-uh-scs",
  "metoda-uh-nash": "method-uh-nash",
  "metoda-uh-clark": "method-uh-clark",
  "metoda-uh-snyder": "method-uh-snyder",
  "metody-trasowanie": "methods-routing",
  "metoda-routing-muskingum": "method-routing-muskingum",
  "metoda-routing-muskingum-cunge": "method-routing-muskingum-cunge",
  "metoda-routing-cascade": "method-routing-cascade",
  "metoda-routing-level-pool": "method-routing-level-pool",
  "metody-statystyka": "methods-statistics",
  "metoda-stats-flood-frequency": "method-stats-flood-frequency",
  "metoda-stats-distributions": "method-stats-distributions",
  "metoda-stats-fit-method": "method-stats-fit-method",
  "metoda-stats-fit": "method-stats-fit",
  "metoda-stats-plot": "method-stats-plot",
  "metoda-stats-homogeneity": "method-stats-homogeneity",
});

/**
 * Show the part of an old id in the address (ANCHOR_ALIASES): its new id replaces it
 * without a new history entry, and the page scrolls to the part.
 */
function followAlias() {
  let id = window.location.hash.slice(1);
  try {
    id = decodeURIComponent(id);
  } catch {
    // A broken escape is no id of the page
  }
  if (!Object.hasOwn(ANCHOR_ALIASES, id)) return;
  const target = ANCHOR_ALIASES[id];
  window.history.replaceState(window.history.state, "", `#${target}`);
  const part = document.getElementById(target);
  if (part) part.scrollIntoView();
}

followAlias();
window.addEventListener("hashchange", followAlias);

const place = document.getElementById("theme");
if (place) render(html`<${ThemeSwitch} />`, place);

/**
 * Draw „Regulamin” of a public GUI at the bottom of the contents: the regulamin's address
 * is relative to the app's page, one level up.
 */
async function drawTerms() {
  const slot = document.getElementById("terms");
  if (!slot) return;
  const app = new URL("../", document.baseURI);
  let terms = null;
  try {
    const response = await fetch(new URL("api/terms", app), { cache: "no-store" });
    if (response.ok) terms = termsOf(await response.json());
  } catch {
    // No answer: the contents stay without the link, as on a GUI that is not public
  }
  if (terms) render(html`<${TermsLink} terms=${new URL(terms, app).href} className="guide-terms" />`, slot);
}

drawTerms();
