# 0077. English identifiers in the GUI's addresses and in the public names; the old ones as aliases

- Status: accepted
- Date: 2026-12-02
- Amends: [ADR-0011](0011-public-testing-module.md) (the builders' names and keyword),
  [ADR-0012](0012-network-objects-rainfall-and-runoff.md) (the design rainfall's field and `DesignStorm`'s
  attribute), [ADR-0034](0034-a-public-gui-regulamin-limit-logs-totals.md) and
  [ADR-0039](0039-the-regulamin-in-the-rail-and-the-welcome-no-footer.md) (the regulamin's and the guide's paths)
- Builds on: Nogat plan `2026-12-02-english-identifiers`, step H1 (approved by the author on 2026-12-02: „Co do pytań
  otwartych: 2 - nie, zostajmy przy /1; 10 - niech wejdą do fixów, bo to był jawny błąd; reszta ok.”), its decisions
  E1 to E6, E16 and E17; Nogat ECO-101 and DEV-2.6 (standard 1.7), DEV-15.7 and DEV-15.14 as amended, DEV-2.1 and
  DEV-2.4, AGI-4.1, REL-1.1

## Context

Hydrolog's GUI named its sections, its storage keys, its guide's folder and anchors, its examples and its regulamin in
Polish (`#siec`, `#kalkulatory/porownanie-tc`, `instrukcja/#siec-edycja`, `przyklady/siec.json`, `regulamin.html`),
beside English paths of the commands (`#polecenia/precip/hietogram`). Its public names held one Polish common word,
`hietogram`: the command `precip hietogram` with its MCP tool and route, the option and keyword `hietogram_type`, the
result `hydrolog-precip-hietogram/1`, the notice code `unknown_hietogram_type`, the modules
`hydrolog.{precipitation,visualization,reports.sections}.hietogram` and their classes and functions, and the field
`hietogram_type` of a design rainfall in `hydrolog-network/1`. DEV-2.1 and DEV-2.4 already asked for English
identifiers; the author called the Polish public names an explicit error and put them into the patch 0.11.1 (the
plan's question 10). An address a release served, and a name a caller uses, must keep working (ECO-101).

## Decision

1. **The GUI's addresses are English** (the plan's E1, E3; the full table is the plan's „Renames”, Hydrolog).
   - Sections: `#hydrogram`, `#siec`, `#statystyka`, `#kalkulatory`, `#polecenia` → `#hydrograph`, `#network`,
     `#statistics`, `#calculators`, `#commands`; the calculator `porownanie-tc` → `tc-comparison`; the command
     `precip/hietogram` → `precip/hyetograph`.
   - The guide at `guide/` (`guide.js`, `guide.css`, English picture names under `guide/img/`), its 87 Polish anchors
     English (the plan's Appendix B; `theme`, `toc-title` and `terms` kept), its examples
     `guide/examples/hydrolog_network_example.json` and `hydrolog_station-series_example.csv` (DEV-19.21).
   - The regulamin at `terms.html` (DEV-15.7, E6); `api/terms` and `nogat-server/1`'s `terms.url` name it. Its title
     and text stay „Regulamin”.
   - A new network's document is `network.json`.
   - Internal names with the same words follow (E1 c): the section folders and label files, the storage keys
     `hydrolog-gui/<section>/1`, the run channels, the guide's `data-example` and `data-paste` values, the e2e test
     files.
2. **An old address is a permanent alias** (E4, E5).
   - One alias table per address part, beside its reader: `SECTION_ALIASES` in `router.js`, `PATH_ALIASES` in
     `sections/calculators/state.js` (`porownanie-tc`, and `precip/hietogram`, below) and in
     `sections/commands/state.js` (`precip/hietogram`), `ANCHOR_ALIASES` in `guide/guide.js`. The page shows the alias's
     part and writes the new address with `history.replaceState`. An alias is never written, linked or removed.
   - `regulamin.html`, `instrukcja` and every path under `instrukcja/` answer `308` with a relative `Location`, so a
     mount prefix and the fragment stay; the two examples are redirected by name.
   - A stored input moves once, at its first read, from its Polish key to its English one; the new key wins, and the
     move also renames `hietogram_type` and `precip hietogram` inside the stored values.
3. **The public names are English** (E16): `hietogram` becomes `hyetograph` in each name's own form. `precip
   hyetograph` (`hydrolog_precip_hyetograph`, `/api/v1/precip/hyetograph`), `hyetograph_type`,
   `hydrolog-precip-hyetograph/1`, `unknown_hyetograph_type`, the modules `hydrolog.precipitation.hyetograph`,
   `hydrolog.visualization.hyetograph` and `hydrolog.reports.sections.hyetograph`, `Hyetograph`, `HyetographResult`,
   `BlockHyetograph`, `TriangularHyetograph`, `BetaHyetograph`, `EulerIIHyetograph`, `precip_hyetograph`,
   `PrecipHyetographResult`, `HYETOGRAPHS`, `plot_hyetograph`, `plot_hyetograph_comparison`,
   `generate_hyetograph_section`, `hyetograph_envelope`, `write_hyetograph_envelope`, `UnknownHyetographType`, and the
   keyword and attribute `hyetograph`.
4. **Every old public name is a deprecated alias through 0.11.x; 0.12.0 removes it** (E17, `REMOVED_IN` of
   `hydrolog._deprecation`).
   - The catalog: `Command.deprecated_names` and `Option.deprecated_names` let the CLI, MCP, `hydrolog server` and
     `run_command` take `precip hietogram` and `hietogram_type` (`--hietogram-type`); the envelope then carries the new
     notice `deprecated` (`{"level": "warning", "code": "deprecated"}`, with `name`, `replacement` and `removed_in`).
     `commands list`, `tools/list`, OpenAPI, `--help` and `AGENTS.md` name only the new names.
   - Inputs: an old option, keyword or field given beside the new one must name the same value, else `conflict`.
   - Outputs: `precip hyetograph`'s result carries `hietogram_type` right after `hyetograph_type`, since Retman and
     Hydraulik read it (its schema marks the field `deprecated`); every other result, Python result and document
     carries the new name only.
   - Python: an old module imports the new one (`renamed_module`), an old class or function resolves through its
     module's `__getattr__` (`renamed_attributes`, the names of `RENAMED_ATTRIBUTES`), and `renamed_keywords` and
     `renamed_fields` take an old keyword or attribute, each with a `DeprecationWarning`
     (`hydrolog._warnings.Deprecated`) that names the caller's line, the new name and 0.12.0.
5. **The network document reads both names and writes the new one** (the plan's R10). `DesignStorm.from_document`
   reads `hietogram_type` as `hyetograph_type` with the warning `deprecated`, which names no version that removes it
   (`route network` and `route schematic` give it as a notice); the two names given with different values are refused
   (`conflict`, `details.field` `hietogram_type`). `DesignStorm.to_document`, the GUI's saved network and
   `hydrolog.testing` write `hyetograph_type` only. The schema `hydrolog-network-1` stays `/1`: the design rainfall is an
   `anyOf` over the two names, the old one `deprecated`.

### Deviations from the plan

- **`DesignStorm.shape`, not `DesignStorm.hyetograph`.** The plan renames the attribute `hietogram` to `hyetograph`,
  but `DesignStorm.hyetograph()` is a method already (the storm's hyetograph at a step). The attribute is `shape`; the
  keyword of `DesignStorm(…)` is `hyetograph`, and `DesignStorm.hietogram` resolves to `shape` with the warning.
- **The module `__getattr__`s work at run time only.** The packages' `__getattr__`s are defined under
  `if not TYPE_CHECKING`, so mypy and other type checkers do not see the old class and function names: code
  type-checked against 0.11.1 is told of each such name as an error, while it still runs. (An old keyword or attribute
  is flagged too; an old module's own `__getattr__` is visible, so names imported from it are `Any`.) A
  `from hydrolog.precipitation import BetaHietogram` warns twice, since the import machinery looks the name up twice;
  a filter with the action `default` shows it once per line.
- **The calculators take `precip/hietogram` too.** E4 lists the alias for the commands section only; the calculators'
  paths follow the catalog's words as well, so `#kalkulatory/precip/hietogram` opens `#calculators/precip/hyetograph`.
- **The network field's notice names no removal version.** R10 leaves the removal of `hietogram_type` from
  `hydrolog-network/1` to the author, so its `removed_in` is `null` (see „Open questions”).

## Consequences

- An old address, hash, anchor, path of the guide or of the regulamin, and an input stored under an old key keep
  working for good; the address bar shows the English form. A stored network moved from `hydrolog-gui/siec/1` with a
  design rainfall asks once before „Wyczyść” or „Nowa sieć”, since its saved-state hash changes with the move.
- A caller of an old public name keeps working through 0.11.x and is told: a notice `deprecated` in the envelope or a
  `DeprecationWarning`. Hydrolog 0.12.0 removes those names ([CHANGELOG](../CHANGELOG.md) „Deprecated”); the GUI's hash aliases stay.
- A network document or a hand-off written with `hyetograph_type` (this GUI, Hydrograf 0.8.1) is refused by Hydrolog
  0.11.0 and older (`unknown_field`): Hydrolog 0.11.1 is deployed before Hydrograf 0.8.1 (the plan's D1 before D3).
- Hydrograf 0.8.1 imports the new names; Retman and Hydraulik keep the old ones until they pin 0.12.0 (the plan's R11).
- `tests/contract/test_renamed_names.py` checks every old name of Decision 4 against its new one;
  `tests/e2e/test_old_addresses.py` and `tests/integration/gui/test_app.py` the old addresses of Decision 2.

## Open questions

- **The report's figure names.** `HydrologyReportGenerator` embeds the figures it finds in a figures folder under the
  names `hietogram_beta.png`, `hydrogram_jednostkowy_nash.png` and `bilans_wodny.png` (beside `rainfall_runoff.png`
  and `generator_dashboard.png`; `reports/generator.py`, `_build_figures_section`): Polish file names a caller must
  give, outside the plan's table. They are unchanged in 0.11.1; whether they become English, with the old names as
  aliases, is the author's decision.
- **The removal of `hietogram_type` from `hydrolog-network/1`.** People keep network documents with it. When 0.12.0
  removes the other aliases, either `/1` keeps reading the field for good, or `hydrolog-network/2` comes without it
  (AGI-4.1, REL-1.4): the author decides (the plan's R10 and Follow-ups).

## Rejected

- No aliases, the old names removed in the patch: callers outside the round (Retman, Hydraulik, Hydrograf 0.8.0)
  would break in a patch (E17).
- Both names written in the network document for the patch line: Hydrolog 0.10.2 and 0.11.0 refuse an unknown field,
  so carrying both helps no reader (E17).
- Serving the guide and the regulamin under both paths: two addresses for one page (E5).
