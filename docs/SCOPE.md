# SCOPE.md - Hydrolog Project Scope

## Hydrological Toolkit Library

**Version:** 1.11
**Date:** 2026-12-13
**Status:** v0.14.2, a member of Nogat's release round v0.8.0 and, unchanged, of its release set v0.9.0 (2026-12-13, standard 1.9); v0.9.0 was the release of the Nogat ecosystem's standard 1.1 (the releases before it: 0.8.0, the first joint release of the ecosystem, and the patch release 0.8.1)

---

## 1. Introduction

### 1.1 Project Purpose

**Hydrolog** is a Python library, a CLI (`hydrolog`), an MCP server and a web GUI (`hydrolog gui serve`, [ADR-0014](decisions/0014-web-gui-enters-the-scope.md)) that provide tools for hydrological calculations. It is designed as an external dependency for the Hydrograf project and for other systems that need hydrological functions (including Retman and AI agents).

### 1.2 Main Goals

- Generating runoff hydrographs (SCS-CN)
- Computing catchment morphometric parameters
- Generating hyetographs (temporal distribution of rainfall)
- Interpolating precipitation data
- Classifying the river network
- Determining hydrologic soil groups (HSG) from soil texture rasters
- Hydrological flow statistics and hydrometry (the general statistics of a series are Statystyk's and the meteorological statistics Meteorolog's since v0.14.0, [ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md))
- Lumped hydrologic flood routing: lag, Muskingum, Muskingum-Cunge, cascade of linear reservoirs, level-pool reservoir, river network ([ADR-0007](decisions/0007-flood-routing-enters-the-scope.md))
- A single command catalog as the source of truth for the library, the CLI, the MCP server, the REST server, the web GUI and the agent guides
- A REST server of the catalog, `hydrolog server` at `/api/v1`, for Latarnik and other services (Nogat AGI §6, [ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md))
- A browser GUI in Polish, its own process, that computes through the catalog ([ADR-0014](decisions/0014-web-gui-enters-the-scope.md))

### 1.3 Analogy

Hydrolog is analogous to **Kartograf** (spatial data download) and **Obserwator** (IMGW data download) - a modular Python library with a clean API that can be used as a dependency in other projects. Since v0.8.0, like them, it exposes a single command catalog (CLI + MCP + AGENTS.md/llms.txt). It does not depend on Kartograf and depends on Obserwator only through the optional extra `pmaxtp`: Hydrolog downloads nothing but the PMAXTP depth of `precip pmaxtp`, which it fetches through Obserwator ([ADR-0018](decisions/0018-pmaxtp-through-obserwator.md)), and other data files are supplied by external tools.

---

## 2. FUNCTIONAL SCOPE

### 2.1 ✅ IN SCOPE - Functionality

#### 2.1.1 Module `runoff` - Rainfall-Runoff (v0.1.0)

**SCS Curve Number method:**
- Computing maximum retention: `S = 25400/CN - 254`
- Computing initial abstraction: `Ia = 0.2 × S`
- Computing effective precipitation: `Pe = (P - Ia)² / (P - Ia + S)` when P > Ia, otherwise Pe = 0
  - The simplified form `(P - 0.2S)² / (P + 0.8S)` is valid only when Ia = 0.2S
- Antecedent moisture conditions: AMC-I, AMC-II (default), AMC-III

**SCS unit hydrograph:**
- Time to peak: `tp = 0.6 × tc`
- Peak discharge: `qp = 0.208 × A / tp` (A in km², tp in hours)
- Base time: `tb = 5.0 × tp` (full range of the dimensionless UH; the triangular approximation is 2.67 × tp)
- Dimensionless time distribution

**Rainfall → runoff transformation:**
- Discrete convolution: `Q(t) = Pe(t) ⊗ UH(t)`
- Time step: configurable (default 5 min)

**Results:**
- Qmax - peak discharge [m³/s]
- Time to peak [min]
- Runoff volume [m³]
- Runoff coefficient [-]
- Time series: time vs discharge

**Hydrologic soil groups (HSG) - module `soil` (v0.8.0):**
- USDA texture class from clay, sand and silt content (12 classes) and its assignment to HSG A-D (rules from Kartograf 0.8.0, Kartograf ADR-025)
- HSG raster (GeoTIFF `uint8`: 0 - no data, 1-4 are A-D) from clay, sand and silt rasters (e.g. SoilGrids in g/kg) and group areas over the whole catchment or within a bbox rectangle (extra `hydrolog[raster]`)
- USDA-NRCS CN tables for HSG + land cover combinations (`runoff.cn_lookup`) and area-weighted CN (`cn weighted`)
- Downloading soil rasters remains out of scope (Kartograf `download_soil`)

---

#### 2.1.2 Module `precipitation` - Precipitation (v0.1.0 / v0.3.0)

**Hyetographs (v0.1.0):**
- Beta distribution (configurable α, β; default α=2, β=5)
- Block distribution (constant intensity)
- Triangular distribution
- Euler type II design storm of ATV-DVWK-A 118 (`EulerIIHyetograph`), built from the depth-duration curve of one probability (PMAXTP, KOSTRA-DWD or a local formula): the increments of the curve, the peak interval from 0.3 of the duration; until 0.8.1 a fixed `r^-0.7` approximation that took only the total ([ADR-0042](decisions/0042-the-euler-type-ii-storm-from-a-depth-duration-curve.md))

**Interpolation (v0.3.0):**
- IDW (Inverse Distance Weighting)
- Thiessen (Voronoi polygons)
- Isohyetal method (`isohyet_method`)
- Arithmetic mean (`arithmetic_mean`)
- Kriging (optional - not implemented)

