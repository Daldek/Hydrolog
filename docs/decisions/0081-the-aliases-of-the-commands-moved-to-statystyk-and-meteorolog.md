# 0081. The aliases of the commands moved to Statystyk and Meteorolog, the library cut and the GUI on Statystyk

- Status: accepted
- Date: 2026-12-08
- Amended by [ADR-0089](0089-the-web-gui-leaves-hydrolog.md) (2026-12-24): Hydrolog no longer serves Statystyk's REST
  API; Latarnik calls `statystyk server`
- Builds on: the decision of 2026-12-06 on the computation tools; Nogat ECO-108 (Hydrolog's deprecated aliases of
  the moved commands through `0.14.x`, a bounded exception
  to principle 12), CMP-2.9 (`computation_version` and the reference corpus) and CMP-6.11 (the simulated coverage of
  an interval); [ADR-0080](0080-hydrolog-on-szkarpawa.md) (Hydrolog on Szkarpawa, the corpus); Szkarpawa `0.4.0`
  (`Command.replaced_by`, `Tool.listed_commands()`, `Tool.removed_in`), Statystyk `0.2.1` and Meteorolog `0.1.1`
  (pinned by their tags)
- Amends: [ADR-0074](0074-intervals-of-the-quantiles-and-of-the-median-annual-flow-duration-curve.md) (the coverage
  of the intervals, simulated nightly, is Statystyk's with the interval specs) and
  [ADR-0075](0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md) (the GUI's server also serves
  Statystyk's REST API beside the page)

## Context

The general statistics of Hydrolog `0.12.0` were cut into Statystyk (`statystyk`) and
the meteorological statistics into Meteorolog (`meteorolog`), each a Nogat computation tool on Szkarpawa with its own
CLI, MCP server, REST server and Python functions, and with results equal to Hydrolog's on the corpus inputs they
share. Fifteen of Hydrolog's 63 commands now have a replacement there:

| Hydrolog `0.13.0` | Replacement |
|---|---|
| `stats flood-frequency` | `statystyk series frequency` |
| `stats mann-kendall` | `statystyk series trend` |
| `stats homogeneity` | `statystyk series homogeneity` |
| `stats harmonics` | `statystyk series harmonics` |
| `stats seasonality` | `statystyk series seasonality` |
| `stats threshold-events` | `statystyk series threshold-events` |
| `stats duration-curve` | `statystyk series duration-curve` |
| `stats daily` | `statystyk aggregate daily` |
| `stats monthly` | `statystyk aggregate monthly` |
| `meteo precipitation` | `meteorolog climate precipitation` |
| `meteo spells` | `meteorolog climate spells` |
| `meteo spi` | `meteorolog climate spi` |
| `meteo temperature` | `meteorolog climate temperature` |
| `meteo snow` | `meteorolog climate snow` |
| `meteo hydrothermal` | `meteorolog climate hydrothermal` |

Obserwator (up to `3.8`) and Retman call these commands as a program and check the envelope's `schema` and `tool`;
ECO-108 lets Hydrolog keep them for one minor version as deprecated aliases, so that the consumers move to the new
programs on their own schedule, and removes them in `0.15.0`. The hydrological statistics
(characteristic values, low flows, baseflow, regime, signatures, runoff volumes, the hydrological year) stay
Hydrolog's. The GUI's „Statystyka przepływów” and „Wszystkie polecenia” computed the moved analyses through
Hydrolog's own routes.

## Decision

1. **An alias is the 0.13.0 declaration with `replaced_by`.** Each of the fifteen commands keeps its declaration of
   `0.13.0` (options, result schema, examples, Polish texts) and gains `replaced_by`, the replacing command as its
   program's command line names it; `TOOL.removed_in` is `"0.15.0"`. Szkarpawa `0.4.0` then leaves it out of every
   listing (`TOOL.listed_commands()`): `commands list`, `commands schema` of the whole catalog, the CLI help (the
   `meteo` group is gone from it), the MCP tool list and its families (`--tools core` no longer has
   `hydrolog_stats_flood_frequency`), OpenAPI, `nogat-server/1`, `AGENTS.md` and `llms.txt`. It still runs by its
   name, `operation_id`, MCP tool, REST route, job and `commands batch`.
2. **An alias runs its replacement nested.** Its operation (`hydrolog.operations.stats`, `hydrolog.operations.meteo`)
   calls `hydrolog.operations._replaced.run_replacement(replaced_by, options)`, which loads `<program>.tool:TOOL`
   and runs that tool's `run_command` with the options of the call and its `allowed_dirs`. The replacing command
   validates the options, computes and gives the result and the notices; its errors propagate unchanged; the
   providers' lines and `formula_versions` of its run reach Hydrolog's envelope.
3. **The envelope stays Hydrolog's.** An alias answers `hydrolog-result/1` with `tool` `hydrolog` and the result schema
   of `0.13.0` (`hydrolog-stats-daily/1`, …), since Obserwator up to `3.8` checks both. Its first notice is
   `deprecated` (level `warning`, `details` `{name, replacement, removed_in: "0.15.0"}`); the result, the other
   notices and the errors are the new tool's, which equal Hydrolog `0.13.0`'s.
4. **`computation_version` 2.** The corpus's canonical form keeps every notice's `level`, `code` and `details`
   (CMP-2.9), so the leading `deprecated` is a changed result for the same input and options: the fifteen commands
   are at version 2, their corpus re-recorded in the same commit. Every case is otherwise identical to `0.13.0`'s
   (107 cases in 15 files; results, notices, `formula_versions` and error documents compared in full).
5. **The contract test holds each alias to its replacement** (`tests/contract/test_replaced_commands.py`): the
   fifteen replaced commands are exactly the moved ones and each runs its `replaced_by`; the replacement declares
   each option of the alias alike; every case of the alias's corpus gives, on the replacement, the recorded result,
   notices and error without the result's `schema` and the leading `deprecated`; every notice code of an alias's
   corpus is in `hydrolog.catalog.NOTICES`; an alias answers in Hydrolog's envelope; no listing names an alias.
6. **The library cut.** `hydrolog.statistics` keeps the hydrological statistics only (`_hydrological_year`,
   `baseflow`, `characteristic`, `low_flows`, `regime`, `signatures`, `volumes`); the meteorological modules
   (`meteo_*`, `_climate`) and the general ones (`frequency`, `intervals`, `homogeneity`, `stationarity`,
   `harmonics`, `seasonality`, `events`, `duration`, `_types`, `high_flows`), the daily and monthly statistics and
   the four estimators of `characteristic` are deleted with their specs and tests. The kept modules use Statystyk's
   public API (`statystyk.frequency.fit_maximum_likelihood` and `gev_quantiles`, `statystyk.intervals`,
   `statystyk.events.threshold_runs`, `statystyk.duration.exceedance_values`, the names of `statystyk._types.__all__`)
   with identical results (every corpus case of the six hydrological `stats` commands equal to the last bit); where
   Statystyk keeps a helper private, Hydrolog has a small private copy (the sources and constraints of the low-flow
   fit, `_normalised` and `_exceedance` of the signatures). `hydrolog.visualization` loses the plots of the moved
   analyses (`plot_frequency_curve`, `plot_frequency_comparison`, `plot_daily_characteristics`,
   `plot_monthly_statistics`), `hydrolog._warnings` the warnings only they raised (`ShortRecord`,
   `KsTestApproximate`, `DistributionLeftOut`, `OutsideSupport`); the notice codes the aliases emit stay in `NOTICES`
   (all 25 of Statystyk's and those of Meteorolog's climate commands). `_ranges`' `flood_frequency` range stays for the
   alias's declaration.
7. **The interval coverage leaves with the interval specs.** The specs of the intervals are Statystyk's, so their
   simulated coverage (CMP-6.11), the records `tests/fixtures/formulas/interval-coverage.json`, the pytest marker
   `nightly` and the nightly CI job are removed here; Statystyk holds the same records.
8. **The GUI computes the moved statistics on Statystyk.** `hydrolog gui serve` mounts Statystyk's REST API (Szkarpawa's
   server of `statystyk.tool.TOOL`) at `statystyk/api/v1/` beside the page (`hydrolog server` alone does not):
   - its request workers start and stop with the GUI's lifespan (the same `workers` and run timeout as Hydrolog's
     API); its job worker starts only with a first job;
   - its runs count in the daily totals (`analyses_run`), its requests in the request limit of a public GUI, each
     with one access-log record, its refusals in `statystyk-error/1`;
   - its `nogat-server/1` names the page as `gui: "../../../"`, because Szkarpawa's `Page.gui` is a string (an open
     point, see Consequences).

   „Statystyka przepływów” runs `statystyk series frequency` and `statystyk series homogeneity` with the same options
   and numbers; „Wszystkie polecenia” offers Hydrolog's listed commands and Statystyk's analyses (`series *`,
   `aggregate *`), and no meteorology. Old addresses of a moved command (`#commands/stats/mann-kendall`) open its
   replacement, an old `#commands/meteo/…` says Meteorolog computes it now, and the stored inputs
   `hydrolog-gui/commands/1` move once to the replacements (the meteorological ones are dropped).

