# 0080. Hydrolog on Szkarpawa: the framework is a dependency, computation versions and the reference corpus

- Status: accepted
- Date: 2026-12-07
- Builds on: Nogat plan `docs/plans/2026-12-06-computation-tools.md` (approved by Fable for the author on 2026-12-06),
  design F (one tool framework, `szkarpawa`) and C (a computation version per command), step F2; Nogat ECO-106
  (Szkarpawa, a run-time dependency in its own repository, DEV-15.6 amended), ECO-107 (a computation version per
  command; consumers carry results by it) and CMP-2.9 of standard 1.8 (`computation_version` and the reference corpus
  `tests/reference/`); Szkarpawa `0.3.0`, the framework copied from Hydrolog's `develop` `2199720` (step F1) with the
  hooks of Hydrolog's human output (`0.2.0`) and Fable's rule of 2026-12-07 for the corpus's comparison (`0.3.0`)
- Amends: [ADR-0001](0001-catalog-english-and-operation-ids.md) and
  [ADR-0002](0002-result-envelope-and-domain-documents.md) (the `Command` and `Option` model, the dispatch and the
  envelope are Szkarpawa's; the envelope, `commands list` and `commands schema` gain `computation_version`),
  [ADR-0004](0004-settings-and-config-show.md) (the settings and `config show` are Szkarpawa's, read for the tool
  `hydrolog`), [ADR-0005](0005-error-registry.md) (the registry is Szkarpawa's copy; no `_errors.py` is generated
  here), [ADR-0006](0006-mcp-server-conformance.md) (the MCP server is Szkarpawa's), [ADR-0037](0037-nogats-logs-in-gui-serve.md)
  and [ADR-0075](0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md) (`nogat_logging.py` and
  `hydrolog server` are Szkarpawa's), [ADR-0050](0050-formulas-declared-by-specs.md) (`nogat_formulas.py` and the
  recording of `formula_versions` are Szkarpawa's; `hydrolog.nogat_formulas` re-exports them)

## Context

Hydrolog carried its own tool framework: the catalog model, the dispatch, the envelope and its documents, the
canonical command lines, the framework's notices, the error registry generated into `_errors.py`, the settings, the
formula versions, the CLI, the MCP server, `hydrolog server` with `nogat-server/1` and `nogat-job/1`, the agent guides,
the commands `config show` and `commands list|schema|guide|batch`, and copies of Nogat's schemas under `schemas/nogat/`
— about 25,000 lines. Nogat's plan of the computation tools puts Statystyk, Meteorolog and Oceanolog beside Hydrolog,
each with the same interfaces; four copies of the framework would be four fixes per defect. ECO-106 makes that
framework a library in its own repository, Szkarpawa (`szkarpawa`, MIT, same author), a run-time dependency pinned by
tag; step F1 copied Hydrolog's framework from `develop` `2199720` and made it generic over a `Tool`. Step F2 moves
Hydrolog onto it, in `0.13.0`, and removes Hydrolog's copy.

ECO-107 and CMP-2.9 ask each command that computes for `computation_version`, an integer from 1, raised whenever the
command's result or error for the same input and options can change, published in `commands list`, `commands schema`
and every envelope, and guarded by a reference corpus. A consumer (Obserwator's `analyses build`) then keeps a stored
result while the command's version holds instead of recomputing everything at each release of Hydrolog.

Hydrograf imports `hydrolog.exceptions`, `hydrolog.operations`, `hydrolog.nogat_formulas`, `hydrolog.catalog.NOTICES`,
`hydrolog.testing` and the library packages; Hydraulik imports `hydrolog.testing`. Those must not move.

## Decision

1. **The framework is Szkarpawa's.** Hydrolog depends on `szkarpawa` (a git dependency pinned by its tag, REL-5.1)
   and deletes its own framework: `hydrolog/cli/`, `hydrolog/mcp/`, `hydrolog/server/`,
   `catalog/{spec,dispatch,envelope,document,lines}.py`, `catalog/groups/{config,meta,_output}.py`,
   `operations/{meta,config,_outputs}.py`, `agent_guide.py`, `_atomic.py`, `_progress.py`, `_serialization.py`,
   `_formula_versions.py`, `_settings.py`, `_errors.py`, `scripts/generate_errors.py` and the repository's
   `schemas/nogat/`. Nogat's files that Szkarpawa copies (the agent, exchange, formula and log schemas,
   `error_registry.json`, `nogat_formulas.py`, `nogat_logging.py`) come through it, with no second copy here (ECO-106);
   the GUI's kit, tokens, marks and social image (`gui/web/nogat/`) stay Hydrolog's own copies.
2. **What Hydrolog declares.** `hydrolog/tool.py` holds `TOOL`, a `szkarpawa.Tool`: the name, title, version and
   summaries; its groups (`hydrolog.catalog.groups.GROUP_MODULES`, the 16 domain groups with the framework's `config`
   and `commands` in their places); its notices (`hydrolog.catalog.NOTICES`, the framework's registry extended with
   Hydrolog's own codes); its typical ranges (`hydrolog._ranges`); its formula modules (`hydrolog._formulas`); its
   providers' lines (`hydrolog._attribution.Attribution`, with `precip pmaxtp`'s lines served by the server); the
   admin key `HYDROLOG_ADMIN_API_KEY` or `_FILE`; its agent guide (`hydrolog._guide`, the templates and flows of
   `src/hydrolog/_data/agents/`); its CLI renderers (`hydrolog._render`); the MCP instructions' own paragraph (where the inputs come
   from); and the command `commands batch` refuses (`gui serve`). Szkarpawa makes every interface from it: the
   Python functions of `hydrolog` (AGI-2.1), the CLI `hydrolog`, the MCP server `hydrolog mcp`, the REST server
   `hydrolog server` and `commands guide`. Hydrolog keeps its prefix in every name it publishes
   (`hydrolog-result/1`, `hydrolog_` tools, `HYDROLOG_*`, `[hydrolog]` of `nogat.toml`).
3. **The kept import paths.** `hydrolog.run_command`, `list_commands`, `command_schema`, `validate_command`,
   `check_command`, `format_command` and `parse_command` keep their signatures and call `TOOL`.
   `hydrolog.exceptions` keeps every class under its name: they are Szkarpawa's, `HydrologError` is
   `szkarpawa.SzkarpawaError`, and `ERROR_CODES` holds the 12 codes Hydrolog uses. `hydrolog.operations` keeps one
   function per Hydrolog command; `hydrolog.nogat_formulas` re-exports `szkarpawa.nogat_formulas` (the same objects,
   so a spec is one class in a process); `hydrolog.catalog` keeps `NOTICES` and `notice`, with
   `hydrolog.catalog.inputs` and `hydrolog.catalog.groups`; `hydrolog._warnings` keeps Hydrolog's own warnings,
   subclasses of `szkarpawa.SzkarpawaWarning`. The console scripts are `hydrolog = "hydrolog.cli:main"` and
   `hydrolog-mcp = "hydrolog.mcp:main"`, each a module of one function over `TOOL`; `hydrolog.gui.create_app` and
   `serve` keep their keywords.
4. **Computation versions.** Every command of the catalog declares `computation_version=1` in its group module, the
   version of the results of Hydrolog `0.12.0`, which this release keeps. It is raised whenever the command's result or
   error for the same input and options can change: a formula, a default, input handling, a dependency's numerics, a
   new output field; not for a new option whose default keeps the result. A command that moves to Statystyk or
   Meteorolog keeps its version (CMP-2.9).
5. **The reference corpus.** `tests/reference/<group>/<verb>.json` records, for each command that computes, the
   options of its cases (the catalog's examples and cases that reach its branches), the canonical result (or the
   error's code and `details`) and its SHA-256; `<group>/<verb>/` holds the files a case reads. The canonical form
   leaves out the tool's version, the inputs, the providers' lines and every text for a person (notices keep `level`,
   `code` and `details`). The framework's commands and `gui serve` (it serves until stopped; its `check` reports
   whether a port of the machine is free) have no corpus; `precip pmaxtp` has one, run under the recorded answer of
   PMAXTP that the tests give, and `report generate` under a fixed date and version in its header.
   `tests/contract/test_reference_corpus.py` runs `szkarpawa.testing.corpus.assert_corpus(TOOL, ...)` in the gate: a
   changed result under an unchanged version fails and names the command; a raised version re-records its command
   in the same commit with `uv run python -m tests.contract.test_reference_corpus "<group> <verb>"`, which records
   under the same conditions as the check (not the bare `python -m szkarpawa.testing.corpus record`, which would
   fetch PMAXTP and stamp today's date). A dependency update whose cases all pass the comparison (each within its
   bound) may record the corpus again without a raise, in a commit naming the dependency; any value outside its
   case's bound, any difference in a value that is not a float, or a deliberate change to a flagged case's
   optimizer, start point, tolerances or method raises `computation_version`. The corpus is recorded and checked
   on Linux only (Nogat ECO-097's priority platform):
   `test_reference_corpus` is skipped elsewhere, since an exact corpus guards code changes, which show on Linux CI,
   while other platforms differ in the last digits of their math libraries and in path separators, which are no
   change of a computation; the recorder refuses to run outside Linux. The corpus compares each case value by value:
   values that are not floats must be identical, floats within 1e-12 · max(1, |a|, |b|), or within 1e-6 for a case
   whose record carries `"iterative": "<the optimizer and what it solves>"`. The flag goes only on a case whose own
   run enters an iterative SciPy optimizer, never on its closed-form siblings, and such a case writes no file.
   Hydrolog flags 35 of its 405 cases: the rating-curve fit, the GEV/Weibull shapes by brentq and the Nelder-Mead
   maximum likelihood and least squares of flood-frequency and low-flow, the Snyder and Lutz shape roots, Manning's
   normal depth in Muskingum-Cunge. It holds 57 commands (Hydrolog's 58 but `gui serve`) and 405 cases: 124 catalog
   examples, 2 catalog examples without their written file and 279 more (321 results, 61 `validation_error`, 12
   `calculation_error`, 11 `data_error`), each equal bit for bit to Hydrolog `0.12.0`'s result (`696feef`) under the
   same conditions. The input files under `tests/reference/` keep their bytes
   (`.gitattributes`: `tests/reference/** -text`), as those of `tests/fixtures/` do.
6. **Hydrolog's human output stays Hydrolog's.** The CLI's text keeps the layouts of `0.12.0` through Szkarpawa's
   hooks: `Tool.renderers` (the lines of `view attribution`; `report generate` without `--output` prints the Markdown
   alone, a `Rendered(lines, title=False)`), `Tool.interval_estimates` (`quantiles` and `annual_median_values` show
   their `intervals` beside each estimate) and `Tool.result_view` (a result's `schematic` document, as
   `route network --include-schematic` returns it, shown as one line of its nodes, lines and grid, and
   `schematic_svg` by its size). Szkarpawa `0.2.0` adds the last two hooks and the plain rendering at step F2's
   request; the generic layout of every other result is the one Hydrolog's `cli/render.py` had.

## Consequences

- The release that carries this is `0.13.0`, a minor release: it removes public Python names and changes a few
  outputs, while every command, option, result field, error code and exit code of `0.12.0` stays, and every result
  for the same input and options is the same (the corpus records them at version 1).
- **Removed Python names**, with their replacements ([`docs/CHANGELOG.md`](../CHANGELOG.md), „Removed”): from `hydrolog.catalog`
  `data_commands`, `get_command`, `command_schema`, `validate_command`, `check_command`, `run_command`,
  `format_command`, `parse_command`, `capture_warnings`, `catalog_document`, `input_schema`, `Command`, `Option`,
  `CommandResult`, `Document`, `ParsedCommand` and `NoticeSpec` (the functions of `hydrolog`, or `TOOL`'s methods;
  the classes from `szkarpawa`); from `hydrolog.operations` `config_show`, `ConfigShow`, `commands_list`,
  `commands_schema`, `commands_guide`, `commands_batch`, `BatchFailure`, `BatchResult` and `GuideDocument`
  (Szkarpawa's `szkarpawa.catalog.config` and `szkarpawa.catalog.meta`, or `run_command`); the packages
  `hydrolog.cli.*`, `hydrolog.mcp.*` (`create_server` is `szkarpawa.mcp.server.create_server(TOOL, ...)`) and
  `hydrolog.server.*` (`szkarpawa.server.create_app(TOOL, ...)`, `szkarpawa.nogat_logging`); `hydrolog.agent_guide`;
  the private framework modules; the framework's warnings of `hydrolog._warnings` (`OutsideApplicability`,
  `OutsideUnverifiedRange`, `UnreferencedFormula`, `Deprecated`, `warn_outside_applicability`, `warning_code`,
  `render`, `typical_range_fields`), now `szkarpawa`'s.
- **Behaviour that changes** (documented, not defects): `commands list`, `commands schema` and every envelope carry
  `computation_version` (optional fields within `/1`, AGI-4.1); `NOTICES` lists the framework's codes first, then
  Hydrolog's; `config show` lists the server key `HYDROLOG_API_KEY` (and `_FILE`) before the admin key and has the
  framework's summary („… of the tool …”, one line of `AGENTS.md`); the hint of
  `internal_error` says „the tool's version”; the MCP instructions open with Szkarpawa's first sentence, which
  carries Hydrolog's summary; OpenAPI's `info` has Szkarpawa's summary and no `license`; the CLI's help opens with
  „Hydrolog: <summary>”; `format_command` writes an option given by a former name under its current name; the
  progress of `commands batch` counts calls; the hint of `missing_dependency` for `hydrolog mcp` and
  `hydrolog server` names Szkarpawa's extras (`szkarpawa[mcp]`, `szkarpawa[server]`, the same packages as
  Hydrolog's extras of those names).
- `except hydrolog.HydrologError` also catches an error Szkarpawa raises for Hydrolog (the same class), and a
  `HydrologWarning` filter no longer catches `OutsideApplicability` (filter `szkarpawa.SzkarpawaWarning`).
- A defect of the framework is fixed in Szkarpawa and reaches Hydrolog by a new pin; Hydrolog's gate tests its own
  behaviour through the framework, and Szkarpawa's tests cover the framework (the ports of Hydrolog's framework
  tests are deleted here, not kept twice). Contract tests read Nogat's schemas and the registry from
  `szkarpawa.schemas`.
- Hydrograf's and Hydraulik's imports are unchanged; Obserwator can key a stored result by
  `(program, command, computation_version)` (its step O1).

## Rejected

- **Keeping Hydrolog's framework beside Szkarpawa's** (two versions of one class in a process, two fixes per defect;
  ECO-106).
- **Aliases of the removed names** (`hydrolog.catalog.run_command`, `hydrolog.mcp.create_server`, …): no consumer of
  the ecosystem imports them (Hydrograf imports `hydrolog.catalog.NOTICES` only), and Nogat's exception for
  deprecated aliases (ECO-108) covers the commands that move to Statystyk and Meteorolog, not the framework.
- **Szkarpawa's generic text output for Hydrolog's commands**: it would change what a person reads at the terminal
  for `stats flood-frequency`, `route network` and `report generate`; the hooks keep Hydrolog's layouts.
- **A computation version above 1 at the start**: the results are those of `0.12.0`; 1 is where CMP-2.9 starts.