**PMAXTP design depth ([ADR-0018](decisions/0018-pmaxtp-through-obserwator.md)):** ✅
- `precip pmaxtp` fetches the PMAXTP depth (IMGW-PIB's atlas of maximum precipitation) of a point in Poland, for one of its 16 durations (5 min to 72 h) and 27 probabilities (0.01 % to 99.9 %), by POT or AMP, from IMGW-PIB through Obserwator (extra `pmaxtp`), with the depths of all 16 durations at the probability (`depth_duration_mm`); the only command that uses the network
- The depth is the `total_mm` of `precip hyetograph` and `hydrograph generate`, and the depths are the curve of their Euler II storm (`depth_duration_mm`, [ADR-0042](decisions/0042-the-euler-type-ii-storm-from-a-depth-duration-curve.md)); those commands do not fetch them, and a depth or a curve from elsewhere is still given as `total_mm` or `depth_duration_mm`

---

#### 2.1.3 Module `time` - Characteristic Times (v0.1.0)

**Time of concentration (tc) - 6 methods** (each declared by a spec, [ADR-0050](decisions/0050-formulas-declared-by-specs.md): its equation, units, constants and applicability ranges are in [FORMULAS.md](FORMULAS.md)):
- Kirpich (1940; Fang et al. 2005, eq. 3.14): the length and slope of the longest flow path
- NRCS lag equation (USDA-NRCS 2010, NEH 630 ch. 15, eq. 15-4b): the length of the longest flow path, the average land slope of the catchment and CN
- Giandotti (1934; Autorità di bacino del fiume Po 2001): area, main channel length and H = mean elevation − outlet elevation
- FAA (AC 150/5320-5B, 1970, fig. 7): overland flow time from the overland length and slope and C
- Kerby (1959; Fang et al. 2005, eq. 3.12): overland flow time from the overland length and slope and N
- Kerby-Kirpich (Roussel et al. 2005; Cleveland et al. 2012): Kerby on the overland segment plus Kirpich on the rest of the longest flow path

**Input parameters** (each method takes those its source defines, [ADR-0019](decisions/0019-tc-from-the-inputs-its-source-defines.md)):
- Length and slope of the longest flow path, from the hydraulically most distant point to the outlet [km, m/m] (Kirpich, NRCS, Kerby-Kirpich)
- Main channel length [km] and mean elevation above the outlet [m] (Giandotti)
- Average land slope of the catchment [m/m] and CN (NRCS)
- Overland flow length and slope, C or N (FAA, Kerby, Kerby-Kirpich)

---

#### 2.1.4 Module `morphometry` - Physiographic Parameters (v0.2.0)

**Geometric parameters:**
- Catchment area [km²]
- Perimeter [km]
- Catchment length [km]
- Catchment width [km]

**Shape indices:**
- Form factor Cf (`form_factor`)
- Compactness coefficient Cz (`compactness_coefficient`, Gravelius)
- Circularity ratio Ck (`circularity_ratio`, Miller)
- Elongation ratio Ce (`elongation_ratio`, Schumm; Polish Cw)
- Lemniscate ratio k (`lemniscate_ratio`, Chorley; Polish Cl)

Their equations, ranges and sources are those of the specs ([`docs/FORMULAS.md`](FORMULAS.md)).

**Morphometric parameters:**
- Elevation: max, min, mean [m a.s.l.]
- Relief [m]
- Catchment slope [%]
- Main stream slope [%]

**Hypsometric curve:**
- Elevation distribution
- Weighted mean elevation

**WatershedParameters - additional optional fields (v0.6.3):**
- `runoff_coeff` - runoff coefficient for the FAA method
- `retardance` - Kerby roughness coefficient (0.02-0.80)
- `overland_length_km` - overland flow length [km] (FAA, Kerby, Kerby-Kirpich)
- `overland_slope_m_per_m` - overland slope [m/m] (FAA, Kerby, Kerby-Kirpich)
- `Lc_km` - distance to the catchment centroid [km] (Nash/Snyder)
- `manning_n` - Manning coefficient (Nash)
- `urban_pct` - percentage of built-up area [%] (Nash)
- `forest_pct` - percentage of forest cover [%] (Nash)

**WatershedParameters - fields added in v0.8.0 ([ADR-0019](decisions/0019-tc-from-the-inputs-its-source-defines.md)):**
- `flow_path_length_km` - length of the longest flow path, from the hydraulically most distant point of the watershed to the outlet [km] (Kirpich, NRCS, Kerby-Kirpich)
- `flow_path_slope_m_per_m` - slope of that path, (elevation of its head - outlet elevation) / length [m/m] (Kirpich, Kerby-Kirpich)

---

#### 2.1.5 Module `network` - River Network (v0.3.0)

**Classification:**
- Strahler method
- Shreve method

**Indices:**
- Bifurcation ratio (`bifurcation_ratio`), Rb = N_u / N_(u+1) of streams
- Drainage density (`drainage_density`)
- Stream frequency (`stream_frequency`), number of Strahler streams / area (Horton 1945)

**Network statistics (`NetworkStatistics`):**
- Number of streams by order (`segment_counts`): a stream of order u runs from where order u
  begins to its junction with a stream of an equal or higher order (Strahler 1957), so a
  lower-order tributary does not split it; for Shreve, the links between confluences
- Mean stream length by order
- Horton's bifurcation and length ratios, for Strahler orders only
- Maximum stream order

---

#### 2.1.6 Module `cli` - CLI (v0.4.0, rebuilt in v0.8.0) ✅

Since v0.8.0 the CLI is generated from the command catalog (`hydrolog.catalog.groups`): 63 commands in 18 groups (list: `hydrolog commands list`), since v0.13.0 by Szkarpawa (`szkarpawa`, the framework of the Nogat computation tools) from Hydrolog's declaration `hydrolog.tool.TOOL` ([ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md)). Syntax: `hydrolog <group> <command> --option value`; global flags `--json`, `--schema`, `--lang pl|en`, `-v`, `-q`, `-V`. The former CLI syntax (v0.4.0-v0.7.0) was removed without aliases.


```bash
# Time of concentration
hydrolog tc kirpich --length-km 2.5 --slope-m-per-m 0.02
hydrolog tc nrcs --length-km 5.0 --slope-m-per-m 0.01 --cn 72
hydrolog tc giandotti --area-km2 100 --length-km 15 --elevation-diff-m 500
hydrolog tc faa --length-km 0.15 --slope-m-per-m 0.02 --runoff-coeff 0.6
hydrolog tc kerby --length-km 0.10 --slope-m-per-m 0.008 --retardance 0.40
hydrolog tc kerby-kirpich --overland-length-km 0.25 --overland-slope-m-per-m 0.008 \
    --retardance 0.40 --flow-path-length-km 5.25 --flow-path-slope-m-per-m 0.005

# CN lookup (TR-55 tables)
hydrolog cn lookup --hsg B --land-cover forest --condition good
hydrolog cn list
hydrolog cn range --land-cover pasture

# SCS-CN calculations
hydrolog scs effective --cn 72 --precipitation-mm 50
hydrolog scs effective --cn 72 --precipitation-mm 50 --amc III

# Unit hydrographs (SCS, Nash, Clark, Snyder)
hydrolog uh scs --area-km2 45 --tc-min 90 --timestep-min 10
hydrolog uh nash --area-km2 45 --n 3 --k-min 30 --timestep-min 10
hydrolog uh clark --area-km2 45 --tc-min 60 --r-min 30 --timestep-min 10
hydrolog uh snyder --area-km2 100 --length-km 15 --centroid-length-km 8 --timestep-min 30

# JSON output (hydrolog-result/1 envelope)
hydrolog uh scs --area-km2 45 --tc-min 90 --json
```

Other groups: `precip`, `hydrograph`, `route`, `morphometry`, `network`, `stats`, `hydrometrics`, `soil`, `report`, `view`, `config`, `gui`, `commands` (and, through 0.14.x, the unlisted `meteo` aliases, [ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)).


---

#### 2.1.6a Operations Layer, Command Catalog and Agent Interfaces (v0.8.0)

- **Command catalog** (`hydrolog.catalog.groups`) - a single source of truth: `Command` and `Option` declarations (English texts with Polish translations, units, ranges, `one_of` groups, examples, `computation_version`), and the registry of notice codes `NOTICES` ([ADR-0015](decisions/0015-catalog-additions-for-the-gui.md)); the model, `command_schema()`, `validate_command()`, `run_command()` and `format_command()`/`parse_command()` (a call as the canonical CLI line and back) are Szkarpawa's since v0.13.0, called through `hydrolog` and `hydrolog.tool.TOOL` ([ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md))
- **Computation versions** (v0.13.0, Nogat CMP-2.9) - every command's `computation_version`, raised whenever its result for the same input and options can change, in `commands list`, `commands schema` and every envelope; the reference corpus `tests/reference/` fails the gate on a changed result under an unchanged version
- **Operations layer** (`hydrolog.operations`) - one public, typed function per command; it composes existing classes and contains no new hydrology
- **Result envelope** `hydrolog-result/1` and error document `hydrolog-error/1` with a closed `ERROR_CODES` registry (CLI exit codes: 1, 2, 3, 4, 5, 6, 7, 9, 12, 13, and 130 after Ctrl-C, 143 after SIGTERM; a batch with failed calls ends with 10 or 11)
- **Serialization** - all result classes have `to_dict()` and `to_json()` (`JsonResultMixin`)
- **Data from files** - series, stations, network segments and catchments as CSV/JSON (including the Obserwator `export_series` export, read without conversion); `WatershedParameters` JSON is the `catchment_characteristics` format in Retman
- **MCP server** (`hydrolog mcp`, extra `hydrolog[mcp]`) - every catalog command is a tool except `gui serve` (`agent_tool=False`, [ADR-0015](decisions/0015-catalog-additions-for-the-gui.md)); file access is restricted to `--allow-dir` directories and writing needs `--allow-writes`
- **Agent guides** - `AGENTS.md` and `llms.txt` generated from the catalog (`hydrolog commands guide`), enforced by a byte-for-byte consistency test
- Plots (`hydrolog.visualization`) remain Python-only, outside the command catalog

---

#### 2.1.7 Module `reports` - Calculation Reports (v0.6.0)

**Generating Markdown reports with LaTeX formulas:**
- `HydrologyReportGenerator` - main report generator class
- `ReportConfig` - configuration (tc method, UH model, table/formula options)
- `FormulaRenderer` - rendering formulas with substituted values
- `TableGenerator` - generating Markdown tables (parameters, time series)

**Report sections:**
- Catchment parameters (geometry, terrain, shape indices)
- Time of concentration (formulas with substituted values)
- Hyetograph (parameters, temporal distribution)
- SCS-CN effective precipitation (S, Ia, Pe with values)
- Unit hydrograph (SCS, Nash, Clark, Snyder - model-specific formulas)
- Discrete convolution (procedure, formulas)
- Water balance (summary table)

**Templates (`templates.py`):**
- Polish headings and labels
- Names of the methods and descriptions of the AMC conditions

---

#### 2.1.8 Module `visualization` - Plots (v0.5.0)

The module requires the extra `viz`: `pip install "hydrolog[viz] @ git+https://github.com/Daldek/Hydrolog.git@v0.9.0"`

**Hyetographs:**
- `plot_hyetograph()` - rainfall intensity plot with an optional cumulative line
- `plot_hyetograph_comparison()` - comparison of total and effective precipitation

**Hydrographs:**
- `plot_hydrograph()` - runoff hydrograph Q(t) with a peak annotation
- `plot_unit_hydrograph()` - unit hydrograph (any model)

**Combined plots:**
- `plot_rainfall_runoff()` - classic rainfall-runoff plot

**UH comparison:**
- `plot_uh_comparison()` - comparison of several UH models on one plot

**Water balance:**
- `plot_water_balance()` - SCS-CN balance visualization (bar or pie)
- `plot_cn_curve()` - P → Pe relation with AMC variants

**Morphometry:**
- `plot_hypsometric_curve()` - hypsometric curve with the HI integral
- `plot_elevation_histogram()` - elevation distribution histogram

**River network:**
- `plot_stream_order_stats()` - network statistics in 3 panels
- `plot_bifurcation_ratios()` - bifurcation ratios by order

**Interpolation:**
- `plot_stations_map()` - map of rain gauge stations with weights

---

#### 2.1.9 Module `statistics` - Hydrological Statistics (v0.7.0; hydrological only since v0.14.0)

- Characteristic flow values (Polish system: NNQ-WWQ)
- Frequency analysis of minimum flows (Fisher-Tippett, fitted by Statystyk's maximum likelihood)
- Detection of low-flow sequences (threshold method)
- Flow regime (Pardé's coefficients, Dynowska's types, Walsh and Lawler's seasonality index)
- Baseflow separation (the Lyne and Hollick filter, Ladson et al. 2013), the baseflow index and the recession constant
- Annual and monthly runoff volumes (station analyses of Obserwator's daily series and IMGW-PIB's half-year files, [ADR-0029](decisions/0029-station-analyses-for-obserwator.md) to [ADR-0031](decisions/0031-regime-seasonality-harmonics-sens-slope-and-baseflow.md))
- Hydrological signatures of the CAMELS data sets ([ADR-0073](decisions/0073-the-signatures-of-camels-pl-as-reference-cases.md))

The general statistics of a series moved to Statystyk in v0.14.0 (Nogat ECO-108, [ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)): the frequency analysis of maximum flows, the homogeneity tests, the Mann-Kendall trend test with Sen's slope, the seasonality of annual extremes, the harmonics of the annual cycle, daily and monthly statistics, flow duration curves, runs beyond a threshold, the goodness-of-fit tests and the AIC; the meteorological statistics of a weather station (the group `meteo`) moved to Meteorolog. Hydrolog's statistics use Statystyk's library, and its commands of the moved analyses are deprecated aliases through 0.14.x, removed in 0.15.0.

---

#### 2.1.10 Module `hydrometrics` - Hydrometry (v0.7.0)

- Rating curve Q = a × (H − H₀)^b
- Frequency and duration analysis of water levels
- Rybczyński method (gauge zones NTW/STW/WTW: low/medium/high water level zones)

---

#### 2.1.11 Module `routing` - Flood Routing (v0.8.0, ADR-0007)

Lumped hydrologic routing of discharge hydrographs (storage and translation); water levels,
inundation, backwater and structures stay with Hydraulik, HEC-RAS and IMGW HD.

- `Hydrograph`: a discharge table at a regular time step (`time_min`, `discharge_m3s`), checked
  as in [ADR-0008](decisions/0008-routing-conventions.md) (no resampling), with the volume under it; read from inline lists or a CSV/JSON
  file (`hydrolog.catalog.inputs.load_hydrograph`)
- `Reach`: the template of a routing element (initial condition, extension of the time axis until
  the outflow has settled, non-negativity, volume balance, notices) and `RoutingResult`
- Lag: `LagReach`, command `route lag` (the outflow is the inflow, shifted in time)
- Muskingum: `MuskingumReach` (sub-reaches inside the positivity window, steps divided when no
  whole number fits), command `route muskingum`
- Muskingum-Cunge: `MuskingumCungeReach` with constant coefficients (the NRCS form: `K = dx / c`,
  `X` from the diffusion of the wave, distance steps inside the positivity window, the rise-time
  rule; a reach with no such grid routed as linear reservoirs with the warning
  `diffusion_dominated`, [ADR-0026](decisions/0026-a-reach-without-a-muskingum-cunge-grid.md)), `TrapezoidalSection` (Manning's rating), command
  `route muskingum-cunge`
- Cascade of linear reservoirs: `CascadeReach` (Nash, Kalinin-Milyukov; the exact response to the
  piecewise-linear inflow from the incomplete gamma function, so no window of stable steps and no
  sub-steps), command `route cascade`
- Level-pool: `LevelPoolReach` (storage indication, the modified Puls method, from a
  storage-outflow table with an optional stage; steps kept inside the limit of the table by
  dividing them; a flood beyond the table is an error), command `route level-pool`
- River network: `RoutingNetwork` (subcatchments, reaches by any method above, reservoirs, junctions
  that add and one outlet; the nodes are evaluated headwaters first, so the order of a document
  changes nothing; a bifurcation is refused), command `route network` over the document
  `hydrolog-network/1`, which `RoutingNetwork.to_document()` also writes
- A subcatchment is given its hydrograph or makes it from a watershed, a runoff model
  (`CurveNumberRunoff`: SCS-CN and a unit hydrograph, as `hydrograph generate`; Nash's n and K
  given or estimated by Lutz from the watershed, [ADR-0024](decisions/0024-nash-by-lutz-from-the-watershed.md)) and a rainfall of its own or the
  network's (`DesignStorm`, `RainfallSeries`, any `RainfallSource`); a new kind of node,
  rainfall, runoff model or reach method is a class in a registry ([ADR-0012](decisions/0012-network-objects-rainfall-and-runoff.md))
- Control points: `ControlPointNetwork` builds the network as an application picks it, outlet first,
  point by point; the residual area and the channel of each point are given by the application
  (Hydrolog does not compute areas and makes up no channel)
- The outflow written by `--output` is a hydrograph table that every `route` command reads;
  `route network` writes one such table per node into `--output-dir`
- Schematic: `RoutingNetwork.schematic()` lays a network out as a metro-style map, the document
  `hydrolog-network-schematic/1` ([ADR-0013](decisions/0013-network-schematic.md)), or draws the cells that the `position` of every node
  gives ([ADR-0023](decisions/0023-positions-and-descriptions-in-the-network.md)); `route network --schematic` draws it as SVG with the values of the run,
  `route schematic` returns the layout without values and computes nothing ([ADR-0015](decisions/0015-catalog-additions-for-the-gui.md)), also of
  the structure alone of a draft whose nodes miss their values (`--structure-only`, [ADR-0025](decisions/0025-the-structure-alone-in-the-schematic.md))
- Not in scope: variable-parameter Muskingum-Cunge and compound sections, kinematic and dynamic
  waves, reservoir operation (gates and release rules: the outflow is the one the table gives;
  plan [`docs/plans/2026-10-24-flood-routing.md`](plans/2026-10-24-flood-routing.md))

#### 2.1.12 Module `gui` - Web GUI (v0.8.0, ADR-0014)

A browser GUI in Polish and in Nogat's visual identity for people who compute with Hydrolog,
started with `hydrolog gui serve` (extra `hydrolog[gui]`: Starlette, uvicorn and Obserwator;
127.0.0.1:8070 by default). The entry point group `nogat.gui`, through which Nogat's GUI platform
was to host it, is removed (the Latarnik plan's G8): Latarnik reaches each tool's own server.

- Five sections: Hydrogram zlewni (one watershed, recomputed after every change), Sieć i trasowanie
  (an editor of the network after HEC-HMS's basin model editor: elements placed on a canvas,
  linked, renamed, described and given their parameters, with undo; the network's rainfall first,
  then the elements, then each subcatchment in Hydrogram zlewni's three steps in a panel beside
  the data; a network handed over by Hydrograf opens laid out, with the origin of each node; the
  network document keeps the positions and descriptions; `route network`), Statystyka
  przepływów (computed by Statystyk, whose REST API the GUI serves at `statystyk/api/v1/`,
  [ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)), Kalkulatory and Wszystkie polecenia (a form generated from the catalog for every
  listed command but `gui serve`, `config show`, `commands guide`, `commands batch`, `view
  attribution`, `soil hsg` and `soil hsg-stats`, and for Statystyk's analyses)
- Every value comes from the catalog through `hydrolog server`, whose routes `api/v1/<group>/<verb>`
  the page calls (`run_command` in warm worker processes; [ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md)); the browser reads a person's
  files, formats, sums series for display, draws, and checks the structure of a network while it
  is edited with the library's rules and reasons (Hydrolog confirms every complete network), and
  computes nothing else
- Exports: CSV, JSON, the Markdown report (`report generate`), a print view (PDF from the browser),
  PNG and the CLI line (written in the browser); the hand-off with Hydrograf as `nogat-handoff/1`
  carrying `hydrolog-network/1`
- `hydrolog gui serve` is `hydrolog server` with the page ([ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md)); beside `/api/v1` the page
  has a few routes of its own (`api/terms`, `api/feedback`, `api/stats/{event}`, `api/admin/...`,
  `terms.html`, `schemas/`), which serve it only and have no stability promise
- No session, no cookie and no upload: the page reads a person's files in the browser and sends
  their data inline, and the server keeps nothing of theirs; no sign-in to the page: beyond
  loopback the server is shared behind an authenticating
  proxy, or opened to everyone as a public GUI (`[nogat.operator]` in `nogat.toml`, [ADR-0034](decisions/0034-a-public-gui-regulamin-limit-logs-totals.md):
  the regulamin at `terms.html`, a request limit per client address, daily totals in
  `<data_dir>/hydrolog/stats.jsonl`)
- „Zgłoś uwagę”: a text and the context the page adds, no contact field, kept in SQLite
  `<data_dir>/hydrolog/feedback.sqlite3`; the operator's admin panel `admin/` is Nogat's kit
  panel `<nogat-admin>` (kit 1.1.0) with „Zgłoszenia”, „Statystyki” and „Stan”, signed in with
  the key of `HYDROLOG_ADMIN_API_KEY` or `HYDROLOG_ADMIN_API_KEY_FILE` ([ADR-0038](decisions/0038-nogats-admin-panel.md))
- `gui serve` keeps Nogat's logs (`nogat-log/1`: access, application and lifecycle, no IP
  address) in `<state_dir>/hydrolog/logs/` and deletes each file 14 days after its date
  ([ADR-0037](decisions/0037-nogats-logs-in-gui-serve.md))
- Each view shows the providers' lines of its data once, in Nogat's strip `<nogat-sources>`,
  whose „Źródła i warunki” opens every line ([ADR-0035](decisions/0035-one-strip-of-the-providers-lines-per-gui-view.md))
- Hydrogram zlewni and Sieć under PMAXTP fetch the depth for the given point, probability,
  duration and method through `precip pmaxtp` (the server runs it; the browser never calls
  IMGW-PIB) and keep it with the inputs ([ADR-0018](decisions/0018-pmaxtp-through-obserwator.md))
- Not in scope: an English UI (later), saved variants or projects, a PDF output, downloading
  series; in the network editor a background map, diversions and withdrawals, and choosing,
  copying or moving several nodes at once (plan [`docs/plans/2026-11-10-network-editor.md`](plans/2026-11-10-network-editor.md)); in
  Sieć a live hydrograph of the chosen subcatchment, an areal reduction of the network's
  rainfall or a PMAXTP point per subcatchment beyond its own rainfall, and urban regression as a
  way of estimating Nash's n and K (plan [`docs/plans/2026-11-10-network-wizard.md`](plans/2026-11-10-network-wizard.md))

---

### 2.2 ❌ OUT OF SCOPE

**Functionality:**
- ❌ Hydraulic flood routing (Saint-Venant solvers, water levels, backwater, bridges and culverts, dam breaks) → Hydraulik, HEC-RAS, IMGW HD; lumped hydrologic routing is in scope (module `routing`)
- ❌ Reservoir operation (gates, release rules); level-pool routing with a given storage-outflow relation is in scope
- ❌ Flood simulations (inundation maps)
- ❌ Water quality modeling
- ❌ Erosion modeling
- ❌ Groundwater modeling
- ❌ Snowmelt modeling
- ❌ Detailed infiltration (Green-Ampt)
- ❌ General statistics of a series (flood frequency, trend, homogeneity, duration curves, seasonality, harmonics, threshold events, daily and monthly statistics) → Statystyk, since v0.14.0 ([ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md))
- ❌ Meteorological statistics of a weather station → Meteorolog, since v0.14.0 ([ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md))

**Data download:**
- ❌ Downloading the digital elevation model (DEM, Polish NMT) (→ Kartograf)
- ❌ Downloading land cover (→ Kartograf)
- ❌ Downloading soil rasters (→ Kartograf `download_soil`); computing HSG from already downloaded texture rasters is in scope (module `soil`, since v0.8.0)
- ❌ Downloading IMGW data (→ Obserwator); Hydrolog reads a ready-made CSV/JSON file from the export. The one exception is the PMAXTP depth of a point, which `precip pmaxtp` fetches through Obserwator ([ADR-0018](decisions/0018-pmaxtp-through-obserwator.md))
- ❌ Writing or reading files on a server: `hydrolog server` takes the data inline and writes nothing ([ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md))
- ❌ Database operations (the GUI's own file of „Zgłoś uwagę” aside)

**Visualizations and reports:**
- ✅ Static plots (matplotlib) - module `visualization` (since v0.5.0)
- ✅ Markdown/LaTeX reports - module `reports` (since v0.6.0)
- ❌ PDF export (→ external tools, e.g. Pandoc); the web GUI's print view leaves the PDF to the browser
- ✅ Interactive charts in the web GUI (inline SVG drawn in the browser from command results, PNG export) - module `gui` ([ADR-0014](decisions/0014-web-gui-enters-the-scope.md))
- ❌ Interactive maps (→ client application)

---

### 2.3 ⏳ FUTURE SCOPE - Planned for the Future

**After v0.9.0:**
- Empirical peak flow formulas (Punzet, Bogdanowicz-Stachy) - project owner decision of 2026-10-19: in scope, but after the release then planned (then 1.0.0, released as 0.8.0: the author's decision of 2026-11-14); not in 0.9.0
- Rational method (Q = CIA) for small catchments
- Parameter calibration
- Uncertainty analysis (Monte Carlo)

**Implemented (since v0.3+):**
- ✅ Nash Cascade (IUH) - `hydrolog.runoff.NashIUH`
- ✅ Clark Unit Hydrograph - `hydrolog.runoff.ClarkIUH`
- ✅ Snyder Unit Hydrograph - `hydrolog.runoff.SnyderUH`
- ✅ CN Lookup (TR-55) - `hydrolog.runoff.cn_lookup`

---

## 3. ARCHITECTURE

### 3.1 Module Structure

```
hydrolog/
├── __init__.py              # Version, main imports
├── exceptions.py            # Shared exceptions (InvalidParameterError)
├── runoff/                  # Rainfall-runoff module
│   ├── __init__.py
│   ├── scs_cn.py           # SCS Curve Number calculations
│   ├── unit_hydrograph.py  # SCS Unit Hydrograph
│   ├── convolution.py      # Discrete convolution
│   ├── generator.py        # HydrographGenerator (rainfall→runoff)
│   ├── nash_iuh.py         # Nash Cascade IUH
│   ├── clark_iuh.py        # Clark IUH
│   ├── snyder_uh.py        # Snyder Synthetic UH
│   └── cn_lookup.py        # CN Lookup Tables (TR-55)
├── morphometry/             # Physiographic parameters
│   ├── __init__.py
│   ├── geometric.py        # Area, perimeter, length
│   ├── terrain.py          # Elevation, slope
│   ├── hypsometry.py       # Hypsometric curve
│   └── watershed_params.py # WatershedParameters (GIS integration)
├── precipitation/           # Precipitation
│   ├── __init__.py
│   ├── hyetograph.py        # Temporal distributions
│   └── interpolation.py    # IDW, Thiessen, isohyet, arithmetic mean
├── network/                 # River network
│   ├── __init__.py
│   └── stream_order.py     # Strahler, Shreve, network indices
├── time/                    # Characteristic times
│   ├── __init__.py
│   └── concentration.py    # tc calculations (6 methods)
├── routing/                 # Flood routing (v0.8.0, ADR-0007)
│   ├── __init__.py
│   ├── hydrograph.py       # Hydrograph (regular-step table), check_table
│   ├── reach.py            # Reach (template), RoutingResult, RoutingNotice
│   ├── lag.py              # LagReach
│   ├── muskingum.py        # MuskingumReach, subreach_window
│   ├── cunge.py            # MuskingumCungeReach, rise_steps
│   ├── sections.py         # TrapezoidalSection (Manning's rating), FlowState
│   ├── cascade.py          # CascadeReach (exact gamma kernel), cascade_weights
│   ├── level_pool.py       # LevelPoolReach (storage indication), timestep_limit_min
│   └── _kernels.py         # Three-point recurrences, shared with ClarkIUH
├── tool.py                  # TOOL: Hydrolog declared to Szkarpawa, which makes the CLI, MCP, REST and guides (v0.13.0, ADR-0080)
├── cli.py, mcp.py           # Console scripts `hydrolog` and `hydrolog-mcp` over TOOL (v0.13.0)
├── _warnings.py             # HydrologWarning: library warnings with stable codes and details (ADR-0015)
├── _pmaxtp.py               # PMAXTP of IMGW-PIB through Obserwator, imported lazily ([pmaxtp] extra, ADR-0018)
├── _attribution.py          # The providers' lines of every product (Nogat DEV §20, ADR-0028)
├── _guide.py                # The agent guide of TOOL: templates and flows of AGENTS.md / llms.txt (v0.13.0)
├── _data/agents/            # Agent guide templates (English)
├── catalog/                 # Command catalog (v0.8.0; the model, dispatch and envelope are Szkarpawa's since v0.13.0)
│   ├── inputs.py            # Series, hydrographs, stations, catchments from JSON or CSV/JSON files
│   ├── notices.py           # NOTICES: Szkarpawa's notice codes and Hydrolog's own, notice() (ADR-0015)
│   └── groups/              # One module per command group (COMMANDS), GROUP_MODULES
├── operations/              # One public function per Hydrolog command (v0.8.0)
├── (server, MCP)            # `hydrolog server` and `hydrolog mcp` are Szkarpawa's (szkarpawa.server, szkarpawa.mcp; ADR-0075, ADR-0080)
├── gui/                     # Web GUI server (v0.8.0, [gui] extra, ADR-0014)
│   └── web/                 # Static files of the page (Preact and htm without a build), Nogat's GUI kit (nogat/), the admin panel (admin/)
├── soil/                    # HSG from soil texture (v0.8.0)
│   ├── texture.py           # USDA texture triangle, texture → HSG (NumPy only)
│   ├── hsg.py               # classify_hsg(), hsg_statistics_array()
│   └── raster.py            # GeoTIFF input/output ([raster] extra)
├── (cli)                    # The CLI is Szkarpawa's (szkarpawa.cli), with Hydrolog's renderers in TOOL (v0.13.0)
├── reports/                 # Report generation (v0.6.0)
│   ├── __init__.py
│   ├── generator.py        # HydrologyReportGenerator
│   ├── formatters.py       # FormulaRenderer, TableGenerator
│   ├── templates.py        # Polish templates and headings
│   └── sections/            # Report sections
│       ├── __init__.py
│       ├── watershed.py     # Catchment parameters
│       ├── concentration.py # Time of concentration
│       ├── hyetograph.py     # Hyetograph
│       ├── scs_cn.py        # SCS-CN effective precipitation
│       ├── unit_hydrograph.py # Unit hydrograph
│       ├── convolution.py   # Discrete convolution
│       └── water_balance.py # Water balance
├── statistics/              # Hydrological statistics (v0.7.0)
│   ├── __init__.py
│   ├── _hydrological_year.py # Hydrological year
│   ├── characteristic.py   # Characteristic values (NNQ-WWQ)
│   ├── low_flows.py        # Fisher-Tippett, low flows, low-flow sequences (on Statystyk's fit)
│   ├── volumes.py          # Runoff volumes
│   ├── regime.py, baseflow.py # Regime, baseflow
│   └── signatures.py       # CAMELS signatures
├── hydrometrics/            # Hydrometry (v0.7.0)
│   ├── __init__.py
│   └── rating_curve.py     # Rating curve, Rybczyński zones
└── visualization/           # Plots (v0.5.0, requires matplotlib)
    ├── __init__.py
    ├── styles.py            # Styles, colors, PL labels
    ├── hyetograph.py         # Hyetograph plots
    ├── hydrograph.py        # Hydrograph plots
    ├── combined.py          # Rainfall-runoff plots
    ├── unit_hydrograph.py   # UH comparison
    ├── water_balance.py     # Water balance, krzywa CN
    ├── morphometry.py       # Hypsometric curve, histogram
    ├── network.py           # River network statistics
    ├── interpolation.py     # Rain gauge station map
    └── statistics.py        # Hydrological statistics (v0.7.0)
```

### 3.2 Dependencies

**Required:**
- Python >= 3.12
- NumPy >= 1.24
- SciPy >= 1.10 (statistical distributions, gamma function, optimization - required since v0.7.0)
- platformdirs >= 4.0 (the user config, data and state directories)
- szkarpawa 0.4.0, statystyk 0.2.1 and, through 0.14.x, meteorolog 0.1.1 (git dependencies pinned by their tags; [ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md), [ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md))

**Optional (extras, `"hydrolog[...] @ git+https://github.com/Daldek/Hydrolog.git@v0.9.0"`):**
- `raster`: rasterio >= 1.3 + pyproj >= 3.6 (commands `soil hsg` and `soil hsg-stats`, `hydrolog.soil.raster`)
- `mcp`: mcp >= 2.3, < 3 (MCP server `hydrolog mcp`)
- `gui`: starlette >= 1.10, < 2 + uvicorn >= 0.54, < 1 + obserwator >= 3.1.0, < 4 (web GUI `hydrolog gui serve`, [ADR-0014](decisions/0014-web-gui-enters-the-scope.md))
- `pmaxtp`: obserwator >= 3.1.0, < 4 (the PMAXTP depth of `precip pmaxtp`, [ADR-0018](decisions/0018-pmaxtp-through-obserwator.md))
- `viz`: matplotlib >= 3.7 + seaborn >= 0.12 (module `visualization`)
- `all`: all of the above

Hydrolog does not depend on Kartograf, and on Obserwator only through the extras `pmaxtp`, `gui` and `all`; the former `spatial` extra (Kartograf) was removed in v0.8.0.

### 3.3 API Design

**Style:** Object-oriented, class-based

```python
# Usage example
from hydrolog.runoff import HydrographGenerator
from hydrolog.precipitation import BetaHyetograph
from hydrolog.time import ConcentrationTime

# Time of concentration
tc = ConcentrationTime.kirpich(length_km=8.2, slope_m_per_m=0.023)

# Hyetograph
hyetograph = BetaHyetograph(alpha=2.0, beta=5.0)
precip = hyetograph.generate(
    total_mm=38.5,
    duration_min=60,
    timestep_min=5
)

# Hydrograph
generator = HydrographGenerator(
    area_km2=45.3,
    cn=72,
    tc_min=tc
)
result = generator.generate(precip)

print(f"Qmax: {result.peak_discharge_m3s:.2f} m³/s")
print(f"Time to peak: {result.time_to_peak_min} min")
```

---

## 4. VERSION ROADMAP

| Version | Scope | Modules | Status |
|--------|--------|--------|--------|
| **v0.1.0** | SCS-CN hydrograph | `runoff`, `precipitation.hyetograph`, `time` | ✅ Released |
| **v0.2.0** | Morphometric parameters | `morphometry` | ✅ Released |
| **v0.3.0** | Interpolation + network | `precipitation.interpolation`, `network` | ✅ Released |
| **v0.4.0** | CLI + Clark + Snyder + CN Lookup | `cli`, `runoff.clark_iuh`, `runoff.snyder_uh`, `runoff.cn_lookup` | ✅ Released |
| **v0.5.0** | Visualization + Lutz method | `visualization`, `runoff.nash_iuh.from_lutz` | ✅ Released |
| **v0.5.1** | SCS peak discharge correction | `runoff.unit_hydrograph`, `morphometry.watershed_params` | ✅ Released |
| **v0.5.2** | Dependency cleanup | `pyproject.toml` | ✅ Released |
| **v0.6.0** | Calculation reports | `reports` | ✅ Released |
| **v0.6.1** | Nash urban regression | `runoff.nash_iuh.from_urban_regression` | ✅ Released |
| **v0.6.2** | UH formulas in reports + metric corrections | `reports`, `runoff.snyder_uh`, `runoff.clark_iuh` | ✅ Released |
| **v0.6.3** | FAA + Kerby + Kerby-Kirpich tc, API audit, WatershedParameters extension | `time.concentration`, `morphometry.watershed_params`, `reports` | ✅ Released |
| **v0.6.4** | WatershedParams extension + UH ordinates + docs audit | `morphometry.watershed_params`, `runoff.generator`, `reports`, `docs` | ✅ Released |
| **v0.7.0** | Hydrological statistics + Hydrometry | `statistics`, `hydrometrics`, `visualization.statistics` | ✅ Released |
| **v0.8.0** | Command catalog, catalog-based CLI, MCP server, HSG, result serialization, calculation fixes, station analyses | `catalog`, `operations`, `mcp`, `soil`, `cli`, `agent_guide` (since v0.13.0 Szkarpawa's), `statistics`, `hydrometrics` | ✅ Released |
| **v0.8.0** | Flood routing | `routing` | ✅ Released ([ADR-0007](decisions/0007-flood-routing-enters-the-scope.md)) |
| **v0.8.0** | Web GUI, standalone and as a Nogat module | `gui`, `catalog` | ✅ Released ([ADR-0014](decisions/0014-web-gui-enters-the-scope.md), [ADR-0015](decisions/0015-catalog-additions-for-the-gui.md)) |
| **v0.8.1** | Defect fixes: rating curves, low-flow thresholds, the SCS unit hydrograph of a long step, warnings, GUI time axis | `hydrometrics`, `statistics`, `runoff`, `gui` | ✅ Released |
| **v0.9.0** | Formulas declared by specs with `formula_versions` (Nogat's computation standard), gross formula defects fixed, notice `outside_applicability`, file names of Nogat DEV-19.21, ČHMÚ as `chmu`, Nogat standard 1.1 | `nogat_formulas`, every computing module, `catalog`, `gui` | ✅ Released |
| **v0.10.0** | Intervals of the quantiles and of the median annual flow-duration curve; five hydrological signatures with CAMELS-PL 2.1.0 as reference cases (patches v0.10.1, v0.10.2) | `statistics`, `gui` | ✅ Released ([ADR-0073](decisions/0073-the-signatures-of-camels-pl-as-reference-cases.md), [ADR-0074](decisions/0074-intervals-of-the-quantiles-and-of-the-median-annual-flow-duration-curve.md)) |
| **v0.11.0** | `hydrolog server` (REST `/api/v1` of the catalog, jobs) and the web GUI as its client; the charts of Nogat's kit chart module (patch v0.11.1: English identifiers, Open Graph tags) | `catalog`, `gui` | ✅ Released ([ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md) to [ADR-0078](decisions/0078-the-start-pages-open-graph-tags-from-nogat-gui.md)) |
| **v0.12.0** | The parts of the homogeneity tests, the short months of a winter; the deprecated names of 0.11.x removed | `statistics`, `catalog` | ✅ Released ([ADR-0079](decisions/0079-the-parts-of-the-homogeneity-tests-and-the-short-months-of-a-winter.md)) |
| **v0.13.0** | Hydrolog on Szkarpawa: the framework a dependency, `computation_version` and the reference corpus (Nogat plan `2026-12-06-computation-tools`, F2) | `tool`, `catalog`, `operations`, every group module | ✅ Released ([ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md)) |
| **v0.14.0** | The general statistics moved to Statystyk and the meteorological statistics to Meteorolog, with deprecated aliases (Nogat plan `2026-12-06-computation-tools`, H1; patches v0.14.1, v0.14.2: a test tolerance and Obserwator's pin `v3.9.8`) | `statistics`, `catalog`, `operations`, `gui` | ✅ Released ([ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)) |
| **v0.15.0** | The fifteen aliases and the dependency on Meteorolog removed | `catalog`, `operations` | Planned ([ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)) |

---

## 5. LIMITATIONS

### 5.1 Methodological limitations

- **SCS-CN:** For catchments < 250 km² (a limitation of the USDA method)
- **Uniform rainfall:** An assumption for small catchments
- **AMC-II conditions:** Default (average)
- **Routing is lumped:** uniform rainfall over the network, inflow at the upstream end of a reach, no lateral inflow, no losses; hydraulic effects are not computed

### 5.2 Technical limitations

- **Pure Python + NumPy:** No dependency on GeoPandas/Shapely in the core
- **Input data:** NumPy arrays, lists, dictionaries; in the CLI/MCP, CSV/JSON files and GeoTIFF rasters (not Shapefile)
- **Thread-safe:** Classes are thread-safe (no global state)

---

## 6. EXTERNAL DEPENDENCIES

| Library | Purpose | Required |
|------------|-----|----------|
| NumPy | Numerical computation | Yes |
| szkarpawa | The framework of the Nogat computation tools: catalog model, envelope, error registry, CLI, MCP and REST servers (Nogat ECO-106, [ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md)); a git dependency pinned by tag | Yes (since v0.13.0; its extras `mcp` and `server` follow Hydrolog's) |
| SciPy | Gamma function (Nash IUH), statistical distributions (`statistics`) | Yes (since v0.7.0) |
| statystyk | The general statistics that the hydrological statistics, the GUI's statistics and the `stats` aliases use (Nogat ECO-108, [ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)); a git dependency pinned by tag | Yes (since v0.14.0) |
| meteorolog | The `meteo` aliases only ([ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)); a git dependency pinned by tag | Yes, through 0.14.x (0.15.0 drops it) |
| Obserwator | IMGW data: measurement series (Hydrolog reads its CSV export) and the PMAXTP depth of `precip pmaxtp` | No (extra `[pmaxtp]`, repeated in `[server]`, `[gui]` and `[all]`; `obserwator>=3.1.0,<4`, the tag `v3.9.8` pinned in `[tool.uv.sources]`) |
| rasterio, pyproj | GeoTIFF rasters for HSG | No (extra `[raster]`) |
| mcp | MCP server (Szkarpawa's) | No (extra `[mcp]`) |
| starlette, uvicorn | `hydrolog server` and the web GUI server (Szkarpawa's server) | No (extras `[server]` and `[gui]`, both also bringing Obserwator) |

**Hydrolog contains one data download function, `precip pmaxtp` (the PMAXTP depth of a point, through Obserwator, [ADR-0018](decisions/0018-pmaxtp-through-obserwator.md)); everything else comes as files:**
- Measurement series → Obserwator (`series export` to CSV)
- Rasters (DEM, land cover, soil) → Kartograf; Hydrolog does not depend on Kartograf

---

## 7. SUCCESS CRITERIA

### 7.1 Quality

- ✅ Test coverage > 80%
- ✅ Type hints for all public functions
- ✅ Docstrings (NumPy style) for all public classes/methods
- ✅ API documentation (Sphinx/MkDocs)

### 7.2 Functional

- ✅ Results consistent with hand calculations (±1%)
- ✅ Validation against literature examples (USDA TR-55)
- ✅ Edge case handling (CN=100, tc=0, etc.)

### 7.3 Performance

- ✅ Hydrograph generation < 100 ms for typical data
- ✅ No memory leaks for large datasets

---

## 8. LICENSE

**MIT License** - permissive, compatible with use in open-source and commercial projects.

---

**Document version:** 1.11
**Last updated:** 2026-12-13
**Status:** v0.14.2, a member of Nogat's release round v0.8.0 and, unchanged, of its release set v0.9.0 (2026-12-13, standard 1.9); v0.9.0 was the release of the Nogat ecosystem's standard 1.1 (the releases before it: 0.8.0, the first joint release of the ecosystem, and the patch release 0.8.1)