## Consequences

- The release is `0.14.0`, a minor release: Python names go, the fifteen commands answer with a new first notice at
  `computation_version` 2, and every value is unchanged. Upgrade notes and the removed names are in
  [`docs/CHANGELOG.md`](../CHANGELOG.md).
- **`0.15.0` removes the aliases** with their declarations, operations, corpus files, `_ranges`' `flood_frequency`
  and the notice codes only they emit, the CLI interval-layout tests that run them, `TOOL.interval_estimates`'
  `annual_median_values`, and the dependency on Meteorolog. Statystyk stays a dependency (the hydrological
  statistics and the GUI use it).
- The fifteen operation functions of `hydrolog.operations` take keyword options that the replacing command
  validates (a `None` item of `values` is now refused when called directly) and return the replacing tool's result
  objects; `hydrolog.operations.FloodFrequencyResult` and `HomogeneityAnalysis` are removed.
- `stats low-flow`'s envelope's `formula_versions` gains `fit_maximum_likelihood` (Statystyk's search, the same
  code as Hydrolog's former private one); its results are unchanged.
- The handbook's chapters of the moved formulas (7, 10, 11) point to Statystyk and Meteorolog and to their text at
  tag `v0.13.0`; neither tool has a handbook yet, so that text lives only in git history.
- **Open:** Statystyk's `nogat-server/1` under the GUI names a `gui` that is Hydrolog's page; if Nogat reads `gui` as
  the tool's own GUI, Szkarpawa's `Page.gui` should become optional (a `request` issue in Szkarpawa's repository).
- Hydrograf and Hydraulik import none of the removed names and re-pin in the next release set (REL-5.3).

## Rejected

- **The GUI on the alias routes** (`api/v1/stats/flood-frequency`, …): they are gone in `0.15.0`, and the page would
  show the `deprecated` notice on every run.
- **Keeping `computation_version` 1 by leaving the notice `deprecated` out of the corpus**: the canonical form keeps
  every notice (CMP-2.9); an exception for one code is a change of the standard, a Nogat decision.
- **Aliases that call the new tools' operation functions directly**: they would skip the replacing command's option
  validation and its notices, so an alias's result could differ from its replacement's.
- **Copying Statystyk's code into Hydrolog** for the hydrological statistics: two copies of one estimator, two fixes
  per defect; only the small helpers Statystyk keeps private are copied.
