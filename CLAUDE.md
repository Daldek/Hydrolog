# Hydrolog: instructions for agents developing the project

Hydrolog is a Python library, CLI (`hydrolog`) and MCP server for hydrological
calculations (time of concentration, SCS-CN, unit hydrographs, hydrological flow
statistics, hydrologic soil groups), built on Szkarpawa (`szkarpawa`), the framework of the
Nogat computation tools (ECO-106, ADR-0080). The general statistics of a series are
Statystyk's (`statystyk`) and the meteorological ones Meteorolog's (`meteorolog`); Hydrolog
keeps the hydrological statistics, on Statystyk's library (ECO-108, ADR-0081; 0.15.0
removed the fifteen aliases of 0.14.x). Profile `tool` (DEV-1.1). It has no data store and downloads
nothing: Kartograf and Obserwator supply the input files, and a design rainfall takes the
depth the user gives (ADR-0083). User documentation:
[README.md](README.md). Nogat standard 1.12, in preparation (the pinned release of
Szkarpawa provides its schemas and error registry):
[DEVELOPMENT_STANDARDS](https://github.com/Daldek/Nogat/blob/main/standards/DEVELOPMENT_STANDARDS.md),
[AGENT_INTERFACE](https://github.com/Daldek/Nogat/blob/main/standards/AGENT_INTERFACE.md),
[DOCUMENTATION_STANDARDS](https://github.com/Daldek/Nogat/blob/main/standards/DOCUMENTATION_STANDARDS.md).

## Critical rules

- Work on a topic branch `<type>/<topic>` from `develop`; Conventional Commits in English
  (DEV-4.1); no AI attribution in messages (DEV-4.3); git identity is set per
  repository (DEV-4.2).
- Without the maintainer's approval in the session never merge, tag, publish or rewrite
  shared history (DEV-3.3).
- Run `scripts/gate.sh` before every commit and do not commit while it fails (DEV-7.6).
- Generated files (`AGENTS.md`, `llms.txt`, `interface/`) are never edited by hand:
  regenerate them with `hydrolog commands guide` and Szkarpawa's snapshot command (see
  Commands); a contract test compares them with the generator (DEV-10.4, AGI-4.5).
- The handbook `docs/podrecznik/` (Polish, CC BY 4.0, Nogat DOC-1.2) teaches the formulas
  of Hydrolog, Statystyk and Meteorolog, which is a development dependency for it alone.
  Its frames are generated from the specs of the three by
  `uv run scripts/generate_handbook.py`, with the Polish texts of
  `docs/podrecznik/_specs_pl.toml`; a changed text of a spec the handbook shows, also one
  that a new pin of Statystyk or Meteorolog brings, stops it until its Polish entry is
  reviewed (the error gives the new `en_sha256`), and `--template NAME` prints the entry of
  a new formula. A name that two tools have is Hydrolog's; the other's is `TOOL/NAME`.
- The catalog (`src/hydrolog/catalog/groups/`) is the single source of truth for the
  library API, CLI, MCP tools and guides (AGI-1.1). Add a command there, not in the CLI.
  `src/hydrolog/tool.py` declares Hydrolog (`TOOL`) to Szkarpawa, which makes every
  interface from it; the framework (catalog model, dispatch, envelope, CLI, MCP,
  `hydrolog server`, `config show`, `commands *`) is Szkarpawa's: a change there is a
  `request` issue in Szkarpawa's repository, never a copy here (ADR-0080). Hydrolog declares
  no `replaced_by` and no `removed_in`: the aliases that ECO-108 allowed through 0.14.x
  ended with 0.15.0 (ADR-0081).
- Every command declares `computation_version` (Nogat CMP-2.9): raise it whenever the
  command's result or error for the same input and options can change (a formula, a
  default, input handling, a dependency's numerics, a new output field; not a new option
  whose default keeps the result), and re-record its reference corpus in the same commit:
  `uv run python -m tests.contract.test_reference_corpus "<group> <verb>"` (no name: every
  command; it records under a fixed report date, which the
  bare `python -m szkarpawa.testing.corpus record` would not). A new command records its
  corpus the same way. The gate fails, naming the command, on a changed result under an
  unchanged version (`tests/contract/test_reference_corpus.py`). The corpus is recorded and
  checked on Linux only (ECO-097): the test is skipped elsewhere and the recorder refuses
  to run there. The corpus compares each case value by value: values that are not floats
  must be identical, floats within 1e-12 · max(1, |a|, |b|), or within 1e-6 for a case
  whose record carries `"iterative": "<the optimizer and what it solves>"`. Put the flag
  only on a case whose own run enters an iterative SciPy optimizer, never on its
  closed-form siblings; such a case writes no file. Input files under `tests/reference/`
  keep their bytes (`.gitattributes`: `-text`).
- Code, comments, docstrings, commit messages and docs are English (DEV-2.1); human
  output is Polish by default and English with `--lang en`; machine output is English.
- Option names carry the unit (`area_km2`, `tc_min`, `slope_m_per_m`; DEV-8.2) and
  docstrings state units in brackets (`[km2]`; DEV-9.2).
- Errors use the registry codes only (ERR-1); finer precision goes to
  `details.reason`. The registry and Nogat's schemas are Szkarpawa's copies
  (`szkarpawa.schemas`); `hydrolog.exceptions.ERROR_CODES` lists the codes Hydrolog uses.
- A change to a command, option, result schema or error code is a public-interface
  change: start with a plan (DEV-17.4) and record decisions as ADRs.

## Environment and commands

```bash
uv sync --locked --all-extras      # environment in .venv (DEV-6.2, DEV-6.3)
scripts/gate.sh                    # ruff format, ruff check, mypy, pytest + coverage, commits
uv run pytest tests/unit -q        # a part of the tests
uv run hydrolog --help             # the CLI
uv run hydrolog mcp --allow-dir .  # the MCP server (stdio)
uv run hydrolog server                   # the REST server /api/v1 on 127.0.0.1:8070 (extra [server])
uv run hydrolog gui serve --no-browser   # the web GUI on 127.0.0.1:8070 (extra [gui])
HYDROLOG_ADMIN_API_KEY_FILE=/tmp/admin.key HYDROLOG_DATA_DIR=/tmp/d uv run hydrolog gui serve --no-browser  # + admin/
uv run --no-sync playwright install chromium   # once: Chromium for the browser tests
# regenerate the guides after changing the catalog, templates or flows:
uv run hydrolog commands guide --format agents --output AGENTS.md --force
uv run hydrolog commands guide --format llms --output llms.txt --force
# the interface snapshot (Nogat AGI-4.5) after changing the catalog, the CLI, the server,
# the GUI's routes or __all__:
uv run python -m szkarpawa.testing.interface write --tool hydrolog.tool:TOOL --directory interface --app api=scripts.interface_apps:api --app gui=scripts.interface_apps:gui
```

Python 3.12 or newer. The tests are offline: Hydrolog makes no network request, and the browser
tests fail on any request to a route the page no longer has. Coverage floor 80%.
The browser tests of the GUI (`tests/e2e`, Playwright) run in the gate and need Chromium
(installed as above).

- A change of an example, a result, a label or the layout of the GUI page updates its user
  guide (`src/hydrolog/gui/web/guide/`, Polish): the numbers of the shipped examples
  (`data-example`, compared with the computed page by `tests/e2e/test_smoke.py`) and the
  pictures (`guide/img/`: 1440 x 900 in the light theme, a 390 px phone in the dark one,
  PNG of 256 colours).
- Tests never use the developer's data directory, state directory or `nogat.toml`: give
  `create_app(data_dir=tmp, config={...})`, `create_app(log=ServerLog(..., tmp))`
  (`szkarpawa.nogat_logging.ServerLog`) or `HYDROLOG_STATE_DIR`. A public GUI
  (`[nogat.operator]`, ADR-0034) is served by the e2e fixtures `public_server` and
  `limited_server`.
- Never edit Nogat's copied files (`gui/web/nogat/`, ADR-0027): copy them again from
  Nogat. Nogat's schemas, error registry, `nogat_formulas.py` and `nogat_logging.py` are
  Szkarpawa's copies, taken through it; Hydrolog keeps none (ECO-106).
- Keep the page without a session and without cookies: nothing of a person's stays on the
  server; the page reads their files in the browser and sends the data inline (ADR-0075).
- „Zgłoś uwagę” and the admin panel (`gui/_feedback.py`, `gui/_admin.py`), a public GUI
  (`gui/_public.py`, `gui/_terms.py`) and the logs of `gui serve` are described in
  [docs/USAGE.md](docs/USAGE.md#8-the-web-gui); the admin routes answer only with
  `keys/hydrolog-admin-api.key` or the file `HYDROLOG_ADMIN_API_KEY_FILE` names.
- A test's client asks for `localhost` (`tests/integration/_client.py`), since the server
  refuses another `Host`; `tests/conftest.py` keeps the machine's key files out, and its
  fixture `key_file` writes the test's own.
- A change that touches docs ships with its CHANGELOG entry (DOC-7.2).

## Code map

```
src/hydrolog/
├── tool.py       # TOOL: Hydrolog declared to Szkarpawa (groups, notices, ranges, formulas, lines, guide, renderers)
├── catalog/      # groups/<group>.py declarations (+ GROUP_MODULES), notices.py (NOTICES), inputs.py (series, stations)
├── operations/   # one public function per Hydrolog command (the framework's commands are Szkarpawa's)
├── cli.py, mcp.py                  # the console scripts `hydrolog` and `hydrolog-mcp`: main() over TOOL
├── _render.py                      # the CLI's own layouts: view attribution, report generate, a schematic in one line
├── gui/          # web GUI (extra [gui]): server.py (serve), _app.py (the page of `hydrolog server`, its own routes,
│                 # and Statystyk's REST API mounted at statystyk/api/v1/ beside the page, ADR-0081),
│                 # _feedback.py (reports of „Zgłoś uwagę”, SQLite),
│                 # _admin.py (the admin panel's status and checks), _public.py (a public GUI: request
│                 # limit, daily totals), _terms.py (the regulamin), _extra.py (the extra's check);
│                 # web/ (the page: Preact modules without a build; guide/: the user guide;
│                 # admin/: Nogat's admin panel, the kit shell and admin.js; nogat/: Nogat's tokens,
│                 # marks and GUI kit, copied byte for byte, ADR-0027)
├── _guide.py, _data/agents/        # the agent guide (templates, flows) of AGENTS.md, llms.txt, block
├── exceptions.py                   # Szkarpawa's error classes under Hydrolog's names, ERROR_CODES
├── _warnings.py                    # Hydrolog's own warnings (HydrologWarning(SzkarpawaWarning))
├── _former_names.py, _polish.py    # the old names of renamed options (REMOVED_IN), Polish error texts
├── _field_names.py                 # the fields read by their present and their old names (ADR-0090)
├── _attribution.py                 # the providers' lines (Nogat DEV §20), one source for every product
├── _formulas.py, _ranges.py, nogat_formulas.py   # formula modules, typical ranges, Szkarpawa's reference module
├── routing/      # reaches (lag, muskingum, cunge, cascade, level_pool); network.py (nodes, RoutingNetwork),
│                 # points.py (ControlPointNetwork), rainfall.py, runoff.py, document.py (hydrolog-network/1),
│                 # schematic.py, _layout.py, _svg.py (the metro-style map, hydrolog-network-schematic/1)
├── testing.py    # public builders of the files other projects read (DEV-10.6, ADR-0011, ADR-0012)
├── runoff/ time/ precipitation/ morphometry/ network/ hydrometrics/ soil/
├── statistics/   # the hydrological statistics only (characteristic, low_flows, baseflow, regime, signatures,
│                 # volumes), on Statystyk's public API; the general ones are Statystyk's, the meteorological Meteorolog's
├── reports/ visualization/         # Markdown reports, plots (extra [viz])
tests/{unit,integration,contract,e2e,fixtures,reference}   # reference/: the corpus of CMP-2.9
```

The framework (`szkarpawa`: `catalog/`, `cli/`, `mcp/`, `server/`, `_settings.py`,
`testing/corpus.py`) lives in its own repository,
[Szkarpawa](https://github.com/Daldek/Szkarpawa), a git dependency pinned at
the release set's commit before its new tag.

## Documentation map

| For | Read |
|---|---|
| Why it is the way it is | [docs/DECISIONS.md](docs/DECISIONS.md), [docs/PRD.md](docs/PRD.md), [docs/SCOPE.md](docs/SCOPE.md) |
| Formulas and methods | [docs/COMPUTATION_PATHS.md](docs/COMPUTATION_PATHS.md) |
| Using the library in code | [docs/USAGE.md](docs/USAGE.md) |
| Other tools' files | [docs/INTEGRATION.md](docs/INTEGRATION.md) |
| Changes for users | [docs/CHANGELOG.md](docs/CHANGELOG.md) |

## Session workflow

Start (DEV-17.1): this file, the progress note, `git status`, `git log --oneline -10`;
confirm the branch and list the open GitHub issues labelled `request`. The progress note
and the plans are kept outside the repository (ECO-116); the host's local agent
configuration says where. Work on a topic branch from `develop` (DEV-3.1). End: update the
progress note (DEV-17.3) and the CHANGELOG (DOC-7.2) before the last commit. Change only
this repository (DEV-17.5); a need in another project is a `request` issue in its
repository.

## Cross-project context

Registry entry:
[ecosystem.yaml](https://github.com/Daldek/Nogat/blob/main/ecosystem.yaml) (Hydrolog).
Inputs come from Kartograf (soil rasters, `files[].path` of `--output-dir` downloads) and
Obserwator (series CSV from `series export --output`; Hydrolog does not depend on it;
Obserwator's analyses use their separate pinned Hydrolog 0.12.0
program until they move to Statystyk and Meteorolog). Hydrograf, Hydraulik and Retman
use Hydrolog. Hydrolog depends on
Szkarpawa (ECO-106) and Statystyk (its hydrological statistics and the GUI's statistics);
0.15.0 dropped Meteorolog with the aliases `hydrolog stats …` and `hydrolog meteo …` of
0.14.x (ECO-108, ADR-0081): consumers call `statystyk` and `meteorolog`. Hydrograf and
Hydraulik import `hydrolog.exceptions`, `hydrolog.operations`, `hydrolog.nogat_formulas`,
`hydrolog.catalog.NOTICES`, `hydrolog.testing` and the library packages, which keep their
names. Public are the names of `hydrolog.__all__` and the module `hydrolog.testing`
(`Tool.public_modules`; AGI-7.1): a name a consumer needs goes into `__all__`, lazily, and
Hydrolog itself imports only public names of Szkarpawa and Statystyk.
`tests/contract/test_tool_contract.py` runs Szkarpawa's contract suite on Hydrolog.

## Deviations

- DEV-2.2, DEV-2.3: the text of `report generate` and the labels of `hydrolog.visualization`
  plots are Polish and inline in the code; only the CLI/catalog texts are translated.
- DEV-2.2: the web GUI is Polish only; an English UI comes later.
- DEV-7.3: the tests have one relaxed mypy override (untyped test functions); `src/` is
  `strict`.
- DEV-19.7: a command that writes one file (`--output`) replaces it atomically through a
  temporary file beside the target, not through a `.hydrolog-incoming/` staging directory
  (ADR 0003); `route network` (`--output-dir`, many files) does use the staging directory
  (ADR-0010).
- AGI-4.4: `to_dict()` of a library result does not carry `schema`; the envelope adds it
  to `result` (ADR 0002).
- AGI-5.9: no MCP resources or prompts, tools only.
- AGI section 6 (in part): the GUI's own routes relative to the page (`hydrolog.gui`:
  `api/terms`, `api/feedback`, `api/stats/{event}`, `api/admin/...`, `terms.html`,
  `schemas/`) serve that page only, without a version or OpenAPI; its computations call
  `hydrolog server`'s `/api/v1` (ADR-0075), Hydrolog's REST interface, which agents use
  like the CLI, MCP or Python, and its statistics Statystyk's REST API, which the GUI's
  server mounts at `statystyk/api/v1/` (ADR-0081).
- DOC-4.2: the groups `tc`, `route`, `stats` and `hydrometrics` have one line each in the
  command index of `AGENTS.md` instead of one per command, to keep the guide within 16 KiB
  (ADR-0009, ADR-0022, ADR-0032; `_COMPACT_GROUPS` of `src/hydrolog/_guide.py`); `commands
  list` and `commands schema` still give every listed command.
