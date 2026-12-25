# Hydrolog usage guide

Task-oriented guide to Hydrolog for the command line, Python, MCP and HTTP clients
([9. The REST server](#9-the-rest-server-hydrolog-server)), and for people who use its web GUI
([8. The web GUI](#8-the-web-gui)). Options, units, ranges and allowed values are
not repeated here: they come from the command catalog, the single source of truth of every
interface (see [Finding options](#finding-options)). Installation is in [Installation details](#installation-details);
MCP client configuration is in [5. The MCP server](#5-the-mcp-server); scope is in [SCOPE.md](SCOPE.md); which time-of-concentration method
fits which unit hydrograph model is in [COMPUTATION_PATHS.md](COMPUTATION_PATHS.md).

## Finding options

```bash
hydrolog commands list --lang en
hydrolog commands schema --command "tc kirpich"
hydrolog tc kirpich --help --lang en
```

- `hydrolog commands list` lists every command with its summary; with `--json` each entry also
  has the `operation_id` (the MCP tool name) and the `computation_version`.
- `hydrolog commands schema --command "<name>"` returns the `hydrolog-commands/1` document of
  one command (the name or the `operation_id`): options with type, unit, bounds and examples,
  the result schema, the effects (does it write a file?), rules and the errors it can raise. The
  JSON Schemas of the results ship in the package (`src/hydrolog/schemas/`).
- `hydrolog <group> <command> --help` prints the same as readable text. Help and summaries are in
  Polish by default; add `--lang en` or set `HYDROLOG_LANG=en` ([Settings](#6-settings)).

## 1. CLI conventions

```text
hydrolog <group> <command> --option value [--json] [--schema] [--lang pl|en] [-v | -q]
```

- **Option names** are the catalog names in kebab-case with the unit in the name: `--length-km`,
  `--slope-m-per-m`, `--total-mm`, `--tc-min`, `--area-km2`. A slope is in m/m, never in percent.
- **Lists** are comma-separated without spaces (`--return-periods-years 10,50,100`); **objects** are
  JSON text in single quotes (`--parts '[{"cn":55,"area":27.2}]'`). For more than a few numbers
  give a file instead: `--input-file`, `--watershed-file`, `--segments-file`.
- **Booleans** are `--flag` and `--no-flag` (`--remove-outliers`, `--no-remove-outliers`).
- **Negative numbers**: `--option -5` and `--option=-5` are equivalent; write
  `--water-levels=-10,5,20` for a list that starts with a minus sign.
- **`--json`** prints the result envelope (`hydrolog-result/1`) as the only document on stdout,
  on one line; without it you get a short summary. **`--schema`** prints the command description
  (`hydrolog-commands/1`) instead of running it.
- **`--lang pl|en`** selects the language of help and summaries only; JSON is always English.
  **`-v`** shows debug messages and **`-q`** only errors, both on stderr.

```bash
hydrolog tc kirpich --length-km 8.2 --slope-m-per-m 0.023 --json
```

```json output
{"schema": "hydrolog-result/1", "tool": "hydrolog", "command": "tc kirpich", "check": false, "status": "ok", "result": {"schema": "hydrolog-tc-kirpich/1", "method": "kirpich", "tc_min": 85.85676702638006, "tc_h": 1.4309461171063342}, "notices": [{"level": "warning", "code": "outside_applicability", "message": "kirpich: length_km=8.2 is outside its applicability range [0.10668, 1.2192]. Results may be unreliable.", "details": {"method": "kirpich", "parameter": "length_km", "field": "length_km", "value": 8.2, "minimum": 0.10668, "maximum": 1.2192}}, {"level": "warning", "code": "outside_applicability", "message": "kirpich: slope_m_per_m=0.023 is outside its applicability range [0.025, 0.1]. Results may be unreliable.", "details": {"method": "kirpich", "parameter": "slope_m_per_m", "field": "slope_m_per_m", "value": 0.023, "minimum": 0.025, "maximum": 0.1}}], "inputs": {"length_km": 8.2, "slope_m_per_m": 0.023}}
```

The envelope keys are `schema`, `tool`, `version`, `command`, `check`, `status`, `result`,
`computation_version` (the version of the command's computation, see below),
`formula_versions` (the `formula_version` of each formula with a spec that gave the result, by the
name of its spec; [`docs/FORMULAS.md`](FORMULAS.md), [ADR-0050](decisions/0050-formulas-declared-by-specs.md)), `items` (the calls of `commands batch`),
`attribution` and `terms_notice` (the lines that the terms of the data's providers require, only
when the run used such data; [ADR-0028](decisions/0028-the-providers-lines-in-every-product.md)), `notices`, `inputs` and, for paged lists, `page`. The
domain result has its own `schema`
(`hydrolog-<group>-<command>/1`); units follow from field names (`tc_min`, `area_ha`); `NaN` and
infinities are `null`. `inputs` echoes the options after normalisation (defaults filled in, paths
made absolute). `notices` carries non-fatal warnings (a short series, a value outside the
applicability range of a formula, `outside_applicability`: here a flow path of 8.2 km and a slope
of 2.3 %, outside the 0.107–1.22 km and 2.5–10 % of Kirpich's data, Mota and Kobiyama 2015,
p. 58): read it next to the result.
`--schema` of a command lists the typical ranges it checks, each with its source, in
`typical_ranges`.

**Computation versions.** Every command has `computation_version`, an integer from 1 (Nogat
CMP-2.9, [ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md)), in `commands list`, `commands schema` and every envelope. It is raised whenever
the command's result or error for the same input and options can change (a formula, a default,
input handling, a dependency's numerics, a new output field), and only then: a result you stored
stays what Hydrolog computes while the command's version holds, whatever Hydrolog's own `version`.
Key stored results by `(tool, command, computation_version)` to recompute only what changed. A
reference corpus of the results of every command that computes (`tests/reference/`) holds Hydrolog to it.

**Errors.** A failing command prints nothing to stdout and leaves nothing half done. The last line
of stderr is the `hydrolog-error/1` document (English): `code`, `title`, `message`, `hint`,
`details`, `exit_code`, `command`. Decide by `code`, `details.option` and `details.reason`, not by
the message text. A wrong option has one of the reasons every Nogat tool shares: `missing_option`,
`unknown_option`, `repeated_option`, `wrong_type`, `out_of_range`, `not_allowed`. Without `--json`
a person reads the error and the notices in the language of `--lang`, Polish by default.

| Exit | `code` | Typical cause |
|---|---|---|
| 1 | `internal_error` | a bug: report the command, the options and the version |
| 2 | `validation_error` | a wrong or missing option (`details.option`, `details.flag` as typed) or an unknown command (`unknown_command`) |
| 3 | `not_found` | a missing input file (`path_missing`) |
| 4 | `conflict` | the output file exists ([Writing files](#3-writing-files)) |
| 6 | `missing_dependency` | an optional extra is not installed (`hint` names it) |
| 7 | `data_error` | a malformed input file (`details.path`, `details.reason`) |
| 9 | `io_error` | the output cannot be written |
| 12 | `forbidden` | a path outside the directories an MCP server allows |
| 13 | `calculation_error` | valid input, no result (for example a fit that does not converge) |
| 130, 143 | `cancelled`, `terminated` | Ctrl+C or SIGTERM; nothing is left half written |

```console
$ hydrolog tc kirpich --length-km -1 --slope-m-per-m 0.023 --json
{"schema": "hydrolog-error/1", "code": "validation_error", "title": "Invalid input", "message": "Option 'length_km': must be > 0, got -1", "hint": "Give a value above 0.", "details": {"option": "length_km", "reason": "out_of_range", "exclusive_minimum": 0, "value": -1.0, "flag": "--length-km"}, "exit_code": 2, "command": "tc kirpich"}
```

The same code is the CLI exit status, `HydrologError.code` in Python and the error `code` over MCP.

**Names of fields** ([ADR-0091](decisions/0091-the-present-field-names-are-written.md)). A field, a
column and an option end in their unit (`discharge_m3_per_s`, `forest_percent`). Older documents and
tables, with `discharge_m3s` or `forest_pct`, are read for good. A document with both names of a
field holds one value, or it is refused; in a table with both columns the present name counts. In Python the old attributes and arguments (`hydrograph.discharge_m3s`) work until 0.23.0 and
warn with `szkarpawa.Deprecated`. The [CHANGELOG](CHANGELOG.md) lists the names.

**Where a result comes from.** A run that read files has `provenance.inputs` in its envelope: the
option of each file, its SHA-256, the variable and unit read from it and, for a series of a hand-off,
the `provider` and `station_code`. Beside every CSV it writes a command puts `PROVENANCE.json`, with
the same facts, the version of the tool and that of the computation; `--check` lists it.

## 2. Tasks

Each task shows the CLI call, then the Python equivalent. In Python,
`hydrolog.run_command("<command>", **options)` takes the catalog option names as keyword
arguments (`slope_m_per_m=0.023`) and returns the envelope: `envelope.result` is the domain
result and `envelope.to_dict()` the JSON-compatible form. The same calculation is a plain function
in `hydrolog.operations` (`tc_kirpich`) returning an object with the `result`. The examples read
the sample files of `tests/fixtures/` of the repository (watershed JSON, CSV series, GeoTIFF
rasters).

### Time of concentration

Kirpich needs the length and the slope of the longest flow path, from the hydraulically most distant point of
the watershed (usually on the divide, possibly on a ridge inside it) to the outlet; NRCS (the lag method of NEH 630, ch. 15) the same length, the average land slope of the
watershed and the CN. Both return `tc_min` and `tc_h`. Other methods: `tc giandotti`, `tc faa`, `tc kerby`, `tc kerby-kirpich`.
`tc watershed` computes any of them from a watershed JSON file (the `WatershedParameters` format,
see [Exchange](#7-exchange-with-kartograf-obserwator-and-hydrograf)); a field the method needs
but the file lacks is a `validation_error` that lists it.

```bash
hydrolog tc nrcs --length-km 8.2 --slope-m-per-m 0.023 --cn 72 --json
```

```bash
hydrolog tc watershed --watershed-file tests/fixtures/watershed_example.json --method kirpich --json
```

```json output
{"result": {"method": "kirpich", "tc_min": 135.7096336580214, "parameters": {"length_km": 14.2, "slope_m_per_m": 0.021}, "watershed_name": "Zlewnia Przykładowa"}}
```

```python
import hydrolog

envelope = hydrolog.run_command("tc kirpich", length_km=8.2, slope_m_per_m=0.023)
print(f"tc = {envelope.result.tc_min:.1f} min")

envelope = hydrolog.run_command(
    "tc watershed", watershed_file="tests/fixtures/watershed_example.json", method="kirpich"
)
print(f"{envelope.result.watershed_name}: tc = {envelope.result.tc_min:.1f} min")
```

### Curve number: lookup and weighting

`cn lookup` reads the TR-55 table for a hydrologic soil group (A-D) and a land cover (`cn list`
and `cn range` show the table). `condition` (poor, fair, good) matters only for the covers that
depend on it; the result reports `condition_applied`. `cn weighted` gives one area-weighted CN for
a watershed of several parts: `--parts`, or parallel lists `--cn-values` with `--areas` or
`--fractions`. The result is fractional and `scs effective`, `tc nrcs` and `hydrograph generate`
accept it.

```bash
hydrolog cn lookup --hsg B --land-cover forest --condition good --json
```

```json output
{"result": {"schema": "hydrolog-cn-lookup/1", "cn": 55, "hsg": "B", "land_cover": "forest", "condition": "good", "condition_applied": "good"}}
```

```bash
hydrolog cn weighted --cn-values 55,79,98 --fractions 0.6,0.3,0.1 --json
```

```json output
{"result": {"schema": "hydrolog-cn-weighted/1", "cn": 66.50000000000001, "n_parts": 3, "shares": [0.6, 0.3, 0.1]}}
```

```python
import hydrolog

cn = hydrolog.run_command("cn lookup", hsg="B", land_cover="forest", condition="good").result.cn
parts = [{"cn": 55, "area": 27.2}, {"cn": 69, "area": 13.6}]
print(cn, round(hydrolog.run_command("cn weighted", parts=parts).result.cn, 1))
```

### Effective precipitation and design hyetograph

`scs effective` turns a total (`--precipitation-mm`) or a hyetograph (`--depths-mm`, or a file with
`--input-file` and `--value-column`) into effective precipitation by the SCS-CN method; `--amc`
selects the antecedent moisture condition (I, II, III; default II) and `--ia-coefficient` the
initial abstraction ratio (default 0.2).

`precip hyetograph` builds a design rainfall of a duration and a step; types are `block`,
`triangular`, `beta` and `euler_ii`. The first three spread a total (`--total-mm`). `euler_ii` is
the Euler type II storm of ATV-DVWK-A 118, built from the depth-duration curve of one probability:
`--depth-duration-mm` (a JSON object of duration [min] to depth [mm]) or `--depth-duration-file`
(CSV `duration_min,depth_mm`, or JSON: such an object, alone or as `depth_duration_mm`, or a table;
the result carries the providers' lines of the file). The curve must not decrease and must
reach from the step to the duration (depths between its points are interpolated linearly in ln D,
nothing is extrapolated), and the duration must be a whole number of steps. The blocks are the
increments of the curve: the first in the interval that starts at 0.3 of the duration rounded down
to a multiple of the step (`result.parameters.peak_start_min`), the next ones before it back to the
start, the rest after it. So the m blocks that end with the peak hold the depth of m steps (the
first m blocks, for m beyond the peak), and the storm holds the depth of its duration, its
`total_mm`: a `--total-mm` given must equal it to 0.005 mm (see [COMPUTATION_PATHS 3.15](COMPUTATION_PATHS.md#315-design-hyetographs-the-euler-type-ii-storm-euleriihyetograph-euler_ii-of-precip-hyetograph-hydrograph-generate-report-generate-and-route-network-hotfix-of-2026-11-18-adr-0042)).
Parameters of another type are rejected (`--alpha` and `--beta` belong to `beta`,
`--peak-position` to `triangular`, the curve to `euler_ii`). The duration must be a whole number of
steps for every type (`validation_error`, `details.reason` `not_multiple`): the storm lasts its
duration and holds its total. The triangular and Beta types give each step the depth of their shape
in it, the integral of the triangle or the difference of the Beta distribution function (see
COMPUTATION_PATHS 3.16). Depths and intensities are
`result.depths_mm` and `result.intensities_mm_per_h`. `precip areal` computes areal precipitation
from gauges (arithmetic mean, Thiessen, IDW, isohyets).

```bash
hydrolog scs effective --cn 72 --precipitation-mm 50 --amc III --json
```

```bash
hydrolog precip hyetograph --hyetograph-type beta --total-mm 50 --duration-min 30 --timestep-min 10 --json
```

```json output
{"result": {"schema": "hydrolog-precip-hyetograph/1", "hyetograph_type": "beta", "n_steps": 3, "times_min": [10.0, 20.0, 30.0], "parameters": {"alpha": 2.0, "beta": 5.0}}}
```

The Euler II storm of the depths of Wrocław for a 3-year return period (Kaźmierczak and Kotowski,
2012, formula 2.6): its 5-min peak block is the depth of 5 min, 8.48 mm (101.76 mm/h), from minute
15 to 20.

```bash
hydrolog precip hyetograph --hyetograph-type euler_ii --duration-min 60 --timestep-min 5 \
  --depth-duration-mm '{"5": 8.48, "10": 12.16, "15": 14.49, "30": 18.82, "45": 21.58, "60": 23.66}' --json
```

```json output
{"result": {"schema": "hydrolog-precip-hyetograph/1", "hyetograph_type": "euler_ii", "total_mm": 23.66, "n_steps": 12, "parameters": {"peak_start_min": 15.0}, "peak_intensity_mm_per_h": 101.76}}
```

Hydrolog fetches no rainfall: a design storm takes the depth you give
([ADR-0083](decisions/0083-a-design-rainfall-takes-a-typed-depth.md)). For a point in Poland
Obserwator fetches the whole PMAXTP table of IMGW-PIB (16 durations, 27 probabilities):

```bash
obserwator pmaxtp fetch --latitude 52.23 --longitude 21.01 --method POT --json
```

Its `result.data.ks` holds the depths by duration [min] and probability [%]: the cell of one of
each is `--total-mm` of `precip hyetograph` or `hydrograph generate`, and the depths of all durations
at one probability are `--depth-duration-mm` of an Euler II storm. Pass all its `attribution` lines
and its `terms_notice` as `--attribution '[...]'`: every product of the depth carries them
([ADR-0028](decisions/0028-the-providers-lines-in-every-product.md)), and Hydrolog does not add the
ones you leave out.

### Unit hydrograph and runoff hydrograph

`uh scs`, `uh nash`, `uh clark` and `uh snyder` return the ordinates (`ordinates_m3_per_s_per_mm` at
`times_min`) with `time_to_peak_min` and `peak_discharge_m3_per_s_per_mm`. Nash takes `--n` and
`--k-min`, the Lutz method (`--lutz-...`) or the urban regression (`--urban-...`); Clark takes
`--r-min` or `--r-tc-ratio`. Nash's result states the volume its ordinates hold and lose (`derived`:
`volume_mm`, `lost_volume_mm`), with the notice `uh_volume_incomplete` above 0.1 %, which Clark and
Snyder give too: a `--total-duration-min` before the end of the recession cuts their hydrograph and
does not raise it. Clark and Snyder miss their peak with a long step: above 0.25 of the time to peak they give `outside_unverified_range`,
and Clark's `duration_min` is the step when a shorter rainfall was asked for (`uh_duration_raised`).

```bash
hydrolog uh scs --area-km2 45.3 --tc-min 90 --timestep-min 5 --json
```

```json output
{"result": {"schema": "hydrolog-uh-scs/1", "model": "scs", "time_to_peak_min": 56.5, "peak_discharge_m3_per_s_per_mm": 10.006088495575222}}
```

`hydrograph generate` chains design rainfall, SCS-CN, a unit hydrograph and convolution. The
watershed comes from `--watershed-file`, `--watershed` (JSON) or `--area-km2` with `--cn`. Without
`--tc-min` the time of concentration is computed by `--tc-method` (default `kirpich`);
`--uh-model` selects `scs` (default), `nash`, `clark` or `snyder` with their own parameters
(`--nash-n`, `--nash-k-min`, `--clark-r-tc-ratio`, `--snyder-length-km`...). The design rainfall
takes the options of `precip hyetograph` (for `euler_ii` the curve, `--depth-duration-mm` or
`--depth-duration-file`, whose depth at `--duration-min` is the total). Measured rainfall
(`--depths-mm`, `--input-file`) replaces the design rainfall.

```bash
hydrolog hydrograph generate --watershed-file tests/fixtures/watershed_example.json --tc-method kirpich --hyetograph-type beta --total-mm 50 --duration-min 60 --json
```

```json output
{"result": {"schema": "hydrolog-hydrograph-generate/1", "peak_discharge_m3_per_s": 47.085556895452896, "time_to_peak_min": 110.0, "total_volume_m3": 321262.2510405811, "runoff_coefficient": 0.14179362345466384, "cn": 72.0, "tc_method": "kirpich", "uh_model": "scs"}}
```

```python
import hydrolog

result = hydrolog.run_command(
    "hydrograph generate",
    watershed_file="tests/fixtures/watershed_example.json",
    tc_method="kirpich",
    hyetograph_type="beta",
    total_mm=50,
    duration_min=60,
).result
print(f"Qmax {result.peak_discharge_m3_per_s:.1f} m3/s at {result.time_to_peak_min:.0f} min")
```

Nash's n and K can come from the watershed instead (`--nash-estimation lutz`,
[ADR-0024](decisions/0024-nash-by-lutz-from-the-watershed.md)): the Lutz method (Lutz 1984, after
KZGW 2017) reads the main stream from the divide, that is the longest flow path: its length
(`flow_path_length_km`, as Kirpich does) and the equal-area slope of its longitudinal profile
(`flow_path_equal_area_slope_m_per_m`, [ADR-0053](decisions/0053-lutz-jg-is-the-equal-area-slope.md);
`hydrolog.morphometry.equal_area_slope` gives it from the profile), not the slope between its ends
(`flow_path_slope_m_per_m`, which Kirpich takes and which is larger on a concave profile), with
`Lc_km`, `manning_n`, `urban_percent` and `forest_percent` (0 when missing). One run gives what `uh nash`
with those inputs followed by `hydrograph generate` with its n and K gives; the result says
`nash_estimation` and `uh_parameters` holds the estimate, which is not checked against the ranges of
given n and K (a watershed above Lutz's 236 km2 gives `outside_applicability`). A missing field is
`missing_field` with `details.method` `lutz`, also when the watershed has only the end-point slope;
`nash_n` or `nash_k_min` beside it is `conflict`; another model or a run without a watershed
(`--area-km2` with `--cn`) is `not_applicable`. `report generate` takes the same option and shows
the steps of the estimation.

```bash
hydrolog hydrograph generate --watershed-file tests/fixtures/kamiennik.json --uh-model nash --nash-estimation lutz --hyetograph-type beta --total-mm 100 --duration-min 720 --timestep-min 10 --json
```

```json output
{"result": {"schema": "hydrolog-hydrograph-generate/1", "peak_discharge_m3_per_s": 30.904116781502665, "time_to_peak_min": 590.0, "uh_model": "nash", "nash_estimation": "lutz", "uh_parameters": {"n": 3.5874242939910337, "k_min": 104.30248837604633}}}
```

### Flood routing

The `route` commands send a discharge hydrograph through one element and return the outflow
hydrograph; they are lumped hydrologic methods, so they give discharge only (water levels and
inundation are hydraulics: Hydraulik, HEC-RAS). `route lag` shifts the hydrograph by `--lag-min`
without attenuating it; a lag that is not a whole number of time steps is interpolated linearly
(notice `lag_interpolated`).

- **The hydrograph** is given inline (`--times-min`, `--discharge-m3-per-s`) or from a CSV or JSON file
  (`--input-file`, with `--time-column` and `--value-column`, by default `time_min` and
  `discharge_m3_per_s`). Times are minutes, discharges m3/s and not negative, and the time step is
  regular: an irregular table is an error (`details.reason` `irregular_step`), nothing is
  resampled.
- **The start** of the outflow is the first inflow ordinate (a steady state) unless
  `--initial-outflow-m3-per-s` is given.
- **The tail**: the outflow outlasts the inflow, so the time axis is extended after the last inflow
  ordinate, where the inflow is held, until the outflow has settled (notice `tail_extended`);
  `--extend-min` sets the extension instead, `0` adds nothing.
- **The result** has the parameters used, the peaks, the volumes, the storage at both ends and
  `balance_error_m3` (inflow volume - outflow volume - change of storage, zero to rounding), and the
  series `times_min` and `outflow_m3_per_s`. With `--output` the series goes to a CSV file with the
  columns `time_min` and `discharge_m3_per_s` instead (`outflow_m3_per_s` is then `null`), which is a valid
  `--input-file` of every `route` command: the outflow of one reach is the inflow of the next, or
  of a hydraulic model. Without `--output` there is no file to plan, so `--check` computes as usual.

```bash
hydrolog route lag --lag-min 30 --input-file tests/fixtures/flood_inflow.csv --output outflow.csv --json
```

```json output
{"result": {"schema": "hydrolog-route-lag/1", "model": "lag", "parameters": {"lag_min": 30.0, "lag_steps": 3.0}, "extension_min": 10.0, "outflow_peak_m3_per_s": 40.0, "outflow_time_to_peak_min": 90.0, "peak_delay_min": 30.0, "outflow_m3_per_s": null, "files": [{"path": "...", "status": "written"}]}}
```

`route muskingum` is the Muskingum method (the University of Iowa example below: `K` = 20 h,
`X` = 0.25, steps of 12 h, so `--k-min 1200` and times in minutes). The reach stores
`K [X I + (1 - X) O]`: `--k-min` is the travel time `K` and `--muskingum-x` the
weight, from 0 (a linear reservoir, the most attenuation) to 0.5 (none). The reach is divided into `--subreaches` equal
sub-reaches of `K/N`, and more of them attenuate less; without `--subreaches` the number is `K`
over the time step, rounded. The weights of a sub-reach stay non-negative only while
`|2KX| <= step <= 2K(1 - X)`: a `--subreaches` outside that window is an error
(`details.reason` `unstable_timestep`, the window in `details.minimum` and `details.maximum`,
and the steps on which the given number fits, `2KX / N` to `2K(1 - X) / N`, in
`details.minimum_timestep_min` and `details.maximum_timestep_min`), and when no whole number of
sub-reaches is inside it the time step is divided into sub-steps (notice `substeps_added`;
`balance_error_m3` is then the sampling error of the trapezoid rule).

```bash
hydrolog route muskingum --k-min 1200 --muskingum-x 0.25 --subreaches 1 --extend-min 0 \
  --times-min 720,1440,2160,2880,3600,4320,5040,5760,6480,7200 \
  --discharge-m3-per-s 100,300,680,500,400,310,230,180,100,50 --json
```

```json output
{"result": {"schema": "hydrolog-route-muskingum/1", "model": "muskingum", "parameters": {"k_min": 1200.0, "x": 0.25, "subreaches": 1, "substeps": 1, "c_current": 0.047619047619047616, "c_previous": 0.5238095238095238, "c_outflow": 0.42857142857142855}, "outflow_peak_m3_per_s": 487.24142718311816, "outflow_time_to_peak_min": 3600.0, "peak_delay_min": 1440.0, "outflow_m3_per_s": [100.0, 109.52380952380952, 236.46258503401359, 481.3411078717201, 487.24142718311816, 433.10346879276494, 358.9491056730898, 282.8829500503718, 220.28316906920696, 149.16897722013633]}}
```

The published outflow of the example is 100.0, 109.5, 236.5, 481.3, 487.2, 433.1, 358.9, 282.9,
220.3 and 149.2 cfs: the largest difference from the printed table is 0.049 cfs, inside its
rounding (see [COMPUTATION_PATHS 3.9.3](COMPUTATION_PATHS.md#393-muskingum-muskingumreach-route-muskingum)).

`route muskingum-cunge` takes the Muskingum parameters from the reach itself (the NRCS form of
NEH-630 chapter 17): `K = dx / c` and `X = (1 - Q / (T S0 c dx)) / 2` for a distance step `dx`,
with the flood-wave celerity `c`, the top width `T`, the slope `S0` (`--slope-m-per-m`) and a
reference discharge `Q` (the inflow peak, or `--reference-discharge-m3-per-s`); `X` may be negative.
`--length-km` is divided into equal steps, each a Muskingum sub-reach. Give the hydraulics as one
of two groups: a channel section (`--manning-n` with `--bottom-width-m` and `--side-slope-m-per-m`,
0 for a rectangle), from which Manning's equation gives `c` and `T` at `Q`, or the wave itself
(`--celerity-m-per-s` with `--top-width-m`, for example from a hydraulic model); both groups
(`details.reason` `one_of`) or neither (`missing_option`) is an error. The steps are those of NRCS,
`dx_c = (c dt + Q / (T S0 c)) / 2`, changed so that every weight stays non-negative (notice
`subreaches_adjusted`; `substeps_added` when the time step has to be divided). A hydrograph that
rises from 5 % of its peak to the peak in fewer than 10 steps is interpolated to a shorter step
(`timestep_refined`). Every step inside the non-negative window meets the accuracy limit of
NEH-630, so `accuracy_limit` only reports that the NRCS step was beyond it and was replaced. A
reach for which no division of the reach or of the step gives non-negative weights (typically
its diffusion length `D = Q / (T S0 c)` is long against `c dt`: a flat, short or narrow reach)
is routed as `n = L / D` (rounded, at least 1) linear reservoirs of `K = L / (n c)`, which keep
the travel time `L / c` of the diffusion wave and nearly its spread, with the warning
`diffusion_dominated`; its `parameters` have `scheme` `linear_reservoir`, `n`, `k_min` (one
reservoir), `lag_min` and `diffusion_length_m`, and its attenuation is approximate ([ADR-0026](decisions/0026-a-reach-without-a-muskingum-cunge-grid.md)).
Only a grid that would give more than a million ordinates is refused (`unstable_timestep`).

The example is NEH-630 example 17-4 in SI: `L` = 2,600 ft, `S0` = 0.00091, and `c` = 4.297 ft/s and
`T` = 44.6 ft as printed in the text; the inflow is the 37 ordinates of Table 17-18 in m3/s
(`tests/fixtures/neh17_4_inflow.csv`, one ordinate per 6 minutes).

```bash
hydrolog route muskingum-cunge --length-km 0.79248 --slope-m-per-m 0.00091 \
  --celerity-m-per-s 1.3097256 --top-width-m 13.59408 \
  --input-file tests/fixtures/neh17_4_inflow.csv --extend-min 0 --json
```

```json output
{"result": {"schema": "hydrolog-route-muskingum-cunge/1", "model": "muskingum-cunge", "parameters": {"k_min": 10.084555115972385, "x": -0.25444124673728363, "subreaches": 1, "substeps": 1, "c_current": 0.3556393224656159, "c_previous": 0.027735454184956914, "c_outflow": 0.6166252233494272}, "outflow_peak_m3_per_s": 18.286546121803077, "outflow_time_to_peak_min": 786.0, "peak_delay_min": 12.0, "outflow_m3_per_s": [0.0, 0.007452066362944516, 0.01655604783271178, 0.02751124432336292, "..."]}}
```

The reach has one step (`K` = 605 s, `X` = -0.254, the weights 0.0277, 0.3556 and 0.6166 against
the printed 0.028, 0.355 and 0.617). The outflow peaks at 645.78 ft3/s (18.2865 m3/s) at 13.1 h, the
published 645.72 ft3/s, and the largest difference from Table 17-18 is 0.24 ft3/s, 0.04 % of the
peak; the three-decimal coefficients printed in the text give the table to 0.0049 ft3/s, so the
difference is their rounding (see [COMPUTATION_PATHS 3.9.4](COMPUTATION_PATHS.md#394-muskingum-cunge-with-constant-coefficients-muskingumcungereach)). The notice `tail_truncated` is correct
here: the published table ends in the recession and `--extend-min 0` keeps its axis.

`route cascade` sends the hydrograph through `--n` equal linear reservoirs in series, each with the
storage `S = K O` (the Nash model of `uh nash`; with `n` equal to the reach length over
`Q / (T S0 c)` it is the Kalinin-Milyukov method). `--n` need not be whole: at the same mean delay `n K` a
smaller `n` attenuates more (the variance is `n K²`) and a large `n` only moves the wave's centroid by `n K`. Give the time scale as one of two
groups: the storage constant of one reservoir (`--k-min`), or the length and the celerity of the
reach (`--length-km` with `--celerity-m-per-s`), whose travel time `L / c` is the delay `n K`; both
groups (`details.reason` `one_of`) or neither (`missing_option`) is an error. The outflow is the exact response of the
cascade to the inflow taken as straight lines between the ordinates, so there is no window of
stable steps as in Muskingum: nothing is divided or refused, and a time step longer than `K` is
routed as it is. Between the ordinates the outflow is a curve, so `balance_error_m3` is only the
quadrature error of the trapezoid rule (9.7 m3 of 712,500 m3 here). The example is 18 km at 1.5
m/s, a travel time of 200 min shared by 2.5 reservoirs of 80 min, with a time step of 60 min.

```bash
hydrolog route cascade --n 2.5 --length-km 18 --celerity-m-per-s 1.5 \
  --times-min 0,60,120,180,240,300,360 --discharge-m3-per-s 5,20,60,35,15,8,5 --json
```

```json output
{"result": {"schema": "hydrolog-route-cascade/1", "model": "cascade", "parameters": {"n": 2.5, "k_min": 80.0, "lag_min": 200.0, "timestep_over_k": 0.75, "length_km": 18.0, "celerity_m_per_s": 1.5}, "extension_min": 660.0, "outflow_peak_m3_per_s": 26.544046088994683, "outflow_time_to_peak_min": 300.0, "peak_delay_min": 180.0, "outflow_m3_per_s": [5.0, 5.419435772176586, 8.94959612609301, 18.041114804691578, 25.403667771343876, 26.544046088994683, "..."]}}
```

`route level-pool` sends the hydrograph through a reservoir, a pond or a reach that is given by a
storage-outflow table, by storage indication (the modified Puls method of NEH-630 chapter 17):
each row of the table is a state of the pool, the storage `S` [m3] it holds while it releases the
outflow `O` [m3/s], both not decreasing from the lowest state (only differences of storage count). Give the table inline
(`--storage-m3` with `--outflow-m3-per-s`, and `--stage-m` for the water level of each row) or as a CSV
or JSON `--rating-file` with the columns `storage_m3`, `outflow_m3_per_s` (or the former `outflow_m3s`; a unit
in the header, `outflow_m3_per_s [l/s]` or `storage_m3 [dam3]`, is converted) and, if the table has one,
`stage_m` (the file brings its own stage, so `--stage-m` next to it is an error); both sources
(`details.reason` `one_of`) or neither (`missing_option`) is an error, and so is a table that decreases or repeats a row (a
file names the row and the column). The table has to cover the flood: one that fills the reservoir
beyond the last row (`table_exceeded`) or empties it below the first (`table_emptied`) is a
`calculation_error`, never an extrapolation. The pool starts at rest with the first inflow
ordinate, or with `--initial-outflow-m3-per-s`, which must lie inside the table. The time step must not
exceed twice the shortest `K = dS/dO` of the table between the lowest and the highest flow of the
run, divided by `--subreaches`; a longer step is divided (notice `timestep_refined`) and one that
would need more than 100 parts is refused (`unstable_timestep`). `--subreaches N` routes through
`N` pools in series, each holding `S / N`, for a channel reach whose travel time is about `N`
steps; the default 1 is a pond. The result gives the peak storage and its time and, with a stage,
the peak stage.

The example is NEH-630 example 17-1 in SI: the channel reach of Table 17-4
(`tests/fixtures/neh17_1_rating.csv`) with the 19 ordinates at 30 min of the inflow of Table 17-7
(`tests/fixtures/neh17_1_inflow.csv`).

```bash
hydrolog route level-pool --rating-file tests/fixtures/neh17_1_rating.csv \
  --input-file tests/fixtures/neh17_1_inflow.csv --extend-min 0 --json
```

```json output
{"result": {"schema": "hydrolog-route-level-pool/1", "model": "level-pool", "parameters": {"subreaches": 1, "substeps": 1, "timestep_limit_min": 78.11998862867867, "storage_peak_m3": 364057.24683300115, "storage_peak_time_min": 180.0}, "outflow_peak_m3_per_s": 108.34456539046381, "outflow_time_to_peak_min": 180.0, "peak_delay_min": 60.0, "outflow_m3_per_s": [0.0, 8.224364051456476, 28.76328459115899, 53.43626436816038, 81.58471391462896, 102.50593786102928, "..."]}}
```

The outflow peaks at 3,826 ft3/s (108.34 m3/s) at 3 h, the published 3,827 ft3/s, and the largest
difference from Table 17-7 is 0.85 ft3/s, 0.02 % of the peak; the table prints each average inflow
rounded up from .5, and with the ordinates that give the printed averages all 19 values agree to
0.49 ft3/s (see [COMPUTATION_PATHS 3.9.6](COMPUTATION_PATHS.md#396-level-pool-routing-storage-indication-levelpoolreach-route-level-pool)). The limit of the step is 78.12 min, so the published
step of 30 min is not divided. The notice `tail_truncated` is correct here: the published table
ends in the recession and `--extend-min 0` keeps its axis.

`route network` routes the hydrographs of many subcatchments down a river network. The network is a
JSON document `hydrolog-network/1`, inline (`--network`, JSON text) or in a file
(`--network-file`): `nodes` of five types linked by `from`, the ids of the nodes that flow into a
node. A `subcatchment` brings a hydrograph, inline (`times_min` with `discharge_m3_per_s`) or as a column
of `--inflows-file` (a time column, `--time-column`, by default `time_min`, and a column per
subcatchment named by its `value_column` or else by its `id`). A `reach` has a `method` (`lag`,
`muskingum`, `muskingum-cunge`, `cascade` or `level-pool`) and the options of `route <method>` that
describe the element (`lag_min`; `k_min`, `x`, `subreaches`; `length_km` and `slope_m_per_m` with a
section or a celerity; `n` with `k_min`; a table), next to `initial_outflow_m3_per_s` and `extend_min`, under the names of the
document: `x` is `--muskingum-x`, and its discharges end in `_m3_per_s`; a
`reservoir` has the options of `route level-pool`, a table inline or a `rating_file` that lies beside
the network file (a path that leads out of its directory is `path_outside`, and an inline network
cannot name files); a `junction` adds the hydrographs that flow into it, a shorter one held at its
last ordinate (`junction_tail_held` says how much water that adds); the `outlet` is the end.
There is one outlet, every node leads to it and a node flows into one node: a bifurcation is
refused. The order of the nodes in the document changes nothing. A document that is wrong is a
`data_error` (a file) or a `validation_error` (inline) with the node and the field in `details`.
All sources have one time step and one first time; nothing is resampled. `schema` is required. An
id names the file `hydrolog_node-hydrograph_<id>.csv`, so it must not be a Windows device name
(`con`, `prn`, `aux`, `nul`, `com1` to `com9`, `lpt1` to `lpt9`, any case, any extension):
`validation_error`, `details.reason` `reserved_name`.

Every node, of any type, may also have a `description` and a `position`, and the document a
`description` of its own at its top, after `name`
([ADR-0023](decisions/0023-positions-and-descriptions-in-the-network.md)). A description is plain text
for people, never read as HTML or Markdown: 1 to 500 characters, not blank, with no control
character but the line feed `\n` (`details.reason` `wrong_type`, `empty`, `too_long`,
`control_character`). A position is the cell of the node in the grid of the schematic,
`{"x": ..., "y": ...}` with whole numbers from −1000 to 1000: `x` grows downstream
and `y` sideways (`wrong_type`, `missing_field`, `out_of_range`, with
`details.field` `position.x` or `position.y`). Neither changes a computation: the result and the
tables are the same with and without them. The GUI's editor of the network writes both: the cell
each node is placed on and the description typed in „Opis” ([section 8](#building-a-network-in-sieć)). A node with both:

```json
{"id": "ZB1", "type": "reservoir", "from": ["R1"],
 "storage_m3": [0, 50000, 120000], "outflow_m3_per_s": [0, 2.5, 8.0],
 "description": "Suchy zbiornik powyżej Świerzawy", "position": {"x": 2, "y": 0}}
```

**Fields it does not know** ([ADR-0090](decisions/0090-documents-are-open-and-read-by-both-names.md)).
A field that Hydrolog does not know is passed over, and the notice `unknown_field` names it with its
node (`R1.lenght_km`): read it, since a misspelt field has no effect. `hietogram_type`, the name of
`hyetograph_type` before Hydrolog 0.11.1, is an error (`former_name`).

`--output-dir DIR` (`-o`) writes the hydrograph that leaves each node as
`hydrolog_node-hydrograph_<id>.csv` (the id as it is, e.g. `hydrolog_node-hydrograph_OUT.csv`;
Nogat DEV-19.21), a table that every `route` command reads again and the hand-off to Hydraulik;
`--nodes` selects the nodes (default all). Without a directory the hydrographs of the selected
nodes are in the result; when
that is more than 20,000 characters (one page, DOC-1.7) the notice `large_result` suggests `--nodes`
or `--output-dir`. The files
follow the rules of section 3 and are never written over an input file. The example is the fixture
network: two subcatchments (`A` by its id, `B` by its `value_column`), a Muskingum-Cunge reach below
`A`, a junction, a pond with a rating file and the outlet; the series of the outlet only:

```bash
hydrolog route network --network-file tests/fixtures/network_flood.json \
  --inflows-file tests/fixtures/network_inflows.csv --nodes OUT --json
```

```json output
{"result": {"schema": "hydrolog-route-network/1", "name": "Pond catchment", "timestep_min": 10.0, "outlet": "OUT", "order": ["A", "B", "R1", "J1", "D", "OUT"], "nodes": [{"id": "A", "type": "subcatchment", "from": [], "peak_m3_per_s": 24.0, "time_to_peak_min": 60.0, "volume_m3": 143706.0}, {"id": "B", "type": "subcatchment", "from": [], "peak_m3_per_s": 6.8, "time_to_peak_min": 40.0, "volume_m3": 53169.0}, {"id": "R1", "type": "reach", "from": ["A"], "peak_m3_per_s": 22.23188918773083, "time_to_peak_min": 120.0, "model": "muskingum-cunge", "peak_attenuation_percent": 7.36712838445488, "peak_delay_min": 60.0}, {"id": "J1", "type": "junction", "from": ["R1", "B"], "peak_m3_per_s": 25.47188918773083, "time_to_peak_min": 120.0}, {"id": "D", "type": "reservoir", "from": ["J1"], "peak_m3_per_s": 13.863880195745784, "time_to_peak_min": 170.0, "model": "level-pool", "peak_attenuation_percent": 45.57184159538639, "peak_delay_min": 50.0}, {"id": "OUT", "type": "outlet", "from": ["D"], "peak_m3_per_s": 13.863880195745784, "time_to_peak_min": 170.0, "times_min": [0.0, 10.0, 20.0, "..."], "discharge_m3_per_s": [2.0, 2.101548946146755, 2.3546878578993646, "..."]}]}}
```

The outlet peaks at 13.86 m3/s at 170 min: the Muskingum-Cunge reach lowers the peak of `A` by 7.4 %
and delays it by an hour, the junction adds `B`, and the pond lowers it by a further 45.6 % and
delays it by 50 min.

In Python the classes of `hydrolog.routing` do the same on arrays; `route` returns the outflow
with the notices, the storage at both ends and the balance.

```python
from hydrolog.routing import Hydrograph, LagReach

inflow = Hydrograph.from_step([0, 10, 40, 20, 0], timestep_min=30)
result = LagReach(lag_min=60).route(inflow)
print(result.outflow.time_to_peak_min, result.balance_error_m3)
```

#### Networks of objects, rainfall per subcatchment, control points

In Python a network is also objects ([ADR-0012](decisions/0012-network-objects-rainfall-and-runoff.md)). The
nodes (`Subcatchment`, `Channel` for any `Reach`, `Reservoir`, `Junction`, `Outlet`) link by reference, each
holding the nodes that flow into it, and `RoutingNetwork(outlet)` is the network that ends there. The document
`hydrolog-network/1` is the same graph written with ids: `RoutingNetwork.from_document` reads it and
`to_document()` writes it, and a network read from what was written routes to the last ordinate as the first did.
A `Subcatchment` is given its hydrograph or **makes it** from a `WatershedParameters`, a runoff model
(`CurveNumberRunoff`, which is `HydrographGenerator` with the options of `hydrograph generate`) and **its own
rainfall**: a `DesignStorm` (a depth over a duration in the shape of a hyetograph) or a `RainfallSeries` (a record,
never resampled). The rain belongs to the subcatchment, so two of them can take it from different sources;
`RoutingNetwork(rainfall=...)` is only a default for those that have none, and a subcatchment that has no rain at
all is refused (`missing_field`). The network has one time step: `timestep_min=`, else that of the given
hydrographs and records (they must agree), else 5 min. Every part has `describe()`, and the result has, for each
node, the peak, the time to peak, the volume, the values that the calculation used (`given`, `computed` or
`default`, with their units) and its notices:

```python
from hydrolog.morphometry import WatershedParameters
from hydrolog.precipitation import BlockHyetograph, EulerIIHyetograph
from hydrolog.routing import (
    Channel,
    CurveNumberRunoff,
    DesignStorm,
    Junction,
    LagReach,
    MuskingumReach,
    Outlet,
    RainfallSeries,
    RoutingNetwork,
    Subcatchment,
)

upper = WatershedParameters(
    area_km2=12.0, perimeter_km=18.0, length_km=6.0,
    elevation_min_m=210.0, elevation_max_m=330.0, cn=75,
    flow_path_length_km=6.0, flow_path_slope_m_per_m=0.02,   # Kirpich's inputs
)
lower = WatershedParameters(
    area_km2=5.0, perimeter_km=11.0, length_km=3.5,
    elevation_min_m=210.0, elevation_max_m=290.0, cn=70,
    flow_path_length_km=3.5, flow_path_slope_m_per_m=0.0229,
)
model = CurveNumberRunoff(tc_method="kirpich")   # the options of hydrograph generate

# Euler II is built from a depth-duration curve of one probability (here Wrocław, p = 1 %, Kaźmierczak and
# Kotowski 2012), and its depth is the curve's at 60 min
curve = {5: 13.11, 10: 20.48, 15: 24.99, 30: 33.1, 45: 38.09, 60: 41.77}
a = Subcatchment("A", watershed=upper, runoff=model,
                 rainfall=DesignStorm(41.77, 60.0, EulerIIHyetograph(curve)))
b = Subcatchment("B", watershed=lower, runoff=model,
                 rainfall=RainfallSeries([0.0, 2.0, 5.0, 10.0, 12.0, 6.0, 3.0], timestep_min=5.0))
c = Subcatchment("C", watershed=lower, runoff=model)   # no rain of its own: the network's

j1 = Junction("J1", inflows=[Channel("R_A", LagReach(lag_min=25.0), inflow=a), b])
j2 = Junction("J2", inflows=[Channel("R_J1", MuskingumReach(k_min=40.0, x=0.2), inflow=j1), c])
network = RoutingNetwork(
    Outlet("OUT", inflow=j2), rainfall=DesignStorm(30.0, 60.0, BlockHyetograph())
)

result = network.route()
print(network.order)       # ('A', 'B', 'C', 'R_A', 'J1', 'R_J1', 'J2', 'OUT')
print({node: round(h.peak_discharge_m3_per_s, 2) for node, h in result.hydrographs.items()})
# {'A': 15.78, 'B': 4.36, 'C': 1.19, 'R_A': 15.78, 'J1': 16.19, 'R_J1': 15.09, 'J2': 15.15, 'OUT': 15.15}
print({node: rain.total_mm for node, rain in result.rainfall.items()})   # A 41.77, B 38, C 30 (the default)
tc = next(p for p in result.nodes["A"].parameters if p.name == "tc_min")
print(tc.name, round(tc.value, 1), tc.unit, tc.source)                   # tc_min 71.2 min computed

document = network.to_document()           # hydrolog-network/1, JSON-native
again = RoutingNetwork.from_document(document).route()
print(again.hydrographs["OUT"].peak_discharge_m3_per_s == result.hydrographs["OUT"].peak_discharge_m3_per_s)   # True

schematic = network.schematic(result)      # hydrolog-network-schematic/1: the picture, JSON-native
print([(node["id"], node["x"], node["y"]) for node in schematic["nodes"]])
# [('A', 0, 1), ('B', 1, 0), ('C', 3, 2), ('R_A', 1, 1), ('J1', 2, 1), ('R_J1', 3, 1), ('J2', 4, 1), ('OUT', 5, 1)]
from pathlib import Path
from hydrolog.routing.schematic import schematic_svg
Path("network.svg").write_text(schematic_svg(schematic), encoding="utf-8")   # the drawing below
```

**Nash's n and K from the watershed.** `CurveNumberRunoff(uh_model="nash", nash_estimation="lutz")`
estimates them for the watershed of each subcatchment by Lutz, as `hydrograph generate --nash-estimation lutz` does
([ADR-0024](decisions/0024-nash-by-lutz-from-the-watershed.md)): the watershed needs the longest flow path's length
and the equal-area slope of its profile, `Lc_km` and `manning_n`, or the subcatchment is refused (`missing_field`,
`details.method` `lutz`). The document
says `"nash_estimation": "lutz"` instead of `nash_n` and `nash_k_min`, and `describe()` lists the estimate as
`computed`:

```python
from hydrolog.morphometry import WatershedParameters
from hydrolog.precipitation import BetaHyetograph
from hydrolog.routing import CurveNumberRunoff

kamiennik = WatershedParameters(
    area_km2=37.22, cn=65, Lc_km=6.76, manning_n=0.035, urban_percent=1.0, forest_percent=57.4,
    flow_path_length_km=15.88, flow_path_equal_area_slope_m_per_m=0.00848,   # Lutz's L and Jg
)
model = CurveNumberRunoff(uh_model="nash", nash_estimation="lutz")
print(model.to_document())   # {'model': 'curve-number', 'uh_model': 'nash', 'nash_estimation': 'lutz'}
rain = BetaHyetograph().generate(total_mm=100.0, duration_min=720.0, timestep_min=10.0)
flood = model.hydrograph(rain, kamiennik, timestep_min=10.0)
print(round(flood.peak_discharge_m3_per_s, 2))   # 30.9 m3/s, as hydrograph generate --nash-estimation lutz
estimate = {p.name: p.value for p in model.describe(kamiennik) if p.source == "computed"}
print(round(estimate["nash_n"], 3), round(estimate["nash_k_min"], 2))   # 3.587 104.3: Lutz's n and K [min]
```

**The schematic.** `network.schematic(result)` draws the network like a metro map
([ADR-0013](decisions/0013-network-schematic.md)): the main stem is a straight line (from the outlet up through the
branch that drains the larger area, or has more nodes), the tributaries join it at 45 degrees on alternating sides,
every segment runs at 0, 45 or 90 degrees, the nodes are on an integer grid one unit apart and no two edges cross. It
returns the document `hydrolog-network-schematic/1`: per node its place, its label, the `parameters` of its calculation
and, with a result, its peak, time to peak, volume and notices (the numbers of `NetworkResult`); the picture does not
depend on the result. `schematic_svg(document)` draws it, and `main_stem=` names the nodes that the main river passes
when it is not the larger branch. This is the picture of the example above (a diamond is a subcatchment, a ring a
reach, a double ring a junction and a target the outlet; `Qp` is the peak in m3/s, `tp` the time to peak in min and
`V` the volume in m3; a `!` marks a node with a warning, here Kirpich's formula on areas and slopes outside its data,
which the tooltip of the node lists):

![The schematic of the example network](images/network-schematic.svg)

`A`, `R_A`, `J1`, `R_J1`, `J2` and `OUT` are the main stem, because `A` drains the largest area; `B` joins `J1` from
above and `C` joins `J2` from below. The command line writes the same drawing and returns the document with `--json`:

```bash
hydrolog route network --network-file tests/fixtures/network_flood.json \
  --inflows-file tests/fixtures/network_inflows.csv --schematic-output pond.svg --nodes OUT --json
```

`--schematic-output FILE` follows the rules of section 3 (`--check` plans it, an existing file is replaced only with
`--force`); `--include-schematic` returns the same document and drawing in the result instead (`schematic` and
`schematic_svg`, the text that `--schematic-output` writes) and writes nothing, as `hydrolog server` serves it;
`--main-stem ID,...` declares the stem with either. An application that draws the document itself:
[INTEGRATION.md](INTEGRATION.md).

**Positions and descriptions.** A node keeps an optional `description` (`str`) and `position` (`Position(x, y)`,
exported from `hydrolog.routing` with `MAX_DESCRIPTION_CHARS` = 500 and `MAX_POSITION` = 1000); like
`with_inflows()`, `with_description(text)` and `with_position(Position(x, y))` or `with_position((x, y))` return a
checked copy, and `None` removes the field. `RoutingNetwork(..., description=...)` keeps the network's own
description. The document writes them after the fields of the node's kind, `description` then `position`, and a
document without them is written byte for byte as before. When every node has a position and no two share a cell,
`schematic()` draws the **given** layout: the nodes stay on their cells, moved together so that the smallest `x` and
`y` are 0, the lines and labels are chosen as in the computed layout (`main_stem` too), and every edge follows
**rule D**, from the positions of its two nodes alone (with `dx`, `dy` the steps from a node to the one it flows
into): one straight segment when `dx` or `dy` is 0; for `dx > 0` a sideways leg to the row next to the lower node's,
one 45 degree step onto its row and along that row into it; for `dx < 0` a 45 degree leg of `min(|dx|, |dy|)`, then
straight into it. A given picture may cross itself. Rule D is how the computed layout joins its lines too, so storing
the computed positions stores the computed picture exactly. The schematic's `layout` says which it is (`given` or
`computed`), and a node's `description` is in its schematic and in the tooltip of its SVG symbol; the network's own
description is in neither the schematic nor the result. Positions on some nodes only, or two nodes on one cell, give
the computed layout and the warning `positions_ignored` (`details.reason` `partial` or `shared_cell`, `node_id`: the
first node at fault), a Python warning of `schematic()` and a notice of `route network --schematic-output` and
`route schematic`:

```python
import warnings
from hydrolog.routing import Hydrograph, Junction, Outlet, Position, RoutingNetwork, Subcatchment

flood = Hydrograph.from_step([0.0, 10.0, 40.0, 20.0, 0.0], timestep_min=30)
upper = Subcatchment("A", flood).with_description("Górna zlewnia\nponad progiem")
outlet = Outlet("OUT", inflow=Junction("J1", inflows=[upper, Subcatchment("B", flood)]))
network = RoutingNetwork(outlet, description="Two headwaters")
computed = network.schematic()

document = network.to_document()          # description at the top, A's description after its fields
cells = {node["id"]: {"x": node["x"], "y": node["y"]} for node in computed["nodes"]}
for node in document["nodes"]:
    node["position"] = cells[node["id"]]  # the computed cells, stored
given = RoutingNetwork.from_document(document).schematic()
print(given["layout"], given["edges"] == computed["edges"])   # given True

placed_outlet = outlet.with_position(Position(4, 1))          # only the outlet has a cell
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    print(RoutingNetwork(placed_outlet).schematic()["layout"])  # computed
print(caught[0].message)   # Positions ignored at node 'A' (partial): the layout is computed
```

`hydrolog.testing.placed(node, description=..., position=(x, y))` adds both fields to a node of its builders, checked
by the library, and `network_document(..., description=...)` gives the network its description.

**The structure alone.** A draft whose nodes still miss their values is laid out by `structure_schematic(document)`
([ADR-0025](decisions/0025-the-structure-alone-in-the-schematic.md)): of the document it reads only `schema`, `name`,
`timestep_min`, each node's `id`, `type` and `from` and each headwater's `watershed.area_km2`, checks the structure
with the reasons and details of `RoutingNetwork.from_document` (one shared check of the graph) and returns the
computed layout, positions ignored, whatever the other fields hold. The areas weigh the branches only when every
headwater has a positive one. The document is `hydrolog-network-schematic/1` with `structure_only` `true`, empty
`parameters` and `timestep_min` only when the draft gives it; for a document that makes a network, its picture is
the computed picture of that network. `main_stem=` works as in `schematic()`:

```python
from hydrolog.routing import structure_schematic

draft = {"schema": "hydrolog-network/1", "nodes": [
    {"id": "A", "type": "subcatchment", "watershed": {"area_km2": 12.0}},
    {"id": "B", "type": "subcatchment"},                 # no area, no discharges yet
    {"id": "R1", "type": "reach", "from": ["A"]},          # no method yet
    {"id": "J1", "type": "junction", "from": ["R1", "B"]},
    {"id": "OUT", "type": "outlet", "from": ["J1"]},
]}
drawn = structure_schematic(draft)
print({node["id"]: (node["x"], node["y"]) for node in drawn["nodes"]})
# {'A': (0, 1), 'B': (1, 0), 'R1': (1, 1), 'J1': (2, 1), 'OUT': (3, 1)}: A's branch has more nodes
```

On the command line (and as the MCP tool, with `network` inline) `route schematic --structure-only` does the same
with `--network-file` and `--main-stem`; it reads no file the document names, so `--inflows-file` and
`--time-column` with it are refused (`conflict`). The network of the command line above, whose subcatchments read
their discharges from the inflows file, is laid out without that file (without the option `route schematic`
refuses it, `missing_field`):

```bash
hydrolog route schematic --network-file tests/fixtures/network_flood.json --structure-only --json
```

A new kind of node, rainfall, runoff model, shape of a storm or reach method is a class that implements the
protocol (`Node`, `RainfallSource`, `RunoffModel`, `Hyetograph`, `Reach`) and an entry in a registry (`NODE_TYPES`,
`RAINFALL_KINDS`, `RUNOFF_MODELS`, `HYETOGRAPHS`, `REACH_METHODS`); nothing else lists them, and a document names
them by the same names. A new node type carries `description` and `position` without code of its own: the base class
reads them (`Node.read_entry` returns a `NodeEntry(upstream, arguments, description, position)` and `Node.build`
takes it) and writes them after `document_fields()`, and the kind's `read_document()` must not take fields of those
names.

**Control points.** An application that lets its user pick points on the streams builds the network with
`ControlPointNetwork`, outlet first. A point closes its *residual* area, the contributing area minus the areas of
the points above it: the application computes it and gives it as a `Subcatchment`; Hydrolog does not compute or
check areas and makes up no channel. Each edit is checked by building the network, and one that is refused
(`InvalidParameterError`, `details.reason` `unknown_point`, `duplicate_node`, `no_inflow`, `outlet_removal`...)
changes nothing, so the network routes after every step. `hydrographs[point]` of the result is the discharge at
the point. The example is the workflow pick by pick: the outlet alone, two points on a stream, a tributary that
joins it at a confluence, and the tributary taken away again.

```python
from hydrolog.morphometry import WatershedParameters
from hydrolog.precipitation import EulerIIHyetograph
from hydrolog.routing import (
    ControlPoint,
    ControlPointNetwork,
    CurveNumberRunoff,
    DesignStorm,
    LagReach,
    MuskingumReach,
    OutletPoint,
    RainfallSeries,
    Subcatchment,
)

curve = {5: 13.11, 10: 20.48, 15: 24.99, 30: 33.1, 45: 38.09, 60: 41.77}   # depth [mm] by duration [min]
storm = DesignStorm(41.77, 60.0, EulerIIHyetograph(curve))                    # Euler II: its depth is h(60 min)
record = RainfallSeries([0.0, 2.0, 5.0, 10.0, 12.0, 6.0, 3.0], timestep_min=5.0)


def residual(node_id, area_km2, rain):
    """What the application computes: the area that drains to a point and to none above it."""
    watershed = WatershedParameters(
        area_km2=area_km2,
        perimeter_km=4.5 * area_km2**0.5,
        length_km=1.2 * area_km2**0.5,
        elevation_min_m=210.0,
        elevation_max_m=330.0,
        cn=75,
    )
    return Subcatchment(
        node_id, watershed=watershed, runoff=CurveNumberRunoff(tc_min=60.0), rainfall=rain
    )


def show(step, points):
    result = points.route()
    peaks = {p: round(result.hydrographs[p].peak_discharge_m3_per_s, 2) for p in points.ids}
    print(step, peaks)


# 1. the outlet first: the whole catchment drains to it
points = ControlPointNetwork(OutletPoint("OUT", residual("OUT_area", 30.0, storm)))
show("outlet", points)                    # outlet {'OUT': 43.3}

# 2. a point on the stream above it takes 18 km2 of the 30, and a second one 9 km2 of those
points.add_point(
    ControlPoint("P1", residual("P1_area", 18.0, storm)),
    downstream="OUT",
    channel=MuskingumReach(k_min=40.0, x=0.2),
)
points.update_subcatchment("OUT", residual("OUT_area", 12.0, storm))
points.add_point(
    ControlPoint("P2", residual("P2_area", 9.0, record)),     # a record, not a storm
    downstream="P1",
    channel=LagReach(lag_min=20.0),
)
points.update_subcatchment("P1", residual("P1_area", 9.0, storm))
show("two points", points)                # two points {'OUT': 27.0, 'P1': 24.29, 'P2': 11.97}

# 3. a tributary of 6 km2 joins the stream between P2 and P1, at a confluence
points.add_confluence(
    "C1",
    on_channel_of="P2",
    upstream_channel=LagReach(lag_min=10.0),
    downstream_channel=LagReach(lag_min=10.0),
)
points.add_point(
    ControlPoint("T", residual("T_area", 6.0, storm)),
    downstream="C1",
    channel=LagReach(lag_min=15.0),
)
points.update_subcatchment("P1", residual("P1_area", 3.0, storm))
show("tributary", points)
# tributary {'OUT': 24.92, 'P1': 23.47, 'P2': 11.97, 'C1': 19.69, 'T': 8.66}
print(points.kind("C1"), points.upstream("C1"), points.downstream("C1"))   # confluence ('P2', 'T') P1

# 4. the user drops the tributary: its area goes back to P1 and the confluence goes with it
points.remove_point("T")
points.update_subcatchment("P1", residual("P1_area", 9.0, storm))
show("removed", points)                   # removed {'OUT': 27.0, 'P1': 24.29, 'P2': 11.97}
print(points.ids, [channel.id for channel in points.channels("P2")])
# ('OUT', 'P1', 'P2') ['P2_channel', 'C1_channel']: the two channels of the stream, in series

network = points.network()                 # the RoutingNetwork of this state: immutable
print(len(network.order), network.to_document()["nodes"][0]["id"])   # 10 OUT_area
```

A confluence splits the channel of a point into `upstream_channel` and `downstream_channel`, which the application
gives; the stream below it is routed once for the water of both, which matters for a nonlinear reach (see
[COMPUTATION_PATHS 3.9.7](COMPUTATION_PATHS.md#397-routing-over-a-river-network-routingnetwork-route-network)). `add_point(..., upstream={id: channel})` puts a point between two others;
`remove_point` keeps the points above the removed one, through the two channels in series or the `channel=` that
replaces both. The state is `points.network()`, an immutable `RoutingNetwork`, and `points.network().to_document()`
is its document.

### Morphometry and river network

`morphometry watershed` returns geometry, shape indicators, elevation and slope figures from a
watershed JSON. `network stats` computes Strahler or Shreve order statistics from segments; a CSV
file has the columns `segment_id`, `upstream_ids` (separated by `;`) and `length_km`. The counts
are streams, not segments: a stream of order u runs from where order u begins to its junction
with a stream of an equal or higher order (Strahler 1957), so a lower-order tributary does not
split it (for Shreve, a segment with one upstream segment continues its link). Horton's
bifurcation and length ratios are given for Strahler orders only, and the stream frequency is
the number of Strahler streams per km² for either method. A segment that flows into two others, a
braided channel, is refused for both methods (`divides`): keep the main channel only. In the fixture below, segment 9
continues the third-order stream of segment 7 (segment 8 is of order 1): 9 segments, 5 + 2 + 1
streams.

```bash
hydrolog morphometry watershed --watershed-file tests/fixtures/watershed_example.json --json
```

```bash
hydrolog network stats --segments-file tests/fixtures/network_segments.csv --method strahler --area-km2 4.5 --json
```

```json output
{"result": {"schema": "hydrolog-network-stats/1", "method": "strahler", "n_segments": 9, "statistics": {"max_order": 3, "segment_counts": {"1": 5, "2": 2, "3": 1}, "bifurcation_ratios": {"1": 2.5, "2": 2.0}, "total_stream_length_km": 12.7}}}
```

### Flow statistics from a CSV file

The `stats` commands read a daily series from CSV: `--input-file`, the discharge column
(`--value-column`) and, where the date matters, `--date-column`. A column is named without its
unit, so `Q` finds `Q [m3/s]`. The CSV that Obserwator writes loads without preprocessing
([Exchange](#7-exchange-with-kartograf-obserwator-and-hydrograf)). Hydrological years run from
November to October. A series shorter than the method needs is refused or adds a notice
(low-flow quantiles need at least 4 years that count).

**The unit of a column.** A column states its unit in square brackets (`Q [m3/s]`,
`spring_yield [l/s]`, as Obserwator writes them) and a `hydrolog-series/1` in its `unit`. A
command that computes in a unit of its own reads it: `stats runoff-volume`, `stats regime`,
`stats baseflow` and `stats low-flow-sequences` with `--parameter Q` (discharge in m³/s; a
`--threshold` is given in the series' unit and converted with it), the discharges of
`hydrometrics rating-curve` (m³/s), the precipitation depths of `scs effective`, `hydrograph
generate` and `report generate` (mm), the hydrographs of the `route` commands (the discharges in m³/s
and the times in min), a rating file (m³, m³/s, m), a depth-duration file (min, mm) and the lengths of
`network stats` (km). A unit
that converts is converted by Nogat's units table (`l/s` to m³/s, `cm` or `m` to mm); one that
does not is refused with `validation_error`, `details.reason` `unit_mismatch` (`unit`, the
declared one, and `expected`); a column without a unit, and the inline `values` of these stats
commands, are taken in the command's unit with the warning `unit_assumed` (`details.unit`,
`details.column`, null inline). A column named with the suffix of the unit (`discharge_m3_per_s`,
`precipitation_mm`), inline values whose option has a unit (`scs effective
--depths-mm`, `--discharges-m3-per-s`) and the hydrograph columns of the `route` commands, which they declare in
m³/s, need no warning. A text beside a storage, a stage, a time or a duration
that is no known unit (`stage_m [m a.s.l.]`, `time_min [UTC]`) converts nothing and has the notice `unit_not_read`. The commands whose results are in the series' own unit (`stats
characteristic`, `stats low-flow`, `stats low-flow-sequences --parameter H`, `hydrometrics
water-level-zones`) convert nothing and state that unit in the result's `unit` (the levels'
in `level_unit` of `hydrometrics rating-curve`), `null` when the input declares none; a unit of
another quantity than the variable (`H [cm]` with `--parameter Q`) is refused (`unit_mismatch`).
A unit in parentheses (`Q (l/s)`) counts like one in brackets, and in these commands so does the end
of a name (`Q_l_per_s`, `P_cm`, `time_h`; not `P_m` and `P_in`, which may be a mean and an inlet). A column with decimal points and a
number such as `1,234` is refused (`thousands_separator`). A rain file whose column `time_min`,
`time`, `date` or `datetime` shows another step than `--timestep-min`, or a gap, gives the notice
`step_not_of_the_file` (`hydrograph generate`, `report generate`)
([ADR-0092](decisions/0092-what-a-file-says-against-its-use.md)).

- `stats low-flow`: low-flow quantiles from annual minima, the Fisher-Tippett distribution by
  maximum likelihood (Statystyk's search) from at least 4 years that count, with their confidence
  interval; a quantile of a discharge below 0 is `null`, with the notice `negative_quantiles`.
  `stats low-flow-sequences`: drought sequences below a threshold.
- `stats characteristic`: first- and second-degree characteristic values (WQ ... NQ of each year
  and half-year, WWQ ... NNQ of the period; from a daily series the extremes of the daily values,
  milder than IMGW-PIB's published ones, which `--half-year-file` gives); `stats runoff-volume`:
  annual and monthly runoff volumes.
- **Which years count** ([ADR-0087](decisions/0087-how-complete-a-year-must-be-to-count.md),
  Statystyk's rule): in `stats characteristic`, `stats low-flow`, `stats regime` and the threshold
  `mean_annual_minimum` of `stats low-flow-sequences` a hydrological year of a daily series has
  annual values when at least 300 of its days have a value. `--min-year-days` (1 to 366) moves the
  limit. The notice and the field `years_with_missing_days` give each year used with missing days
  and its number of days; `short_years_left_out` names the years with too few, and
  `extreme_left_out` one of them with a lower minimum than every year used in `stats low-flow` and
  the threshold.
  **The default is wider than what is in use.** KZGW (2017, pp. 6-9) takes the highest discharge of
  each year and has no rule for a year with missing days; WMO-No. 1029 (p. 27) reports limits of 5
  or 10 % of missing days (347 or 329 days with a value) and leaves the choice to the study;
  IMGW-PIB publishes no characteristic of a period with a break. In a study by these sources set
  `--min-year-days` yourself: `366` when each annual value must be known to be the true one, or
  `347` or `329`. Against 366 the default gains years and measured floods and low flows, and gave
  smaller errors in Statystyk's test on 40 complete records; it loses that certainty.
- **Years the record cuts** ([ADR-0085](decisions/0085-values-that-are-no-measurement-and-years-the-record-cuts.md)):
  a hydrological year that the record begins after 1 November or ends before 31 October has no
  annual value, however many days it has. `stats characteristic`, `stats low-flow`, the threshold
  `mean_annual_minimum` of `stats low-flow-sequences` and `stats regime` leave it out of every
  mean, median and fit over the years. WWQ and NNQ, the highest and the lowest value of the period, are of all its days; one
  that lies in a cut year is listed in `partial_year_extremes` with the notice
  `extremes_of_partial_years`. The result lists the years used (`years`,
  `threshold_years`, `hydrological_years`) and the notice `record_cuts_years` names the cut ones,
  also for `stats runoff-volume`, where the year has `complete` false. A record without a
  year that counts is a `calculation_error` (`no_whole_year`).
- **Values that are no measurement**: a negative discharge (`outside_physical_range`) and a
  provider's code of a gap (`gap_code`: IMGW-PIB's 99999.999, 9999 for a stage in cm and 99.9 for a
  water temperature, GRDC's -999 for a discharge) are a `validation_error` with `count`, the first
  `value` and its `first_date`. Leave the cell empty, or `null` inline, where there is no value.
- The regime of a station (`--years` chooses the hydrological years): `stats regime`: Pardé's coefficients of the months (XI-X), Dynowska's
  regime type (`regime_type.code` 1-5), the March-April share of the volume and the seasonality
  index; `stats baseflow`: the Lyne-Hollick baseflow, the baseflow index of the period and of
  each year and the recession constant.

**The general statistics are Statystyk's** (Nogat ECO-108,
[ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)): flood
frequency, the trend test with Sen's slope, the homogeneity tests, the duration curve, the
seasonality of the extremes, the harmonics of the annual cycle, threshold events and the daily and
monthly statistics are the commands of [Statystyk](https://github.com/Daldek/Statystyk), a
dependency of Hydrolog, with the options and values of Hydrolog 0.13.0's commands. Hydrolog kept
those commands as deprecated aliases through 0.14.x; 0.15.0 removed them, and a call by an old
name is an unknown command (`validation_error`, `unknown_command`, exit 2). Call the replacement:

| Hydrolog through 0.14.x | Statystyk |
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

```python
import statystyk

options = {
    "input_file": "tests/fixtures/annual_maxima.csv",
    "value_column": "Qmax",
    "year_column": "year",
    "split_year": 2000,
}
current = statystyk.run_command("series homogeneity", **options)
print(current.to_dict()["result"]["pettitt"]["change_point_year"])  # 2020
```

```bash
hydrolog stats regime --input-file tests/fixtures/station_daily.csv --value-column Q --date-column date --json
```

```json output
{"result": {"schema": "hydrolog-stats-regime/1", "period_years": 5, "regime_type": {"code": 4, "criteria": {"spring_month": 3, "summer_month": 6}}}}
```

```bash
hydrolog stats baseflow --input-file tests/fixtures/station_daily.csv --value-column Q --date-column date --json
```

```json output
{"result": {"schema": "hydrolog-stats-baseflow/1", "n_values": 1811, "n_spans": 3, "series_year": 2023}}
```

```python
import hydrolog

envelope = hydrolog.run_command(
    "stats characteristic",
    input_file="tests/fixtures/station_daily.csv",
    value_column="Q",
    date_column="date",
    parameter="Q",
)
print(envelope.to_dict()["result"]["wwx"], [n.code for n in envelope.notices])
```

`stats characteristic` and `stats low-flow` (and Statystyk's `series frequency`, `series
homogeneity` and `series seasonality`) also read Obserwator's export of IMGW-PIB's half-year
characteristics (`--half-year-file`, `pl.imgw.hydro_semiannual`; the
columns of `--parameter` Q or H): the annual maximum is the larger of the winter and summer
maxima of a year with both (the minimum the smaller of the minima), a year with one half-year
only is left out, listed in `incomplete_years` and named by the notice `years_with_one_half_left_out`
(`extreme_left_out` when its known half-year goes beyond every year used), and `result.source` says where the values come from.
`--years` chooses the hydrological years of a daily series or of the file, one range: `1991-2020`,
`1991-`, `-2020` or `2024`.

```bash
hydrolog stats characteristic --half-year-file tests/fixtures/station_half_years.csv --years 2020-2023 --json
```

**Confidence intervals** ([ADR-0074](decisions/0074-intervals-of-the-quantiles-and-of-the-median-annual-flow-duration-curve.md)).
`stats low-flow` takes `--confidence-level`: one level or a comma-separated list of distinct levels
in (0, 1) (a number or a list in MCP and `run_command`), 0.95 by default. Every interval is
two-sided and central; the upper bound at 0.68 is KZGW 2017's one-sided upper bound at β = 84 %.
The result gains `fisher_tippett.intervals`, one entry per level in the order asked:
`confidence_level`, `ci_method` (`delta`, KZGW's delta method on the negated minima), `ci_lower`
and `ci_upper` aligned with `quantiles`, and `ci_samples`. An interval not computed keeps its
`confidence_level` with `ci_method`, `ci_lower`, `ci_upper` and `ci_samples` `null`, and an element
of `ci_lower` or `ci_upper` is `null` where a bound of a discharge would lie below 0; the notice
`interval_not_computed` says why (`details.reason`). The intervals of the flood quantiles and of
the median annual duration curve are Statystyk's (`statystyk series frequency` and `series
duration-curve`, the same `--confidence-level`), and so is their simulated coverage (Nogat CMP-6.11).

```bash
hydrolog stats low-flow --input-file tests/fixtures/daily_flows_15y.csv --value-column Q --date-column date --return-periods-years 2,10 --json
```

```json output
{"result": {"fisher_tippett": {"return_periods": [2.0, 10.0], "intervals": [{"confidence_level": 0.95, "ci_method": "delta", "ci_samples": null}]}}}
```

The CSV of an Obserwator analyses export (`obserwator-analyses-export/1`) has a row per scalar
leaf of the command's `result`, named by its JSON Pointer in the column `path`, so the intervals of
`stats low-flow` arrive as the rows `/fisher_tippett/intervals/<j>/ci_lower/<k>` and
`…/ci_upper/<k>` (level j in the order asked, return period k as in
`/fisher_tippett/return_periods/<k>`), `…/confidence_level`, `…/ci_method` and `…/ci_samples`. A
`null` (a bound not computed) is an empty `value`. The CSV that the GUI's Statystyka przepływów
saves has the columns `<distribution>_<fit_method>_ci95_lower_m3_per_s` and `…_ci95_upper_m3_per_s` per level
beside each combination's `<distribution>_<fit_method>_m3_per_s` (`ci68` at 0.68, `ci68.3` at 0.683),
and Wszystkie polecenia's CSV of `stats low-flow` or `statystyk series duration-curve` the columns
`ci95_lower` and `ci95_upper` beside `quantiles` or `annual_median_values`.

### Many calls in one process: `commands batch`

A station's analyses are tens of calls; `commands batch` runs them in one process (the imports
once). Each line of `--input-file` is a call, `{"command": "<group> <verb>", "options": {...}}`;
line i of `--output` is what `--json` prints for call i alone: its `hydrolog-result/1` envelope,
or its `hydrolog-error/1` document. A failed call does not stop the others; relative paths are
taken from the directory of the input file. A batch writes only its output: a
call that gives an output option (`output`,
`output_dir`, `schematic_output`, `inject`) and a call of `commands batch` or `gui serve` get a
`validation_error` line (`not_in_batch`). The batch's own envelope counts the calls
(`n_calls`, `n_ok`, `n_failed`, `failed`) and lists each line in `items`; with a failed call its
`status` is `partial` (exit 10), with every call failed `failed` (exit 11). The calls of
`tests/fixtures/station_batch.jsonl`, one per line (the second names its command by its MCP
tool, `hydrolog_stats_regime`):

```text
{"command": "stats characteristic", "options": {"input_file": "station_daily.csv", "value_column": "Q", "date_column": "date"}}
{"command": "hydrolog_stats_regime", "options": {"input_file": "station_daily.csv", "value_column": "H", "date_column": "date"}}
{"command": "stats low-flow", "options": {"half_year_file": "station_half_years_15y.csv", "return_periods_years": [10, 100]}}
{"command": "tc kirpich", "options": {"length_km": 8.2, "slope_m_per_m": 0.023}}
```

```bash
hydrolog commands batch --input-file tests/fixtures/station_batch.jsonl --output results.jsonl --check --json
```

### Meteorological statistics: Meteorolog

The climatology of a weather station is [Meteorolog](https://github.com/Daldek/Meteorolog)'s
(Nogat ECO-108,
[ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)):
`meteorolog climate precipitation`, `spells`, `spi`, `temperature`, `snow` and `hydrothermal` read
a station's daily export of Obserwator (`pl.imgw.meteo_climate_daily`, `pl.imgw.meteo_precip_daily`
or `cz.chmu.meteo_daily`) with the options and values of Hydrolog 0.13.0's `meteo` commands, whose
documentation is now Meteorolog's. Hydrolog kept `meteo precipitation`, `meteo spells`, `meteo
spi`, `meteo temperature`, `meteo snow` and `meteo hydrothermal` as deprecated aliases through
0.14.x; 0.15.0 removed them and its dependency on Meteorolog, so install Meteorolog to compute
them:

```sh
meteorolog climate precipitation --index sums --input-file meteo_daily.csv --json
```

The quantiles of the annual maxima are `statystyk series frequency` on the values of `--index maxima`.

### Rating curve

`hydrometrics rating-curve` fits `Q = a * (H - H0)^b` to stage-discharge pairs from a file with
level and discharge columns or from two parallel lists. `H0` is the stage of zero flow (not the
gauge zero), in the unit of the levels (cm for IMGW-PIB stages, or m); `a` is in m3/s per that
unit^b, so the same curve has an `a` 100^b times larger with levels in m than in cm.
`--h0-initial` sets the start value of `H0`, `--remove-outliers` drops pairs far from the fit.
A fit that does not converge is a `calculation_error` (exit 13). `hydrometrics water-level-zones`
delimits the low, medium and high stages of a gauge by Rybczyński's method (Pomianowski, Rybczyński and
Wóycicki 1939): the low ones end at the most frequent class, the medium ones where the parallel to the
chord of the duration curve touches it.

```bash
hydrolog hydrometrics rating-curve --input-file tests/fixtures/rating_curve_pairs.csv --level-column H --discharge-column Q --h0-initial 40 --json
```

### Hydrologic soil groups

`soil texture` classifies one sample (clay, sand and silt all in percent or all in g/kg) into a
USDA texture class and a hydrologic soil group; amounts whose sum is not within 5 % of 100 or of
1000 are refused (`texture_sum`), and so are three zeros. `soil hsg`
classifies three rasters (clay, sand, silt; GeoTIFF with the same coordinate system, grid and size)
into one HSG raster, a `uint8` GeoTIFF where 0 is no data and 1-4 are A-D; `soil hsg-stats`
reports the area and share of each group. The areas are true areas, on the ellipsoid, whatever the
projection of the raster; a raster whose coordinate system does not place it on the Earth is
refused. Both raster commands need the `raster` extra. `soil hsg`
writes a file, so it takes `--output`, `--check` and `--force` ([Writing files](#3-writing-files)).

The texture classes are those of the Soil Survey Manual (2017, spec `usda_texture`). The groups
(spec `texture_hsg`) are those of NEH 630 ch. 7 (2009, table 7-1) for the saturated conductivity of
each class in a soil deeper than 100 cm to rock and water ([FORMULAS.md](FORMULAS.md#texture_hsg),
[ADR-0088](decisions/0088-loam-silt-loam-and-silt-are-soil-group-c.md)):

| Group | Textures | TR-55 (1986, appendix A) |
|---|---|---|
| A | sand, loamy sand | the same |
| B | sandy loam | A |
| C | loam, silt loam, silt, sandy clay loam, clay loam, silty clay loam | loam and silt loam B, clay loam and silty clay loam D, silt not listed |
| D | sandy clay, silty clay, clay | the same |

**Loam, silt loam and silt were B up to 0.16.0.** On such a soil the curve number of fields, meadows
and forest rises by 7 to 15 (forest in good condition 55 → 70, row crops 78 → 85), that of built-up
land by less. Compute the soil rasters and the curve numbers made before again; do not mix the two in
one study.

A texture tells neither the structure nor the depth of a soil. Give `cn lookup` the group yourself
where you know better: B for a loam, a silt loam or a silt that is well aggregated, of low bulk
density or stony (NEH 630, p. 7-2), and for a loamy sand over a denser layer or a water table within
100 cm.

```bash
hydrolog soil texture --clay 200 --sand 400 --silt 400 --json
```

```bash
hydrolog soil hsg --clay-file tests/fixtures/hsg_clay.tif --sand-file tests/fixtures/hsg_sand.tif --silt-file tests/fixtures/hsg_silt.tif --output hsg.tif --json
hydrolog soil hsg-stats --hsg-file hsg.tif --json
```

```json output
{"result": {"schema": "hydrolog-soil-hsg-stats/1", "groups": {"A": {"area_ha": 75.10510986287}, "D": {"area_ha": 68.84634567145}}, "nodata": {"count": 1}}}
```

The HSG is not the CN: the CN also needs the land cover. Intersecting the HSG raster with a land
cover layer happens outside Hydrolog; the area of each group from `soil hsg-stats` then feeds
`cn weighted` (all of it meadow: `--parts '[{"cn":30,"area":75.105},{"cn":71,"area":150.210},{"cn":78,"area":68.846}]'`).

```python
import hydrolog

hydrolog.run_command(
    "soil hsg",
    clay_file="tests/fixtures/hsg_clay.tif",
    sand_file="tests/fixtures/hsg_sand.tif",
    silt_file="tests/fixtures/hsg_silt.tif",
    output="hsg.tif",
)
stats = hydrolog.run_command("soil hsg-stats", hsg_file="hsg.tif").result
for group, area in stats.groups.items():
    print(group, area.area_ha, "ha")
```

### Markdown report

`report generate` runs the same computation as `hydrograph generate` (same options) and writes a
Markdown report with formulas, tables and the water balance. The report text is Polish. It writes
exactly one file, so it requires `--output`; `--max-table-rows` shortens long tables.

```bash
hydrolog report generate --output report.md --watershed-file tests/fixtures/watershed_example.json --tc-method kirpich --hyetograph-type beta --total-mm 50 --duration-min 60 --json
```

```json output
{"result": {"schema": "hydrolog-report-generate/1", "peak_discharge_m3_per_s": 47.085556895452896, "files": [{"path": "...", "status": "written"}]}}
```

## 3. Writing files

Four commands write a file: `report generate`, `soil hsg`, `commands batch` (the results of its
calls) and `commands guide` (the agent guide rendered from the catalog). The `route` commands write
the outflow only when they are given `--output` (without it `--check` has nothing to plan and
computes), and `route network` writes one file per node into `--output-dir` and its schematic into
`--schematic-output`. Every other command only reads. A writing command takes:

- `--output FILE`: exactly one plain file; missing directories are created. Hydrolog has no store
  and no managed directory layout.
- `--output-dir DIR` (`route network` only, short flag `-o`): one plain file per node,
  `hydrolog_node-hydrograph_<id>.csv`; the directory is created if it is missing. The plan lists
  every file; a directory that is, or
  lies in, the store of another Nogat tool is a `conflict` (`details.reason` `output_in_store`: the
  tool that owns a store writes into it with its own `--root`), and so is a node named twice in
  `--nodes` (`duplicate_output_name`). The files are written into
  `DIR/.hydrolog-incoming/<host>_<pid>_<token>/` and moved into place, so an error leaves no
  partial file and the staging directory is removed; a file that appeared during the computation
  is a conflict, not replaced.
- `--check`: plan without effects. The result is a `hydrolog-plan/1` document whose
  `result.targets[]` lists the `option` that names each file, its absolute `path` and the
  `action`: `write` (no such file), `replace` (it exists and `--force` is given) or `conflict` (it
  exists and `--force` is not given). `--check` exits 0 even for a conflict: read the action.
- `--force`: replace an existing file. The replacement is atomic (a reader sees the old or the
  new file; an interrupted run leaves the old one). Nothing is overwritten without `--force`.

After a real run `result.files[]` lists each file as `{path, size_bytes, sha256, status}` with
`status` `written` (new file) or `replaced`. This block plans, runs, and plans again; the last
plan reports the conflict:

```bash
hydrolog report generate --output report.md --area-km2 45.3 --cn 72 --tc-min 90 --hyetograph-type beta --total-mm 50 --duration-min 60 --check --json
hydrolog report generate --output report.md --area-km2 45.3 --cn 72 --tc-min 90 --hyetograph-type beta --total-mm 50 --duration-min 60 --json
hydrolog report generate --output report.md --area-km2 45.3 --cn 72 --tc-min 90 --hyetograph-type beta --total-mm 50 --duration-min 60 --check --json
```

```json output
{"check": true, "result": {"schema": "hydrolog-plan/1", "targets": [{"option": "output", "path": "...", "action": "conflict"}]}}
```

Running without `--check` against an existing file fails with `conflict` and exit 4, and nothing
is touched:

```console
$ hydrolog soil hsg --clay-file clay.tif --sand-file sand.tif --silt-file silt.tif --output hsg.tif --json
{"schema": "hydrolog-error/1", "code": "conflict", "title": "State conflict", "message": "The output file already exists: /work/hsg.tif", "hint": "Give another path or add --force to replace the file.", "details": {"reason": "output_exists", "paths": ["/work/hsg.tif"]}, "exit_code": 4, "command": "soil hsg"}
```

Resolve it by giving another `--output` or by adding `--force`:

```bash
hydrolog report generate --output report.md --area-km2 45.3 --cn 72 --tc-min 90 --hyetograph-type beta --total-mm 50 --duration-min 60 --json
hydrolog report generate --output report.md --area-km2 45.3 --cn 72 --tc-min 90 --hyetograph-type beta --total-mm 50 --duration-min 60 --force --json
```

```json output
{"result": {"files": [{"path": "...", "status": "replaced"}]}}
```

In Python, `hydrolog.check_command("report generate", output="report.md", ...)` returns the plan,
and a conflict raises `hydrolog.ConflictError` (code `conflict`, `details["paths"]`).

## 4. The Python interface

`import hydrolog` reads no files and imports no numerical library. The public API is `__version__`,
the error classes, the error registry `ERROR_CODES`, five functions that drive any catalog command,
two that write and read its command line and the library names of the section below (each imports
its module when first used):

- `run_command(command, **options)` runs a command and returns the envelope;
- `validate_command(command, **options)` checks the options without running and returns them
  normalised, with the defaults filled in;
- `check_command(command, **options)` plans a writing command (the plan of `--check`);
- `list_commands(limit=None, cursor=None)` returns the command list document, optionally paged;
- `command_schema(command)` returns the `hydrolog-commands/1` document of one command;
- `format_command(command, options=None, run=None)` returns the canonical command line of a call
  (`hydrolog cn lookup --hsg B --land-cover forest`), and `parse_command(line)` reads a line back
  into `(command, options, run)`.

One module is public beside `hydrolog`: `hydrolog.testing`, builders of Hydrolog's networks, tables
and envelopes for the tests of the programs that use it. The other modules hold the library this
guide shows; their paths may change with any minor release, so a program that a release of Hydrolog
must not break imports only the names of `hydrolog` and `hydrolog.testing`.

`command` is a catalog name (`"tc kirpich"`) or an `operation_id` (`"hydrolog_tc_kirpich"`).
Options are keyword arguments with the catalog names; lists are Python lists and objects are
dicts, not JSON text.

```python
import hydrolog

envelope = hydrolog.run_command("scs effective", cn=72, precipitation_mm=50)
print(envelope.command, envelope.status, envelope.check)
print(envelope.result.total_effective_mm)
print(envelope.to_dict()["result"]["schema"])   # hydrolog-scs-effective/1
print(envelope.to_json()[:60])                  # the document of the CLI --json

options = hydrolog.validate_command("scs effective", cn=72, precipitation_mm=50)
print(options["amc"], options["ia_coefficient"])  # defaults filled in

page = hydrolog.list_commands(limit=5).to_dict()
print([item["name"] for item in page["commands"]], page["page"]["next_cursor"])
print(hydrolog.command_schema("tc kirpich").to_dict()["commands"][0]["operation_id"])
```

The envelope has `command`, `inputs`, `result`, `notices`, `files`, `check`, `status`, `page`,
`items`, `attribution`, `terms_notice`, `computation_version` and `formula_versions`; `to_dict()`
and `to_json()` give the document of `--json`. The function behind a command is named in the
`function` field of `commands schema` (`hydrolog.operations.hydrograph_generate`; for `config show`
and the `commands` group a function of Szkarpawa, `szkarpawa.catalog.meta.commands_list`).
These functions are those of `hydrolog.tool.TOOL`, Hydrolog's declaration to Szkarpawa, the
framework that makes every interface from the catalog ([ADR-0080](decisions/0080-hydrolog-on-szkarpawa.md)); the envelope class is
`szkarpawa.CommandResult`.

**Errors are exceptions.** Every failure is a subclass of `hydrolog.HydrologError` with `code`
(the codes of the table in section 1), `details` (a dict), `hint` (a string or `None`),
`exit_code` and the English message as `str(exc)`. The classes are `InvalidParameterError`
(`validation_error`; also a `ValueError`), `NotFoundError`, `ConflictError`,
`MissingDependencyError`, `InputDataError` (`data_error`), `OutputError` (`io_error`),
`ForbiddenPathError` and `CalculationError`; they are Szkarpawa's classes under these names, and
`HydrologError` is `szkarpawa.SzkarpawaError`.

```python
import hydrolog

try:
    hydrolog.run_command("tc kirpich", length_km=-1, slope_m_per_m=0.023)
except hydrolog.HydrologError as error:
    print(error.code, error.exit_code, error.details["option"], error.details["reason"])

try:
    hydrolog.run_command("tc kirpic")
except hydrolog.InvalidParameterError as error:
    print(error.details["reason"], error.details["suggestions"])
```

### The library classes

The commands are thin wrappers over a calculation library. Use the classes directly when you need
objects, arrays or several steps in one process; result objects have `to_dict()` and `to_json()`.
Time of concentration, curve number, hyetograph, hydrograph and unit hydrograph models
(`NashIUH` with `from_lutz` and `from_urban_regression`, `ClarkIUH` with `from_tc_r_ratio`,
`SnyderUH`, `SCSUnitHydrograph`) are in the subpackages.

These library names are public, in `hydrolog.__all__`, and each is the object of its subpackage
(`hydrolog.SCSCN is hydrolog.runoff.SCSCN`):

- hyetographs and areal precipitation: `Hyetograph`, `BlockHyetograph`, `BetaHyetograph`,
  `EulerIIHyetograph`, `HyetographResult`, `Station`, `inverse_distance_weighting`,
  `thiessen_polygons`;
- runoff: `SCSCN`, `AMC`, `get_cn`, `LandCover`, `HydrologicCondition`, `calculate_weighted_cn`,
  `cover_curve_number`, `SCSUnitHydrograph`, `NashIUH`, `HydrographGenerator`;
- morphometry: `WatershedParameters`, `equal_area_slope`;
- shared tables: `cover_cn` and `texture` ([below](#tables-other-tools-share));
- networks and operations: `read_network` (a `hydrolog-network/1` document into its network), and
  the functions of `hydrograph generate`, `route network`, `route schematic` and `uh nash` for a
  program that computes in its own process without the envelope: `hydrograph_generate`,
  `route_network`, `route_schematic`, `uh_nash` (each returns an `OperationOutput`);
- formula specs a result records (`formula_versions`): `FormulaSpec`, `EQUAL_AREA_SLOPE` and the
  modules of specs `hyetograph`, `interpolation`, `cn_lookup`, `convolution`, `nash_iuh`, `scs_cn`,
  `snyder_uh`, `unit_hydrograph` and `concentration` (`hydrolog.scs_cn.RUNOFF.formula_version`);
- `NOTICES`, the registry of the notice codes and their levels.

An example:

```python
from hydrolog.precipitation import BetaHyetograph
from hydrolog.runoff import AMC, SCSCN, HydrographGenerator, NashIUH, get_cn
from hydrolog.time import ConcentrationTime

tc = ConcentrationTime.kirpich(length_km=8.2, slope_m_per_m=0.023)   # min
print(tc, ConcentrationTime.nrcs(length_km=8.2, slope_m_per_m=0.023, cn=72))
print(get_cn("B", "forest", "good"), SCSCN(cn=72).effective_precipitation(50.0).total_effective_mm)

precip = BetaHyetograph(alpha=2.0, beta=5.0).generate(
    total_mm=38.5, duration_min=60.0, timestep_min=5.0
)
generator = HydrographGenerator(area_km2=45.3, cn=72, tc_min=tc)
result = generator.generate(precip)
print(result.peak_discharge_m3_per_s, result.time_to_peak_min, result.runoff_coefficient)
print(generator.generate(precip, amc=AMC.III).peak_discharge_m3_per_s)   # wetter soil, more runoff

nash = HydrographGenerator(
    area_km2=45.0, cn=72, uh_model="nash", uh_params={"n": 3.0, "k": 0.5}  # k in hours
)
print(nash.generate(precip).peak_discharge_m3_per_s)
lutz = NashIUH.from_lutz(
    L_km=15.0, Lc_km=8.0, slope=0.02, manning_n=0.035,
    forest_percent=40.0, urban_percent=5.0, area_km2=50.0,
)
print(round(lutz.n, 2), round(lutz.k_min, 1))
```

`WatershedParameters` is the exchange format with Hydrograf (`from_dict`, `from_json`,
`to_dict`, `to_json`, `width_km`, `relief_m`, `calculate_tc(method=...)`), and `equal_area_slope`
gives the equal-area slope of a longitudinal profile ordered from the outlet upstream, Lutz's Jg
(`flow_path_equal_area_slope_m_per_m`, [ADR-0053](decisions/0053-lutz-jg-is-the-equal-area-slope.md)).
The rating curve takes NumPy arrays, the soil functions numbers or raster paths; the general
statistics (the frequency of annual maxima, trend, homogeneity) are Statystyk's commands:

```python
import numpy as np
import statystyk

from hydrolog.hydrometrics import RatingCurve
from hydrolog.morphometry import WatershedParameters, equal_area_slope
from hydrolog.soil import classify_usda_texture, texture_to_hsg

with open("tests/fixtures/watershed_example.json", encoding="utf-8") as handle:
    watershed = WatershedParameters.from_json(handle.read())
print(watershed.width_km, watershed.relief_m, watershed.calculate_tc(method="kirpich"))
print(equal_area_slope([0.0, 1000.0, 2000.0], [300.0, 302.0, 340.0]))  # 0.011; its ends: 0.02

frequency = statystyk.run_command(
    "series frequency",
    input_file="tests/fixtures/annual_maxima.csv",
    value_column="Qmax",
    distribution="gev",
    return_periods_years=[10, 100],
    confidence_level=[0.95, 0.68],
).to_dict()["result"]
gev = frequency["distributions"][0]
print(gev["distribution_name"], gev["quantiles"])  # gev [198.5..., 298.8...]
for interval in gev["intervals"]:  # one per level, in the order given
    print(interval["confidence_level"], interval["ci_lower"], interval["ci_upper"])
# 0.95 [169.1..., 211.0...] [230.4..., 438.5...], then 0.68: the 999 refits of the fit

pairs = np.loadtxt("tests/fixtures/rating_curve_pairs.csv", delimiter=",", skiprows=1)
fit = RatingCurve(pairs[:, 0], pairs[:, 1]).fit(h0_initial=40.0)
print(fit.a, fit.b, fit.h0, fit.r_squared)

texture = classify_usda_texture(clay=20, sand=40, silt=40)
print(texture, texture_to_hsg(texture))
```

`confidence_level=` (one level or a sequence of distinct levels in (0, 1), 0.95 by default) is
taken by Hydrolog's `LowFlowAnalysis` and `fit_fisher_tippett_minima`
(`hydrolog.statistics`), and by Statystyk's `series frequency` and `series duration-curve`; their
results carry `intervals`, a list of `statystyk.ConfidenceInterval`. An interval not computed (a fit
by moments or least squares, a GEV with ξ ≤ −0.5, too few complete years) has `ci_method` `None` and
a Python warning `IntervalNotComputed` (a `UserWarning`, the notice `interval_not_computed`). The
formulas of the intervals are Statystyk's.

The hydrological signatures of the CAMELS data sets have no command:
`fdc_slope`, `high_flow_days` and `low_flow_days` (a `FlowDays`: days per year and the mean length of
their runs), `zero_flow_fraction` and `half_flow_date` take the days of a record in order, NaN on a day
without a value, and the caller chooses the period and the years
([COMPUTATION_PATHS.md](COMPUTATION_PATHS.md#317-hydrological-signatures-of-the-camels-data-sets-hydrologstatisticssignatures-adr-0073),
[ADR-0073](decisions/0073-the-signatures-of-camels-pl-as-reference-cases.md)). Here on the specific
discharge of the Nysa Kłodzka at Kłodzko from CAMELS-PL 2.1.0, the hydrological years 1952–2025 as
CAMELS-PL takes them (its slope from the positive flows at 34 and 67 %):

```python
import csv
import gzip

import numpy as np

from hydrolog.statistics import fdc_slope, half_flow_date, high_flow_days, low_flow_days

with gzip.open("tests/fixtures/camels_pl/camels_pl_150160180.csv.gz", "rt", encoding="utf-8") as handle:
    rows = [row for row in csv.DictReader(handle) if row["date"] >= "1951-11-01"]
q = np.array([float(row["discharge_spec_obs"]) for row in rows])  # mm/d, 1951-11-01 to 2025-10-31
year = np.array([int(row["date"][:4]) + (row["date"][5:7] in ("11", "12")) for row in rows])
print(round(fdc_slope(q[q > 0], from_percent=34, to_percent=67), 2))  # 1.79, as CAMELS-PL
print(high_flow_days(q).days_per_year, low_flow_days(q).mean_duration_days)  # 1.554..., 3.6857...
print(np.mean([half_flow_date(q[year == y]) for y in np.unique(year)]))  # 174.2...: about 23 April
```

Also in the library: `WatershedGeometry` and `TerrainAnalysis` (shape and relief indicators),
`HypsometricCurve`, `StreamNetwork` (Strahler and Shreve), `thiessen_polygons` and
`inverse_distance_weighting` (areal precipitation), `hydrolog.routing` (`Hydrograph`,
`LagReach`, `MuskingumReach`, `MuskingumCungeReach`, `CascadeReach`, `LevelPoolReach`: the flood routing of [Flood routing](#flood-routing)) and
`hydrolog.reports.HydrologyReportGenerator` with a `ReportConfig` (the command
`report generate` is the shorter way).

Plots are in `hydrolog.visualization`. They need the `viz` extra (matplotlib and seaborn; without
it a plot function raises `MissingDependencyError`) and are not part of the command catalog. The
functions include `plot_hyetograph`, `plot_hydrograph`, `plot_rainfall_runoff`,
`plot_uh_comparison` and `plot_hypsometric_curve`.

```sh
pip install "hydrolog[viz] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1"
```

```python
import matplotlib

matplotlib.use("Agg")  # no display needed

from hydrolog.precipitation import BetaHyetograph
from hydrolog.runoff import HydrographGenerator
from hydrolog.visualization import plot_hyetograph, plot_hydrograph, setup_hydrolog_style

setup_hydrolog_style()
precip = BetaHyetograph(alpha=2.0, beta=5.0).generate(
    total_mm=50.0, duration_min=120.0, timestep_min=10.0
)
result = HydrographGenerator(area_km2=45.0, cn=72, tc_min=90.0).generate(precip)
plot_hyetograph(precip, show_cumulative=True).savefig("hyetograph.png", dpi=150)
plot_hydrograph(result.hydrograph, show_peak=True).savefig("hydrograph.png", dpi=150)
```

### Tables other tools share

Two tables are kept in Hydrolog for every tool that needs them
([ADR-0086](decisions/0086-the-cover-table-of-bdot10k-as-shared-data.md)). Read them through the
library, never by the path of the file:

- `hydrolog.cover_cn`: the curve numbers of the land cover classes of BDOT10k. `COVER_ROWS` are the
  rows (`layer`, `attribute`, `value`, `land_cover`, `condition`, `reason`, `curve_numbers`),
  `cover_curve_number(hsg, layer, value)` is one number and refuses a class the table does not have,
  `COVER_CN` holds the version and the sources.
- `hydrolog.texture`: the hydrologic soil group of the USDA texture classes. `TEXTURE_TO_HSG` is the
  table, `TEXTURE_HSG` holds the version and the sources.

`formula_version` rises with every change of a value. Store it with a product made with the table (a
raster of soil groups, a layer of curve numbers) and compare it before you use that product again. A
tool that keeps a copy compares it with these names in a test.

```python
from hydrolog import cover_cn, texture

print(cover_cn.COVER_CN.formula_version, [s.citation for s in cover_cn.COVER_CN.sources])
print(cover_cn.cover_curve_number("B", "PTZB", "wielorodzinna"))
for row in cover_cn.COVER_ROWS:
    print(row.layer, row.value, row.land_cover.value, row.curve_numbers)
print(texture.TEXTURE_HSG.formula_version, texture.TEXTURE_TO_HSG["loamy_sand"])
```

A class of a layer `PT…` is land cover; one of `KU…` is a complex drawn over it: a class of KUPG
replaces everything but water and industrial land, one of KUSK or KUKO only the grass. The table with
its numbers is in
[COMPUTATION_PATHS.md](COMPUTATION_PATHS.md#354-land-cover-of-bdot10k--cn).

## 5. The MCP server

The server (extra `mcp`) exposes every catalog command but `gui serve` as a tool over standard
input and output. The console script `hydrolog-mcp` and the command `hydrolog mcp` start the same
server, Szkarpawa's MCP server made from Hydrolog's declaration `hydrolog.tool.TOOL`; in Python,
`szkarpawa.mcp.create_server(TOOL, allowed_dirs=[...], allow_writes=False, families=None)`
returns it (`run_stdio` with the same arguments serves it).

```sh
hydrolog mcp --allow-dir ~/hydrolog-data
hydrolog mcp --allow-dir ~/hydrolog-data --allow-writes
hydrolog mcp --tools tc,cn,core
uvx --from "hydrolog[mcp] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1" hydrolog-mcp --allow-dir ~/hydrolog-data
```

- **`--allow-dir DIR`** (repeatable) is the only place tools may read files from and, with
  `--allow-writes`, write to. A path outside it is refused with `forbidden`
  (`details.allowed_dirs`); a missing directory is a `not_found` error at start-up. Without
  `--allow-dir` every path option is refused, while commands that take numbers (`tc_kirpich`,
  `cn_weighted`, `scs_effective`) work. Give absolute paths inside an allowed directory.
- **`--allow-writes`** lets the writing tools (`hydrolog_report_generate`, `hydrolog_soil_hsg`,
  `hydrolog_commands_batch`, `hydrolog_commands_guide` and the `route` tools given `output`,
  `output_dir` or `schematic_output`) write inside the allowed directories; an existing file is replaced
  only with `force`. Without it the server is read-only: a writing tool runs as `check` (`check`
  is forced to true, `force` is ignored) and returns the plan; nothing is written.
- **`--tools FAMILIES`** limits the tools to comma-separated families: a command group (`tc`,
  `cn`, `scs`, `precip`, `uh`, `hydrograph`, `route`, `morphometry`, `network`, `stats`,
  `hydrometrics`, `soil`, `report`, `view`, `config`, `commands`) or `core`, the main tasks. An
  unknown family is a `validation_error` that lists the allowed ones.
- The server output is always English; `--lang` only selects the language of
  `hydrolog mcp --help`.

A tool is named `hydrolog_<group>_<command>` with dashes turned into underscores
(`hydrolog_tc_kirpich`, `hydrolog_stats_low_flow`, `hydrolog_soil_hsg_stats`): the
`operation_id` of the command. Its arguments are the catalog options:

```json
{"name": "hydrolog_tc_kirpich", "arguments": {"length_km": 8.2, "slope_m_per_m": 0.023}}
```

`tools/list` returns the description, input schema, output schema and annotations (read-only,
destructive, idempotent, open-world) of each tool; `hydrolog_commands_list` and
`hydrolog_commands_schema` are the discovery tools. The server instructions (at most 4,096
characters) open with Szkarpawa's sentence on what the tools are, with Hydrolog's summary, state
the working order (discover, check, run, read) and its rules, say where Hydrolog's inputs come
from and how to pass the providers' lines on, and end with the server's directories and writes.

- **Success:** `structuredContent` is the `hydrolog-result/1` envelope; the text content is the
  same document as compact JSON.
- **Failure:** `isError` is true and the `hydrolog-error/1` document comes in the same two forms
  (`code`, `details`, `hint`). The code is the one the CLI uses as an exit status.

With the `mcp` extra, an in-process MCP client can call the same tool:

```python
import json

import anyio
from mcp import Client
from szkarpawa.mcp import create_server

from hydrolog.tool import TOOL


async def call_tool() -> None:
    async with Client(create_server(TOOL)) as client:
        arguments = {"length_km": 8.2, "slope_m_per_m": 0.023}
        result = await client.call_tool("hydrolog_tc_kirpich", arguments)
        print(json.dumps(result.structured_content))


anyio.run(call_tool)
```

```json output
{"command": "tc kirpich", "status": "ok", "result": {"tc_min": 85.85676702638006}}
```

Client configuration for Claude Code, Cursor, Codex and VS Code (replace `/path/to/data` with the directory holding your input files); the design is in [ADR 0006](decisions/0006-mcp-server-conformance.md).

Claude Code:

```sh
claude mcp add hydrolog -- uvx --from "hydrolog[mcp] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1" hydrolog-mcp --allow-dir /path/to/data
```

Cursor, `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "hydrolog": {
      "command": "uvx",
      "args": [
        "--from", "hydrolog[mcp] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1",
        "hydrolog-mcp", "--allow-dir", "/path/to/data"
      ]
    }
  }
}
```

Codex:

```sh
codex mcp add hydrolog -- uvx --from "hydrolog[mcp] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1" hydrolog-mcp --allow-dir /path/to/data
```

VS Code, `.vscode/mcp.json` (key `servers`):

```json
{
  "servers": {
    "hydrolog": {
      "type": "stdio",
      "command": "uvx",
      "args": [
        "--from", "hydrolog[mcp] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1",
        "hydrolog-mcp", "--allow-dir", "/path/to/data"
      ]
    }
  }
}
```

## 6. Settings

Hydrolog's settings are `lang` (language of human-readable output, `pl` or `en`; default `pl`),
`log_level` (verbosity of the log on stderr; default `warning`; `-v` and `-q` change it for one
call), `data_dir` (the data directory the Nogat tools share; default the user data directory
of `nogat`, `~/.local/share/nogat` on Linux), `state_dir` (the state directory they share;
default the user state directory of `nogat`, `~/.local/state/nogat` on Linux), and those of the
servers: `port` (of `hydrolog server`, default 8070; only `HYDROLOG_PORT` or `[hydrolog]` gives it),
`hosts` (the names a server answers for, [section 9](#9-the-rest-server-hydrolog-server); none by
default), `request_limit` and `request_window` (the requests `hydrolog server` and a public web GUI
answer per client in a window of that many seconds; default 300 and 60) and `job_limit` (the active
jobs of one client; default 2). Only the web GUI uses `data_dir` and
`state_dir`: it keeps the reports of „Zgłoś uwagę” in `<data_dir>/hydrolog/feedback.sqlite3`
and, public, its daily totals in `<data_dir>/hydrolog/stats.jsonl`, and `gui serve` writes its
logs to `<state_dir>/hydrolog/logs/` ([section 8](#logs)).
Hydrolog has no store or cache. Its credentials stand in key files of mode `0600`, never in a
variable or `nogat.toml` (Nogat DEV-13.1): the fixed file in nogat's configuration directory
(`~/.config/nogat` on Linux), else the one the variable names. `config show` gives each one's
`state`, `files`, `source` and whether the fixed file hides another (`hidden`), never its value.

| Key | Fixed file | Else named by |
|---|---|---|
| of the GUI's admin page ([section 8](#8-the-web-gui)) | `keys/hydrolog-admin-api.key` | `HYDROLOG_ADMIN_API_KEY_FILE` |
| of `commands batch` and `config show` over HTTP ([section 9](#9-the-rest-server-hydrolog-server)) | `keys/hydrolog-api.key` | `HYDROLOG_API_KEY_FILE` |
| of the clients of `hydrolog server` | `keys/hydrolog-front.key` | `HYDROLOG_FRONT_KEY_FILE` |

A key in `HYDROLOG_ADMIN_API_KEY`, `HYDROLOG_API_KEY` or `HYDROLOG_FRONT_KEY` stops the servers and
`config show` (`validation_error`, `credential_in_environment`); so do a `*_FILE` variable that is
set and blank and, for the servers, a file that is empty or open to others.

```bash
hydrolog config show --json
```

```json output
{"result": {"schema": "hydrolog-config/1", "settings": [{"key": "lang"}, {"key": "log_level"}, {"key": "data_dir"}, {"key": "state_dir"}, {"key": "port", "value": "8070"}, {"key": "hosts"}, {"key": "request_limit"}, {"key": "request_window"}, {"key": "job_limit"}]}}
```

`config show` prints each setting with its value and its source (`environment`, `file` or
`default`), the path of the settings file and whether it exists, and where each credential comes
from, never its value. An option of the call itself (`--lang en`)
applies to that call only and is not reported. A setting comes from the first of:

1. the command-line option (`--lang`, `-v`, `-q`);
2. the environment variable `HYDROLOG_<KEY>` (`HYDROLOG_LANG`, `HYDROLOG_LOG_LEVEL`,
   `HYDROLOG_DATA_DIR`, `HYDROLOG_STATE_DIR`, `HYDROLOG_PORT`, `HYDROLOG_HOSTS`,
   `HYDROLOG_REQUEST_LIMIT`, `HYDROLOG_REQUEST_WINDOW`, `HYDROLOG_JOB_LIMIT`);
3. the shared variable `NOGAT_<KEY>` (`NOGAT_LANG`, `NOGAT_LOG_LEVEL`, `NOGAT_DATA_DIR`,
   `NOGAT_STATE_DIR`, `NOGAT_HOSTS`, `NOGAT_REQUEST_LIMIT`, `NOGAT_REQUEST_WINDOW`,
   `NOGAT_JOB_LIMIT`), but for `port`;
4. the `[hydrolog]` table of `nogat.toml`, then its `[nogat]` table;
5. the default.

`nogat.toml` is the settings file the Nogat tools share. Its path is `NOGAT_CONFIG`, else
`nogat.toml` in the user configuration directory of `nogat` (`config show` prints it). A missing,
broken or non-UTF-8 file is ignored, so it never stops a calculation. Besides the settings, the web
GUI reads its table `gui` of `[nogat]`, the addresses of the deployment's GUIs for „Aplikacje”, and
Hydrolog's own entry for the start page's link preview ([section 8](#the-other-guis-aplikacje)); it
is no setting of Hydrolog, so `config show` leaves it out.

```toml
[nogat]
lang = "en"

[hydrolog]
log_level = "info"
```

```sh
HYDROLOG_LANG=en hydrolog tc kirpich --length-km 8.2 --slope-m-per-m 0.023
NOGAT_CONFIG=./nogat.toml hydrolog config show
```

`--lang` changes summaries and help only. JSON output, error documents, MCP output and the keys of
results are always English; the Polish texts of the catalog are served from `i18n` of the command
description, and the Markdown report is written in Polish.

## 7. Exchange with Kartograf, Obserwator and Hydrograf

Hydrolog depends on neither Kartograf nor Obserwator and downloads nothing: data arrives as plain
files. Formats and the division of responsibilities are in [INTEGRATION.md](INTEGRATION.md).

- **Kartograf** (spatial data) writes the clay, sand and silt rasters (SoilGrids, g/kg) of
  `kartograf soil download --output-dir DIR`. The `files[].path` entries of its `--json` result
  are the `--clay-file`, `--sand-file` and `--silt-file` of `soil hsg`. Hydrolog reads plain
  files, not a Kartograf store.
- **Obserwator** (IMGW measurement series) writes a daily series with `obserwator series export`.
  The CSV has a `date` column and `Q [m3/s]`; pass it as `--input-file FILE --value-column Q
  --date-column date` to the `stats` commands. Its attribution columns are not data: Hydrolog
  carries their lines into the envelope's `attribution` and `terms_notice` ([ADR-0028](decisions/0028-the-providers-lines-in-every-product.md)); show them
  when you publish results.
- **Hydrograf** (watershed delineation) produces a JSON in the `WatershedParameters` format.
  Only `area_km2` is required; `perimeter_km`, `length_km`, `elevation_min_m`,
  `elevation_max_m`, `cn`, `channel_length_km`, `flow_path_length_km`,
  `flow_path_slope_m_per_m` and the others are optional, and a calculation that needs one
  that is missing (the shape indicators of `morphometry watershed`, the fields of a
  `tc_method`, which are those its source defines, with no substitute: Kirpich takes
  the longest flow path, `flow_path_length_km` and `flow_path_slope_m_per_m`, Hydrograf's
  hydraulic length and the slope of that path) ends with `validation_error`,
  `details.reason` `missing_field` and the field in `details.option`. Give it as
  `--watershed-file` to `morphometry watershed`, `tc watershed`, `hydrograph generate` and
  `report generate`, or load it with `WatershedParameters.from_json`. A bad file is a
  `data_error` with `details.path`.

```sh
kartograf soil download --property clay --depth 0-5cm --stat mean --bbox 626000,480000,628000,482000 --crs EPSG:2180 --output-dir data/kartograf --json
obserwator series export --dataset pl.imgw.hydro_daily --station CODE --variables Q --format csv --output q_daily.csv
```

The agent-facing summary of these flows is in [AGENTS.md](../AGENTS.md).

## 8. The web GUI

In plain words: the GUI is a web page, in Polish, on which a person computes with Hydrolog without
a command line. Each of its five sections starts empty: enter or load the data in the panel
„Dane” (data) on the left and read the result in „Wyniki” (results) on the right, with the charts
between them; the guide has a worked example for each section. The page itself computes nothing.
Every value is a run of a catalog command at its route of `hydrolog server` (`api/v1/<group>/<verb>`),
the same as `hydrolog <group> <command>`, and every result shows that call for the CLI, Python and
MCP. The results are estimates of simplified methods, not a forecast and not an official flood
hazard map. The guide for users, in Polish and also starting in plain words, is part of the page:
„Instrukcja” in the top bar opens a short welcome that links it (`guide/` under the GUI's
address; `instrukcja/` of releases before 0.11.1 answers `308` to it, and the guide's
Polish ids of then still lead to their parts). The hydrology behind the methods is explained in the
[hydrology handbook](podrecznik/README.md) (Polish).

| Section | What it does | Commands |
|---|---|---|
| Hydrogram zlewni | the design hydrograph of one watershed in three steps (watershed, hyetograph, model): empty on a first visit, checked for what the chosen model needs (an empty required field is an error, a value outside its applicability range a warning on its field), then recomputed after every change; the rainfall is a design hyetograph of a typed depth (Euler II: of a typed depth-duration curve) or a series; Nash by Lutz estimates n and K in the same run; the guide's worked example is Kamiennik at Świerzawa | `hydrograph generate` (with `nash_estimation` for Nash by Lutz) |
| Sieć i trasowanie | a network of subcatchments, reaches, reservoirs, junctions and an outlet, built on a canvas as in HEC-HMS's basin model editor or opened from a file or a hand-off: the network's rainfall first, then the elements, then each subcatchment in Hydrogram zlewni's three steps; checked as it is edited and routed by „Oblicz sieć” ([below](#building-a-network-in-sieć)); the guide's worked example is `hydrolog.testing.example_network_document()` | `route schematic` (the layout of the structure and Hydrolog's check), `route network` |
| Statystyka przepływów | flood frequency of annual maxima or of a daily series (the example: 26 annual maxima, 1998 to 2023), with the 95 % confidence interval of the quantiles as „[dolna–górna]” in the tiles and a band under the active curve, and the homogeneity of the series, computed by Statystyk at `statystyk/api/v1/` (below) | `statystyk series frequency`, `statystyk series homogeneity` |
| Kalkulatory | the time of concentration by six methods for the watershed of Hydrogram zlewni, and fifteen single calculators | `tc watershed` and fifteen others |
| Wszystkie polecenia | a form for every listed command of the catalog and for Statystyk's analyses (`series *`, `aggregate *`), named as their command line starts (`statystyk series trend`); no meteorology | Statystyk's analyses, and all of Hydrolog's listed commands but `gui serve`, `config show`, `commands guide`, `commands batch`, `view attribution`, and `soil hsg` and `soil hsg-stats`, whose rasters the server does not take |

A result leaves the page as CSV, JSON or PNG; from Hydrogram zlewni also as a Markdown report
(`report generate`), and from Hydrogram zlewni and Sieć through a print view on A4 (a PDF by the
browser's „Zapisz jako PDF”) and as a hand-off `nogat-handoff/1`. „Wczytaj z Hydrografa” opens a
watershed or a network handed over that way, with the producer's result beside Hydrolog's
([INTEGRATION.md](INTEGRATION.md#web-gui-the-hand-off-with-hydrograf-nogat-handoff1)), and
„Wczytaj z Archiwisty” in Statystyka przepływów opens a station's daily series or annual maxima
handed over by Archiwista
([INTEGRATION.md](INTEGRATION.md#web-gui-a-stations-series-from-archiwista-hydrolog-series1)). „Zgłoś
uwagę” in the top bar sends a report on a problem or an idea to whoever runs the server, who
reads it on the admin page `admin/` ([below](#reports-of-users-zgłoś-uwagę)), and „Aplikacje”
leads to the other GUIs of the deployment ([below](#the-other-guis-aplikacje)).

**Charts.** Every chart is drawn by Nogat's kit chart module (`nogat/nogat-chart.js` and
`.css`, Nogat DEV-15.16, [ADR-0076](decisions/0076-the-charts-are-nogats-kit-chart-module.md)),
in its Polish words. Pointing at a chart, or the arrows (Shift or Page Up and Page Down for ten
steps, Home and End) once it has focus, read the values of its lines at one x; Esc hides the
readout. A chart whose x is a time or a value (Hydrogram zlewni's hydrograph, a node's
hydrograph in Sieć, Statystyka przepływów' density and distribution function, the chart of a
result over time or steps) shows a range of x: a drag over the plot selects it, Ctrl with the
wheel or a trackpad's pinch zooms around the cursor while the wheel alone scrolls the page,
Shift with a drag or a drag with the middle button pans, and a double click, the key `0` or
„Cały zakres” (full range) show the whole again. Under a chart not yet zoomed a lone „+”
(„Przybliż”, zoom in) zooms around the readout or the middle; under a zoomed one „−”
(„Oddal”, zoom out), „+”, „Cały zakres” and the range shown, the y axis fitted to the values
shown unless „Zakres osi” fixes it. On a touch screen two fingers pinch and pan, one finger
scrolls the page and reads the values, and up to 860 px such a chart is drawn at the page's
width. The probability plot on Gumbel paper, a chart of the months of a year and the
comparison of the times of concentration do not zoom. A PNG is the chart as shown, with the
providers' lines under it; a CSV holds the whole series.

The page names the files it saves by Nogat DEV-19.21, `hydrolog_<content>_<qualifiers>.<ext>`:
the content in English, a name the person gave (the watershed's, the series file's, the
network file's) in lower-case ASCII with `-` (the kit's `nameSlug`), a node id as it is.
Hydrogram zlewni saves `hydrolog_hydrograph_kamiennik-swierzawa.csv` and `.png`,
`hydrolog_hydrograph-result_kamiennik-swierzawa.json` and
`hydrolog_report_kamiennik-swierzawa.md`; Statystyka przepływów
`hydrolog_quantiles_<series>.csv` (a pasted series without its part); Kalkulatory and Wszystkie
polecenia `hydrolog_<command>.csv` (`hydrolog_tc-kirpich.csv`, `hydrolog_tc-kirpich-result.json`)
and the tc comparison `hydrolog_tc-comparison.csv`; Sieć `hydrolog_network_<network>.json`,
`hydrolog_network-result_<network>.json`, `hydrolog_network-nodes_<network>.csv`,
`hydrolog_node-hydrograph_<network>_<node id>.csv` and `hydrolog_network-schematic_<network>.png`
and `.svg`, without `_<network>` for the default `network.json`, and a document it saved
(`hydrolog_network_kamiennik.json`) keeps that name when saved again; the hand-off is
`hydrolog_handoff_<subject>.json` and the admin page's statistics
`hydrolog_stats_<first>_<last>.csv` (Nogat's kit).

### Building a network in Sieć

„Schemat sieci” in the centre of Sieć i trasowanie is an editor of `hydrolog-network/1`, after
the basin model editor of HEC-HMS
([ADR-0023](decisions/0023-positions-and-descriptions-in-the-network.md)), and the network is
entered in the order a hydrologist thinks of it: its rainfall first, then the elements on the
canvas, then each subcatchment's data in the order its method needs them. The browser draws the network from its own inputs
and never waits for the library, so an incomplete network has a picture too; Hydrolog still
computes every value.

- **The network first.** Step 1 „Sieć” of „Dane” holds the network's name and description,
  then its time step („Krok czasowy Δt”, `timestep_min`) and „Opad sieci”, Hydrogram zlewni's
  step 2 bound to the network: „Brak” (a network of given hydrographs needs none), a design
  hyetograph of a typed depth, or a series at Δt. It is the document's top `rainfall`, as
  a run of `hydrograph generate` takes it. „Nowa sieć” opens this step, and the empty canvas
  asks for the rainfall first and the elements then; nothing is locked.
- **Elements.** The palette has Hydrolog's five node types: „Zlewnia” (`subcatchment`, also
  HEC-HMS's source when it is given its hydrograph or reads a column of the inflows file),
  „Odcinek” (`reach`), „Zbiornik” (`reservoir`), „Złącze” (`junction`) and „Wylot” (`outlet`).
  HEC-HMS's diversion has no counterpart: a node flows into one node below it ([ADR-0010](decisions/0010-route-network-document-and-output-directory.md)). A new
  element takes the id `Z1`, `R1`, `ZB1` or `J1` with the first free number, the outlet `OUT`.
- **Editing.** An element is placed by a drag from the palette or a click and a cell; a node is
  linked to the node below it by a drag from its handle, by `P` and the arrow keys, by „Połącz z…”
  of the node menu or by „Odpływa do” in „Dane”. Nodes are moved, removed („Usuń i połącz” links
  a removed node's one inflow to the node below it), renamed (the id is checked as the library
  checks it, and every `from` follows) and described (`description`, plain text of up to 500
  characters). „Cofnij” and „Ponów” go through up to 100 steps in memory. Every action has keys
  and a way without dragging; the guide lists the keys.
- **Checks.** After every edit the browser checks the structure with the library's reasons
  (`empty`, `invalid_id`, `reserved_name`, `duplicate_node`, `unknown_upstream`,
  `duplicate_upstream`, `upstream_count` by the `from` bounds of the schema, `several_downstream`,
  `cycle`, `no_outlet`, `several_outlets`, `outlet_has_downstream`, `disconnected_node`), marks
  each node at fault and lists every problem in „Problemy sieci”; a link that would make a cycle,
  an inflow into a subcatchment or an outflow from the outlet is refused with its reason, and a
  second inflow into a reach, a reservoir or the outlet offers „Wstaw złącze”. Once the structure
  and the values are complete, `route schematic` confirms the network 300 ms after the last
  change, and its refusal joins the list.
- **Subcatchments.** Choosing a subcatchment made from rainfall opens its panel beside „Dane”
  („Zlewnia Z1”, the second left panel of the layout; ✕ closes it and keeps the node chosen,
  Enter on the node moves the focus into it): Hydrogram zlewni's own three steps, with the same
  fields, order, checks and (i) explanations. „Zlewnia” has the watershed, „Plik zlewni…” and
  „Wczytaj z Hydrografa”, which reads a hand-off of one watershed into the chosen node (its id,
  links and place stay); „Hietogram” starts at „Jak w sieci”, the network's rainfall in words,
  and takes a design hyetograph or a series as the node's own `rainfall`, at the
  network's Δt; „Hydrogram” asks for the unit hydrograph model first and then shows only its
  fields (Nash by Lutz writes `nash_estimation`). One mapping turns these inputs into the node
  and back (`subcatchmentNode`, `subcatchmentInputs` in `web/src/handoff/mapping.js`), the same
  that makes Hydrogram zlewni's hand-off, and a field that the choice does not show is neither
  saved nor sent. A subcatchment without a model, or with neither its own rainfall nor the
  network's („Brak opadu”), is a problem of its node. After „Oblicz sieć” the panel shows the
  values of that run (tc, the CN after AMC, the unit hydrograph's parameters) while the node is
  unchanged. A subcatchment given its hydrograph („Podany”) or reading its column of the inflows
  file („Z pliku”) keeps its small form in „Dane”, and so do the other nodes. On a phone the
  panel and „Dane” alternate („Dane zlewni →”, „← Dane”).
- **Positions.** Each node stands on a cell of [ADR-0013](decisions/0013-network-schematic.md)'s grid, kept as its `position`. A
  document with a position for every node opens as placed; one without positions takes
  Hydrolog's layout of its structure (`route schematic --structure-only`, [ADR-0025](decisions/0025-the-structure-alone-in-the-schematic.md)) as soon as
  the structure has no problem, whatever values the nodes still miss, and until then stands in
  provisional rows. „Uporządkuj” puts every node where Hydrolog lays the structure out, also in
  a network built from „Nowa sieć” before any value is given. A move or a description never
  marks a result stale; a structural edit or a rename does.
- **Files.** „Zapisz sieć” downloads the document with every `position` and `description` and
  the network's own `description`; `route network --schematic` draws the same picture from it,
  and the GUI reopens it as it was placed. A network with problems is saved by „Zapisz szkic”,
  the same file, which `route network` refuses until the problems are fixed. „Dodaj zlewnię z
  Hydrografa” adds the subcatchments of a hand-off to the open network
  ([INTEGRATION.md](INTEGRATION.md#web-gui-the-hand-off-with-hydrograf-nogat-handoff1)).
- **Hand-offs and the origin of each node.** A hand-off of a network, such as one Hydrograf
  delineates at control points, opens laid out: its top rainfall as the network's, each
  subcatchment through the mapping above, and every node with its origin by Nogat's precedence
  (the node's own entry of `node_provenance`, else the hand-off's `provenance`; a key that names
  no node is left out and named in the load's note). A subcatchment's panel shows the origin of
  its watershed in step 1 (Hydrograf's element, such as „przyrzecze odcinka R1”, with the
  fields changed since), of its rainfall in step 2 and of its runoff in step 3; a reach, a
  junction or the outlet shows its origin in step 3 of „Dane” (how the length and the slope
  were measured, the NMT at the ends, the check length of the vector line). A reach handed
  over without its section is marked until Manning's n and the width are given. The origins
  follow a node through a rename, and Sieć's own hand-off writes them again as `node_provenance`
  under the current ids, with `changed` for the edited fields of a watershed or a reach and
  `{"source": "user"}` for an edited rainfall or runoff and for a node made in Sieć.

### Starting it

```sh
uv tool install "hydrolog[gui] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1"
hydrolog gui serve                              # http://127.0.0.1:8070/, opened in the browser
hydrolog gui serve --no-browser --port 8071     # another port, no browser (a service)
```

The server writes its record `start`, with the address in `url`, on stderr once it listens
([Logs](#logs)) and serves until Ctrl+C or SIGTERM, which stop it gracefully: the command ends
with exit code 0, and with `--json` it prints `hydrolog-gui-serve/1` (`url`, `started_at`,
`stopped_at`). Without the extra `gui` it ends with `missing_dependency`. `--check` serves
nothing and reports the address and whether the port is free:

```bash
hydrolog gui serve --check --json
```

```json output
{"command": "gui serve", "check": true, "result": {"schema": "hydrolog-plan/1", "targets": [], "url": "http://127.0.0.1:8070/", "port_free": "..."}}
```

`hydrolog gui serve` is `hydrolog server` with the page
([ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md)): one
process answers the page and, under `api/v1/` relative to it, the catalog's routes, which the page
calls and scripts may call as well (`api/v1/server`, `api/v1/openapi.json` and the jobs included).

**Statystyk beside the page** ([ADR-0081](decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)).
The general statistics are Statystyk's, and `hydrolog gui serve` also serves Statystyk's REST API
under `statystyk/api/v1/` relative to the page (`statystyk/api/v1/series/frequency`,
`statystyk/api/v1/server`, `statystyk/api/v1/openapi.json`, …), answering `statystyk-result/1` and
`statystyk-error/1`; `hydrolog server` alone does not serve it. It has its own two request workers
(`workers`, the same run timeout), started and stopped with the GUI; a job worker starts only with
a first job. Its runs count in the daily totals (`analyses_run`) and in a public GUI's request
limit, and each request has one access-log record, as Hydrolog's. Its `nogat-server/1` names the
page as its `gui` (`../../../`) and, on a public GUI, the regulamin. Meteorology is no longer in
Hydrolog's GUI: it is Meteorolog's. An old address of a moved command opens its replacement
(`#commands/stats/mann-kendall` opens `statystyk series trend`), an old `#commands/meteo/…` says
that Meteorolog computes it now, and the stored inputs of „Wszystkie polecenia”
(`hydrolog-gui/commands/1`) move once to the replacements, the meteorological ones dropped. The
page keeps these old addresses although Hydrolog 0.15.0 has no command of those names.

### The other GUIs („Aplikacje”)

„Aplikacje” in the top bar, left of the theme switch, is Nogat's app menu (DEV-15.4): it lists the
GUIs of the ecosystem that the deployment names in the table `gui` of `[nogat]` in `nogat.toml`
([section 6](#6-settings)), one key per GUI in lower case (`archiwista`, `hydrograf`, `hydrolog`,
`obserwator`) with its address, absolute or a path on the page's own origin. An entry opens its
GUI in a tab of its own, named `nogat-<name>`, and Hydrolog is marked as the current one.
Without the table, or with Hydrolog alone in it, the button is not drawn; there is no default.
The server reads the file at every page load, so a changed address needs no restart.

```toml
[nogat]
gui = { hydrolog = "http://127.0.0.1:8070/", hydrograf = "http://127.0.0.1:8080/", archiwista = "http://127.0.0.1:8090/" }
```

Hydrolog's own entry is also the address the page publishes to link previews (Nogat DEV-15.18,
[ADR-0078](decisions/0078-the-start-pages-open-graph-tags-from-nogat-gui.md)). The start page (`/`,
`index.html`) always carries a `description`, `og:type`, `og:site_name`, `og:title`,
`og:description` and `twitter:card`; with the entry `hydrolog` the server adds `og:url` (the
address with the page's path and the request's query) and `og:image` (`nogat/og-image.png` under
the address, `image/png`, 1200 × 630, with `og:image:type`, `og:image:width`, `og:image:height`
and `og:image:alt`), so a link to the page on LinkedIn shows Hydrolog's card. Without the entry
both are left out; the request's `Host` is never used. Check it as a crawler does:

```sh
curl -s -A 'LinkedInBot/1.0' https://hydrolog.example.org/ | grep -E 'og:|twitter:'
curl -sI https://hydrolog.example.org/nogat/og-image.png | grep -i content-type   # image/png
```

### Your data in the GUI

- **Inputs stay in the browser.** Each section keeps its inputs, never its results, in the
  browser's `localStorage` under `hydrolog-gui/<section>/1` until „Wyczyść” (every stored shape
  is version 1 until the first release, Nogat REL-1.4: inputs kept under an earlier id, e.g.
  Sieć's `hydrolog-gui/siec/3`, move to version 1 when the section opens, and an older shape is
  dropped; those kept under a section's id before 0.11.1, e.g. `hydrolog-gui/siec/1`, move
  to its id since, `hydrolog-gui/network/1`, the newer key winning when both are there); with them Sieć keeps the positions,
  descriptions and origins of its nodes (its history of
  „Cofnij” stays in the page's memory). The widths of the panels are `hydrolog-gui/layout/1`,
  the choice „Nie pokazuj ponownie” of the welcome dialog `hydrolog-gui/welcome/1` and the theme
  `nogat-theme`, which Nogat's other pages on the same address share.
- **Files stay on the computer.** The page reads a file a person gives (a series, a network, its
  rating tables and inflows, a hand-off) in the browser and sends its data inline with the run:
  Statystyka przepływów a series' values with their dates (or the years of annual maxima) and
  providers' lines, Sieć the network with each rating table as `storage_m3` and `outflow_m3_per_s` and
  each subcatchment's column of the inflows file as `times_min` and `discharge_m3_per_s`. Nothing of a
  person's is kept on the server: there is no session, no cookie and no upload, and a run writes
  no file there. What the page saves it builds itself: the CSVs (Sieć's node tables with the
  columns and providers' lines of `hydrolog_node-hydrograph_<id>.csv`), the JSON, the schematic SVG
  that `route network --include-schematic` returns, the report that `report generate` returns as
  `markdown`, and the CLI line. „Wszystkie polecenia” therefore offers no option that names a file
  and no `force` or `check` of written files; a series or JSON field still reads a file in the
  browser. A request's JSON is at most 20 MiB.
- **Runs go to two worker processes.** The server's two workers run the page's requests (and
  Statystyk's own two its statistics), and a run longer than 30 seconds is stopped (the notice `timeout`). A newer run of the same kind aborts
  the older one's request, which ends `cancelled` with the notice `superseded`.
- **Nothing goes out.** No command uses the network, and the page itself calls only its server.
- **The page loads nothing from other sites.** The server sends a Content-Security-Policy of
  `'self'` without inline scripts or styles, `X-Frame-Options: DENY` and `no-store` for the page's
  own routes (the routes of `api/v1` say how long their answer may be kept).
- **A report goes to whoever runs the server, and only when it is sent** (below).

### Reports of users („Zgłoś uwagę”)

„Zgłoś uwagę” in the top bar opens a dialog with one text field (1 to 5,000 characters, with a
counter) and, under it, „Nie wpisuj danych osobowych.”, in a public GUI followed by „Jeśli chcesz
odpowiedzi, napisz na <the operator's address>” (Nogat DEV-15.12); then „Anuluj” or „Wyślij”, and
the dialog thanks and closes after 2 seconds. There is no contact field. With the text the page
sends a context it adds itself, at most 100,000 bytes of JSON: `view` (the section and its route,
for example `polecenia/uh/nash`), `station` (the station of a station's series opened in
Statystyka przepływów, else `null`), `parameters` (the inputs the section keeps in the browser, a
text longer than 200 characters or with lines and the rest of a list longer than 50 replaced by
their size) and `app_version` (the server's). Never the contents of files, the page's address, the
browser's `User-Agent` or the client's IP address: the server refuses any other field.

**Where reports are kept.** In the SQLite file `<data_dir>/hydrolog/feedback.sqlite3`
([section 6](#6-settings); `hydrolog config show` prints `data_dir`), which the first report
makes, with its directory (mode 0700, the file 0600). One table, `feedback`: `id`, `created_at`
(UTC), `message`, `context` (JSON text) and `is_read`, with the limits as checks; `PRAGMA
user_version` is 1, and a deleted report is overwritten in the file (`secure_delete`). The file
is in WAL mode, so the server, the admin page and `sqlite3` can read it at the same time. A host
that mounts the GUI chooses the directory with `create_app(data_dir=...)`. A file of this table
with `user_version` 2 (its id before Nogat REL-1.4, when every format went back to version 1
until the first release) is read as it is and set to 1 when the server opens it.

**Reports of the earlier form.** A file of the earlier form (the dialog with a name or e-mail,
the page's address, the browser and diagnostics; `user_version` 1 or 0), recognised by its
columns `contact`, `page_url`, `user_agent` and `diagnostics`, is copied whole, with the sqlite
backup API, to `feedback-v1-<UTC time>.sqlite3` beside it (mode 0600) the first time the server
opens it; then its reports keep their ids, dates, texts and read flags, get the context their
page's address and diagnostics give (`view`, `parameters`), and the rest leaves the file (it is
vacuumed). The copy still holds the contacts, addresses and browsers: it is the operator's to
read and delete once its reports are handled.

**The admin panel** (Nogat DEV-15.13, ECO-067). `admin/` under the GUI's address
(`http://127.0.0.1:8070/admin/`; `admin` without the slash answers `308` to it) is Nogat's kit
panel `<nogat-admin>` (kit 1.4.0) with Hydrolog's `admin.js` only: no footer, regulamin link or
menu „Aplikacje”, and `noindex`. It asks for the key and keeps it in the browser tab only
(`sessionStorage`, `hydrolog/admin-key/1`, until „Wyloguj”), then shows three sections:

- „Zgłoszenia”: the reports, 50 a page and newest first, with the count of unread ones; each
  shows its text and, folded under „Kontekst”, its context (view, station, version and the
  view's parameters); „Oznacz jako przeczytane” and back, and „Usuń” after a question.
- „Statystyki”: the daily totals of `stats.jsonl` (a public GUI's, below) for 7, 30 or 90 days
  or the whole record, with their sum, and „Pobierz CSV”; folded under the table, „Co liczą
  kolumny” says what each total counts (as „Daily totals” below): why a visitor may have no page
  view (a tab opened the day before, or restored by the browser from its cache, which the
  server never sees) and why the computations outnumber the page views (each section computes
  when the page opens and at every change).
- „Stan”: the version, when the server started and for how long, the data directory
  `<data_dir>/hydrolog`, the free space of its disk, and the checks `data_dir` (the directory
  can be written; before the first report, the directory above it, where the first write makes
  it) and `feedback_db` (the reports' file can be read, with its counts), each `ok` or `failed`.

The key is that of `~/.config/nogat/keys/hydrolog-admin-api.key`, else of the file that
`HYDROLOG_ADMIN_API_KEY_FILE` names ([section 6](#6-settings)); the server reads it at every
request, so a new key in the file applies at once. Without either, every admin route refuses
everyone (`401 unauthorized`, `details.reason` `admin_key_not_configured`): no key is generated, and
none is logged. A file that cannot be used stops the start; spoilt later it shuts the panel, and the
`app` log says why. A long random key does it:

```sh
install -d -m 700 ~/.config/nogat/keys
(umask 077; openssl rand -hex 32 > ~/.config/nogat/keys/hydrolog-admin-api.key)
```

No answer of the panel, its page or its API, is
stored by the browser (`Cache-Control: no-store`).

The page's own routes, for scripts as well (paths relative to the GUI's address), beside the
catalog's routes under `api/v1/` and `GET api/terms` (`{"terms", "operator_email", "gui"}`: the
regulamin, the operator's address and the table `gui` of `[nogat]`, read at every request); the
routes under `api/admin/` are Nogat's core admin API, the same in every GUI:

| Route | Request | Answer |
|---|---|---|
| `GET health`, `HEAD health` | none | `{"status": "ok", "app": "hydrolog", "version"}`, the installed version (`Cache-Control: no-store`): the uptime check of Nogat DEV-15.21 (standard 1.11), which reads no data and calls no provider; a public GUI neither limits nor counts it ([below](#a-public-gui-regulamin-limit-logs-totals)) |
| `POST api/feedback` | `{"message", "context": {"view", "station", "parameters", "app_version"}}` (JSON, at most 256 KiB); any other field is refused | `{"id": 7, "status": "ok"}` |
| `GET api/admin/feedback?limit=50&offset=0` | `X-Admin-Key`; `limit` 1 to 200 | `{"items": [...], "total", "unread_count"}`, newest first |
| `PATCH api/admin/feedback/{id}` | `X-Admin-Key`; `{"is_read": true}` | the report, as listed |
| `DELETE api/admin/feedback/{id}` | `X-Admin-Key` | `{"status": "deleted"}` |
| `GET api/admin/stats?from=2026-11-01&to=2026-11-30` | `X-Admin-Key`; UTC days, both included; by default the last 30 days up to today | `{"days": [...], "totals": {...}}`: the lines of `stats.jsonl` in the period, today's as counted so far, with the keys of the file (a missing total is 0); `totals` sums every key but `visitors` |
| `GET api/admin/status` | `X-Admin-Key` | `{"app": "Hydrolog", "version", "started_at", "uptime_s", "data_dir", "disk": {"free_bytes", "total_bytes"}, "checks": [{"name", "status", "detail"}]}` |

An error is a problem document (`application/problem+json`) that is also `hydrolog-error/1`:
`validation_error` (400; `details.parameter` and `details.reason`, for example `unknown_field`
for a field outside the form, `too_long` with `max_length`, `too_large` for a context over
100,000 bytes, `format` for a day that is not
`YYYY-MM-DD`, or `maximum` for `from` after `to`), `unauthorized` (401; `admin_key_missing`,
`admin_key_invalid` or `admin_key_not_configured`), `not_found` (404; `feedback_not_found`) or
`io_error` (500; the file could not be used, `feedback_store_failed` and the like, without its
path).

**Reading and backing up.** Besides the admin panel, `curl` with the key or `sqlite3` on the file
read the reports; SQLite's `.backup` copies the file consistently while the server runs (a plain
copy of the file alone can miss what is still in `feedback.sqlite3-wal`). To restore, stop the
server and put the copy in the file's place.

```sh
curl -s -H "X-Admin-Key: $(cat ~/.config/nogat/keys/hydrolog-admin-api.key)" "http://127.0.0.1:8070/api/admin/feedback?limit=50"
sqlite3 -header -column ~/.local/share/nogat/hydrolog/feedback.sqlite3 \
  "SELECT id, created_at, is_read, substr(message, 1, 60) AS message FROM feedback ORDER BY created_at DESC"
sqlite3 ~/.local/share/nogat/hydrolog/feedback.sqlite3 \
  "SELECT json_extract(context, '$.view') FROM feedback WHERE id = 7"
sqlite3 ~/.local/share/nogat/hydrolog/feedback.sqlite3 ".backup feedback-$(date +%F).sqlite3"
```

### Running it as a service behind a proxy

The GUI has no accounts and no sign-in: anyone who reaches it can compute within the limits above.
Keep it on `127.0.0.1` and let an authenticating reverse proxy publish it, for
example a Cloudflare Tunnel whose public hostname points at `http://127.0.0.1:8070` together with a
Cloudflare Access application on that hostname, or a web server that asks for a sign-in. Another
address (`--host 0.0.0.0`) exposes the GUI without a sign-in; the command warns with
`exposed_without_auth`. The page uses relative URLs only, so a proxy may also publish it under a
path prefix.

The GUI answers for `localhost`, the loopback addresses, `--host`, the addresses of `[nogat] gui` and
the names in the setting `hosts` (`HYDROLOG_HOSTS`, or a list in `[hydrolog]`), read at the start; a
request for another `Host` is `403 forbidden`, `invalid_host`. So behind a proxy that keeps `Host`,
as `cloudflared` does, name the public address in `[nogat] gui` or `hosts`, and behind
`--host 0.0.0.0` the computer's name or address. Keep no `keys/hydrolog-front.key` and no
`keys/statystyk-front.key` in the account that runs the GUI: they are the keys of a server's
clients, and with one of them the page or its statistics answer `401` to every browser.

Run it under an account of its own: `hydrolog gui serve --no-browser --host 127.0.0.1 --port 8070`.
The admin key is that account's own fixed file, `~/.config/nogat/keys/hydrolog-admin-api.key`.
SIGTERM stops the server and its worker processes.
`curl -s http://127.0.0.1:8070/health` answers `200` with `{"status": "ok", "app": "hydrolog",
"version": …}` when the server runs (under a proxy's prefix, `<prefix>/health`); Szkarpawa
serves this route for both `gui serve` and `hydrolog server`. The GUI also mounts Statystyk's
`GET` and `HEAD statystyk/health` (`<prefix>/statystyk/health` under a host's prefix).
Point uptime monitors at these paths, not at the page: a public GUI counts neither
health check in its daily totals or request limit (Nogat DEV-15.21), while the page
would count the monitor as a visitor and a page view. Mounting the GUI's app inside
another application is in
[INTEGRATION.md](INTEGRATION.md#web-gui-the-page-and-its-app).

Install a server from a release tag. In a checkout installed with `uv sync --locked --no-editable`
add `--reinstall-package hydrolog` after every new commit: uv decides by the version whether the
installed project is current, and commits between releases share one version (`X.Y.Z.devN`), so
without the option it keeps the old code without a word.

### Logs

`hydrolog gui serve` keeps Nogat's three logs (DEV-12.4 to DEV-12.9,
[ADR-0037](decisions/0037-nogats-logs-in-gui-serve.md)) in every run, public or not, through
Nogat's reference module, which Szkarpawa copies unchanged (`szkarpawa.nogat_logging`). Each record
is one line of JSON valid against `nogat-log/1` (Nogat's `schemas/log/record-1.schema.json`) in
`<state_dir>/hydrolog/logs/<kind>-YYYY-MM-DD.jsonl`, by the UTC date of its `time`:

- `access`: one record per request (`method`, `path` with its query, `status`, `bytes`,
  `duration_ms`, `agent`, a random `request_id`), the answers of the request limit included. The
  page's files (`css/`, `src/`, `vendor/`, `nogat/`, `schemas/`, `theme-init.js`) and the reads of
  the catalog (`api/v1/commands/list`, `api/v1/commands/schema`, `api/v1/view/…`, `api/v1/server`,
  `api/v1/openapi.json`) are logged only when answered with 400 or more. A query parameter that may
  hold personal data or a secret (`q`, `name`, `email`, `key`, `token`…) keeps its name only:
  `?q=&lat=51.2`.
- `app`: warnings, errors and exceptions of the server, the exception's type, message and stack
  with every IP address written `[ip]`.
- `lifecycle`: `start` with the settings `url` and `public`, `stop`, and `prune` when old files
  are deleted.

No log holds the client's address, a cookie, a header, a request body or a file's name; of the
`User-Agent` only its kind is kept (`agent`: `browser`, `bot`, `script` or `none`), and the
`request_id` is never sent to the client. The server deletes a file once its date is 14 days old,
at the start and at every midnight UTC, so no setting of journald, root or a cron job is needed.
Standard error, and so the journal of a service, gets only the lifecycle records and errors
reduced to their type (`request_id` and `message` `null`); the warnings of the start
(`exposed_without_auth`, `No regulamin: …`) are held until the record `start` and then go to the
`app` log. uvicorn's own access log is off.
Read the last 14 days without the requests answered below 500 with `jq` (`apt install jq`, or its
static release binary in `~/.local/bin`):

```sh
jq -cs 'sort_by(.time)[] | select(.kind != "access" or .status >= 500)' ~/.local/state/nogat/hydrolog/logs/*.jsonl
jq -r 'select(.kind == "access") | "\(.status) \(.agent)"' ~/.local/state/nogat/hydrolog/logs/access-*.jsonl | sort | uniq -c
```

Use is counted only by the daily totals of a public GUI (below), never from the logs. A proxy in
front keeps its own logs: `cloudflared` at its default level (`info`) logs no client address; do
not run it with `--loglevel debug`.

### A public GUI (regulamin, limit, logs, totals)

A deployment that opens the GUI to anyone without signing in sets the table `operator` of
`[nogat]` in `nogat.toml` (Nogat DEV-15.7, DEV-18.1) and Hydrolog's public address in
`[nogat] gui`. The server reads them at the start ([ADR-0034](decisions/0034-a-public-gui-regulamin-limit-logs-totals.md)):

```toml
[nogat]
gui = { hydrolog = "https://hydrolog.example.org/" }

[nogat.operator]          # a deployment open to others
name = "…"
email = "…"
terms_effective = 2026-11-20
processor = "Cloudflare, Inc."
processor_transfer = "Dane mogą być przekazywane do USA na podstawie decyzji Komisji Europejskiej w sprawie EU-U.S. Data Privacy Framework."
processor_cookie = ""
mail_provider = "iCloud Mail (Apple)"
mail_transfer = "Mogą być przetwarzane poza Europejskim Obszarem Gospodarczym."

[hydrolog]                # optional: the request limit per client address
request_limit = 300
request_window = 60
```

- **The regulamin.** The server fills the regulamin of Nogat's GUI kit (`web/nogat/nogat-terms.html`,
  kit 1.4.0, regulamin 1.1) with these values and the blocks of Hydrolog's sources
  (IMGW-PIB, ČHMÚ), serves it at `terms.html` beside the page (`regulamin.html` answers `308` to it) and links it without a footer
  ([ADR-0039](decisions/0039-the-regulamin-in-the-rail-and-the-welcome-no-footer.md)): the small
  link „Regulamin” at the bottom of the rail of the sections (not in a phone's bottom bar), the
  welcome dialog's „Regulamin serwisu”, the last entry of the menu „Aplikacje” and the end of the
  guide's contents; the dialog „Źródła i warunki” of a view's strip of the providers' lines links
  it as „Regulamin serwisu” too; every such link opens a new tab. A key missing
  or empty (only `processor_transfer`, `processor_cookie` and `mail_transfer` may be empty)
  leaves no page and no link, with the warning `No regulamin: missing values: …` on standard
  error, before the record `start` ([Logs](#logs)). A change needs a restart. The kit publishes a
  corrected or new text of the regulamin (1.1 since kit 1.4.0: the base map among the settings the
  browser keeps, the API and the programs that use it, such as the QGIS plugin Goniec, among the
  ways to use the service); the operator sets a new `terms_effective` only when the terms change.
- **The request limit.** At most `request_limit` requests of one client address in
  `request_window` seconds; the address stays in the server's memory for its window only. Static
  files and the reads of the catalog (`api/v1/commands/list`, `api/v1/commands/schema`,
  `api/v1/view/…`, `api/v1/server`, `api/v1/openapi.json`) are not counted, nor
  `health` or the mounted Statystyk server's `statystyk/health`; a page load costs about
  two requests (the page and `api/terms`) and a computation
  one. Over it: `429` with
  `Retry-After`, for an API route the error `rate_limited`, for a page „Zbyt wiele żądań.
  Spróbuj ponownie za <n> s.”. Behind a
  proxy, the client's address is the last one the proxy adds to `X-Forwarded-For`, trusted only
  from the addresses in uvicorn's `FORWARDED_ALLOW_IPS` (default `127.0.0.1`: `cloudflared` on the
  same machine); a proxy on another machine needs its address there.
- **Logs.** The same as in every run ([Logs](#logs)): the requests over the limit are in the access
  log with `429`, `health` like any request, and no log names the client.
- **Daily totals** in `<data_dir>/hydrolog/stats.jsonl`, one JSON line per UTC day, rewritten
  every five minutes, at midnight UTC and at the stop; a restart adds to the day's line:

  ```json
  {"date": "2026-11-20", "visitors": 41, "page_views": 77, "stations_opened": 6, "analyses_run": 512, "downloads": 19}
  ```

  `visitors`: distinct HMAC-SHA-256 of the client address and the `User-Agent` of the counted
  requests but the admin panel's, under a 32-byte salt drawn at the start and at every midnight
  UTC, kept in memory only (after a restart a visitor counts again); `page_views`: the app (`/`),
  its guide (`guide/`) and the regulamin served (200 or 304), not the admin panel, not a
  section opened inside the page and not a page the browser shows from its own cache (a tab it
  restores), so a visitor may have computations and no page view; `stations_opened`: stations'
  series from a hand-off opened in Statystyka przepływów; `analyses_run`: computations the server
  answered `ok` (the routes of `api/v1` and their jobs, not the plans of `check`, the catalog's
  documents of the group `commands` or the views of `view`), about six at each page load, since
  every section computes its stored inputs; `downloads`: files the page saved on the person's
  disk (exports, the report, hand-off files). The page tells the server of the last two
  (`POST api/stats/station`, `POST api/stats/download`, no body). Either uptime check,
  `health` or `statystyk/health` (`GET` or `HEAD`, an uptime monitor's), counts in none
  of the totals, not as a visitor and not as a page view (Nogat DEV-15.21, standard 1.11).
  The admin panel's „Statystyki” shows the totals and says what each counts.
- **The admin panel is the operator's.** Put it behind a sign-in, for example a Cloudflare Access
  application on exactly the paths `/admin`, `/admin/*` and `/api*/admin/*` of the GUI's
  hostname (Nogat DEV-15.13, ECO-098: the third pattern covers `/api/admin/` and the admin API
  of every later version); the rest stays public. The admin key still guards the API, and the panel's
  requests stay under the request limit.

After a start `api/terms` under the public address answers with `"terms": "terms.html"` when the GUI
is public, and `terms.html` with `200`.

## 9. The REST server (`hydrolog server`)

`hydrolog server` (extra `server`: Starlette and uvicorn; Nogat AGI §6,
[ADR-0075](decisions/0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md)) serves
the catalog over HTTP: every command with a route answers at `/api/v1/<group>/<verb>` what
`hydrolog <group> <verb> --json` prints, the `hydrolog-result/1` envelope. It is the interface of
Latarnik, of Obserwator's analyses on request and of other programs; agents may use it, the CLI,
MCP or Python alike.

```sh
uv tool install "hydrolog[server] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1"
hydrolog server                     # http://127.0.0.1:8070/, until Ctrl+C or SIGTERM
hydrolog server --port 8071         # another port; --host 0.0.0.0 listens on every address
```

It listens on `127.0.0.1` and the setting `port`, 8070 by default, the port of `hydrolog gui serve`,
so run one of the two on a port. Like `gui serve` it writes its record `start` with the address on stderr once it
listens and keeps its logs in `<state_dir>/hydrolog/logs` ([Logs](#logs)); a port in use is a
`conflict` (`port_in_use`) and a missing extra `missing_dependency`. It has no `--lang`: its
documents are English and only the titles of its errors follow `Accept-Language`.

The server also inherits Szkarpawa's `GET` and `HEAD /health`: both answer `200` with
`{"status": "ok", "app": "hydrolog", "version": "<installed version>"}` and
`Cache-Control: no-store`, without consulting files or providers. Its API page is at
`/api/v1/docs/`, with `/api/v1/docs/nogat-api-docs.js`,
`/api/v1/docs/nogat-api-docs.css` and `/api/v1/openapi.json`; each path is relative
to the server's mount prefix. These are served by Szkarpawa, not separate routes
of Hydrolog's GUI.

**The routes** come from the catalog's `rest` (`{method, path, key}`), which `hydrolog commands
list --json` gives for every command:

| Route | Answer |
|---|---|
| `GET /api/v1/<group>/<verb>?<option>=<value>&...` | a command whose options are all scalars, such as the `tc` methods (not `tc watershed`), `uh scs`, `cn lookup`, `soil texture`, `config show` and `commands list`; `true`/`false` or `1`/`0` for a switch, each option once |
| `POST /api/v1/<group>/<verb>` | every other command, its options a JSON object in the body (at most 20 MiB); `?check=true` plans a command that has `--check` |
| `GET /api/v1/server` | `nogat-server/1`: the tool, its version, `api` `{"1": "../v1"}` relative to the document, and its capabilities (the served groups and `jobs`) |
| `GET /api/v1/openapi.json` | OpenAPI 3.1 of every route, from the catalog |
| `POST /api/v1/jobs` | a job of a long command, below |
| `GET /api/v1/jobs/<id>`, `GET /api/v1/jobs/<id>/result`, `POST /api/v1/jobs/<id>/cancel` | the job, its result, its cancellation |

```sh
curl -s "http://127.0.0.1:8070/api/v1/tc/kirpich?length_km=8.2&slope_m_per_m=0.023"
curl -s -X POST http://127.0.0.1:8070/api/v1/cn/weighted \
  -H 'Content-Type: application/json' -d '{"cn_values": [72, 85], "areas": [1.2, 0.8]}'
```

The first answers the envelope of `tc kirpich` (`"tc_min": 85.85676702638006`, with the notices
`outside_applicability`), the second that of `cn weighted` (`"cn": 77.19999999999999`). An
envelope comes with `200` whatever its `status` (`partial`, `failed`, `cancelled`), as the CLI
prints it; a run longer than 30 s ends `cancelled` with the notice `timeout` (two worker
processes serve the requests).

**No file on the server.** The server takes no path and writes no file. An option that names a
file (`input_file`, `network_file`, `output`, `schematic_output`...) is `403 forbidden`, reason
`local_option`; for an input its `details.inline` names the options that carry the same data in
the request, where it has them: `values` and `dates` or `half_years` for a series, `network` for
a network, `watershed` or `area_km2` and `cn` for a watershed, `calls` of `commands batch`. An
output option is left out, so the writing commands are read-only here: `report generate` without
`output` answers the report's text in `markdown`, `commands batch` with `calls` its envelopes in
`results`. Three commands are not served, their path answering `403 forbidden`, reason
`not_served`: `gui serve` (it starts a server) and `soil hsg`, `soil hsg-stats` (their inputs are
rasters, which have no inline form).

**The key.** A command whose `rest.key` is true, `commands batch` and `config show`, needs the
server's key in the header `X-API-Key`: that of `keys/hydrolog-api.key`, else of the file
`HYDROLOG_API_KEY_FILE` names ([section 6](#6-settings)), read once, at the start. Without it the
answer is `401 unauthorized` with the reason `api_key_missing`, `api_key_invalid` or, when the server
has no key, `api_key_not_configured`. Every other route is open.

**The clients' keys.** With `keys/hydrolog-front.key`, else the file `HYDROLOG_FRONT_KEY_FILE` names
(a line `<client> <64 hexadecimal digits>` per key, two for a client whose key changes), every
request but `/health` needs `Authorization: Bearer <key>` (`401`, `front_key_missing` or
`front_key_invalid`), each key has the limits for itself, and the commands of the run key answer
`403 forbidden`, `public_read_only`. It is for a front such as Latarnik, not for the GUI.

**Hosts and limits.** The server answers for `localhost`, the loopback addresses and `--host`;
name in `hosts` a public name, a container's name or the address behind `--host 0.0.0.0`, or the
answer is `403 forbidden`, `invalid_host`. A write from a page of another site is `403`,
`cross_site`, and a `POST` body that is not `application/json` `400`, `content_type`. One client
gets `request_limit` requests in `request_window` seconds (300 in 60), above them
`429 rate_limited`, `request_limit`. These rules are Szkarpawa's
([its guide](https://github.com/Daldek/Szkarpawa/blob/main/docs/USAGE.md#the-server)).

**Jobs** (`nogat-job/1`). The long commands, `commands batch` and `route network`, also run as
jobs on worker processes of their own (one, at most 600 s a job), so they never hold the
requests' workers:

```sh
curl -si -X POST http://127.0.0.1:8070/api/v1/jobs -H "X-API-Key: $(cat ~/.config/nogat/keys/hydrolog-api.key)" \
  -H 'Content-Type: application/json' \
  -d '{"command": "commands batch", "options": {"calls": [{"command": "tc kirpich", "options": {"length_km": 8.2, "slope_m_per_m": 0.023}}]}}'
# 202, Location: jobs/<id>, {"schema": "nogat-job/1", "id": "<id>", "state": "queued", ...}
curl -s http://127.0.0.1:8070/api/v1/jobs/<id>          # "state": "succeeded", "progress": {"done": 1, "total": 1}
curl -s http://127.0.0.1:8070/api/v1/jobs/<id>/result   # the envelope of commands batch
```

A job checks its access and options as the route would. Its `state` is `queued`, `running`,
`succeeded`, `partial`, `failed`, `cancelled` or `interrupted` (a stop of the server ended it;
the ids of active jobs are kept in `<state_dir>/hydrolog/jobs.json` for the next start);
`commands batch` reports its `progress`, the calls done of the calls given. Before the end `…/result` is `409 conflict`
(`job_running`), and for an interrupted job `job_interrupted`; `…/cancel` answers `202` and a
cancelled job's result is the `cancelled` envelope with the notice `job_cancelled`. An ended job
is kept an hour, then `404 not_found` (`job_expired`; an id never given: `no_job`). One client
has at most `job_limit` active jobs, two by default (`429 rate_limited`, `job_limit`,
`Retry-After: 10`), and a
command that is not long is `400 validation_error` (`not_a_job`). Options and results stay in
memory only.

**Caching.** A `GET` answer of a read-only command, with status `ok`, is
`Cache-Control: public, max-age=3600` with an `ETag` (`304` to `If-None-Match`). Every other answer
is `no-store`.

**Errors** are `application/problem+json` documents that are also `hydrolog-error/1`: `type`
(the entry of Nogat's error registry), `title` (in the language of `Accept-Language`), `status`
(the registry's HTTP status of the code), `detail`, `instance`, and `code`, `message`, `hint`,
`details`, `exit_code`, `command` as in the CLI; an invalid option adds `errors[]` with a JSON
Pointer, `/query/<option>` or `/body/<option>`. A path under `/api/v1` that is no route is
`404 not_found` (`unknown_route`), another method `405 method_not_allowed` with `Allow`, a body
that is no JSON object or larger than 20 MiB `400 validation_error`. The refusals of a client's key,
a host, another site, a body's type and the request limit have `code`, `detail`, `hint` and
`details`, without `message`, `schema` and `exit_code`.

**Behind a proxy.** Keep the server on `127.0.0.1` and let the proxy in front of it publish it.
It takes the client's address from `X-Forwarded-For` (the right-most address that is no trusted
proxy) and the scheme from `X-Forwarded-Proto` only when they come from a trusted proxy:
`FORWARDED_ALLOW_IPS` (uvicorn's variable: addresses or networks, comma-separated, `*` for any),
`127.0.0.1` without it. The client's address is the one whose active jobs are counted.
Links and `Location` are relative, so the proxy may publish the server under a path prefix
(Latarnik's `/hydrolog/v1/`).

## Capabilities

47 commands in 17 groups, all computed offline. The MCP tool is `hydrolog_` plus the command name with `_`; every command is also available as `hydrolog.run_command("<command>", **options)`. The commands Hydrolog 0.14.x kept as deprecated aliases of Statystyk's and Meteorolog's (`stats flood-frequency`, `meteo spi`, …; Nogat ECO-108, [ADR-0081](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)) were removed in 0.15.0: call `statystyk` and `meteorolog`.

| Group | Task | CLI command | MCP tool | Python (`hydrolog.operations`, else the module named) |
|---|---|---|---|---|
| Time of concentration | Overland flow time (FAA) | `tc faa` | `hydrolog_tc_faa` | `tc_faa` |
| | Time of concentration (Giandotti) | `tc giandotti` | `hydrolog_tc_giandotti` | `tc_giandotti` |
| | Overland flow time (Kerby) | `tc kerby` | `hydrolog_tc_kerby` | `tc_kerby` |
| | Overland plus channel time (Kerby-Kirpich) | `tc kerby-kirpich` | `hydrolog_tc_kerby_kirpich` | `tc_kerby_kirpich` |
| | Time of concentration (Kirpich) | `tc kirpich` | `hydrolog_tc_kirpich` | `tc_kirpich` |
| | Time of concentration (NRCS lag, NEH 630) | `tc nrcs` | `hydrolog_tc_nrcs` | `tc_nrcs` |
| | Time of concentration of a watershed by any method | `tc watershed` | `hydrolog_tc_watershed` | `tc_watershed` |
| Curve numbers | The whole TR-55 curve number table | `cn list` | `hydrolog_cn_list` | `cn_list` |
| | Curve number of a soil group and land cover | `cn lookup` | `hydrolog_cn_lookup` | `cn_lookup` |
| | Curve number range of a land cover | `cn range` | `hydrolog_cn_range` | `cn_range` |
| | Area-weighted curve number of a watershed | `cn weighted` | `hydrolog_cn_weighted` | `cn_weighted` |
| Effective rainfall | Effective precipitation by SCS-CN | `scs effective` | `hydrolog_scs_effective` | `scs_effective` |
| Precipitation | Areal precipitation (arithmetic, Thiessen, IDW, isohyets) | `precip areal` | `hydrolog_precip_areal` | `precip_areal` |
| | Design hyetograph (block, triangular, Beta, Euler II) | `precip hyetograph` | `hydrolog_precip_hyetograph` | `precip_hyetograph` |
| Unit hydrographs | Clark unit hydrograph | `uh clark` | `hydrolog_uh_clark` | `uh_clark` |
| | Nash cascade unit hydrograph (n and K, Lutz, urban regression) | `uh nash` | `hydrolog_uh_nash` | `uh_nash` |
| | SCS (NRCS) unit hydrograph | `uh scs` | `hydrolog_uh_scs` | `uh_scs` |
| | Snyder synthetic unit hydrograph | `uh snyder` | `hydrolog_uh_snyder` | `uh_snyder` |
| Runoff hydrograph | Design direct-runoff hydrograph | `hydrograph generate` | `hydrolog_hydrograph_generate` | `hydrograph_generate` |
| Flood routing | Cascade of linear reservoirs routing of a hydrograph, exact for any time step (writes a file if an output is given) | `route cascade` | `hydrolog_route_cascade` | `route_cascade` |
| | Lag routing of a hydrograph (writes a file if an output is given) | `route lag` | `hydrolog_route_lag` | `route_lag` |
| | Level-pool (storage indication) routing of a hydrograph through a reservoir with a storage-outflow table (writes a file if an output is given) | `route level-pool` | `hydrolog_route_level_pool` | `route_level_pool` |
| | Muskingum routing of a hydrograph over sub-reaches (writes a file if an output is given) | `route muskingum` | `hydrolog_route_muskingum` | `route_muskingum` |
| | Muskingum-Cunge routing of a hydrograph over a reach with its section or celerity (writes a file if an output is given) | `route muskingum-cunge` | `hydrolog_route_muskingum_cunge` | `route_muskingum_cunge` |
| | Hydrographs routed down a river network of catchments, reaches, reservoirs and junctions (writes a table per node if an output directory is given) | `route network` | `hydrolog_route_network` | `route_network` |
| | The schematic of a river network, laid out without routing it | `route schematic` | `hydrolog_route_schematic` | `route_schematic` |
| Morphometry | Geometric, shape and relief indicators | `morphometry watershed` | `hydrolog_morphometry_watershed` | `morphometry_watershed` |
| River network | River network order statistics (Strahler, Shreve) | `network stats` | `hydrolog_network_stats` | `network_stats` |
| Flow statistics | Baseflow by the Lyne-Hollick filter, the baseflow index and the recession constant | `stats baseflow` | `hydrolog_stats_baseflow` | `stats_baseflow` |
| | Characteristic values of the first and second degree (WQ to NQ, WWQ to NNQ, WWW to NNW) of a daily series or IMGW-PIB's half-years | `stats characteristic` | `hydrolog_stats_characteristic` | `stats_characteristic` |
| | Low-flow quantiles from annual minima of a daily series or IMGW-PIB's half-years | `stats low-flow` | `hydrolog_stats_low_flow` | `stats_low_flow` |
| | Low-flow (drought) sequences below a threshold, across gaps, with yearly summaries | `stats low-flow-sequences` | `hydrolog_stats_low_flow_sequences` | `stats_low_flow_sequences` |
| | Flow regime: Pardé coefficients, Dynowska's regime type, seasonality index | `stats regime` | `hydrolog_stats_regime` | `stats_regime` |
| | Annual and monthly runoff volumes, the cumulative volume of a year | `stats runoff-volume` | `hydrolog_stats_runoff_volume` | `stats_runoff_volume` |
| Hydrometry | Rating curve Q = a(H - H0)^b, also of dated pairs by range of years and period | `hydrometrics rating-curve` | `hydrolog_hydrometrics_rating_curve` | `hydrometrics_rating_curve` |
| | Water level zones NTW, STW, WTW (Rybczyński) | `hydrometrics water-level-zones` | `hydrolog_hydrometrics_water_level_zones` | `hydrometrics_water_level_zones` |
| Soil | HSG GeoTIFF from clay, sand and silt rasters (writes a file) | `soil hsg` | `hydrolog_soil_hsg` | `soil_hsg` |
| | Area and share of HSG A-D in an HSG raster | `soil hsg-stats` | `hydrolog_soil_hsg_stats` | `soil_hsg_stats` |
| | USDA texture class and HSG of one sample | `soil texture` | `hydrolog_soil_texture` | `soil_texture` |
| Report | Markdown calculation report (writes a file) | `report generate` | `hydrolog_report_generate` | `report_generate` |
| Views | The lines each data provider's terms require, and the retired lines, for a client that shows the data without a run | `view attribution` | `hydrolog_view_attribution` | `view_attribution` |
| Settings | Effective settings and their sources | `config show` | `hydrolog_config_show` | `szkarpawa.catalog.config.config_show` |
| Web GUI | The web GUI, served on this computer until it is stopped (for a person, so no MCP tool) | `gui serve` | none (`hydrolog_gui_serve` is not a tool) | `gui_serve` |
| Catalog and guides | Run the catalog calls of a JSON Lines file in one process (writes a file) | `commands batch` | `hydrolog_commands_batch` | `szkarpawa.catalog.meta.commands_batch` |
| | Render AGENTS.md, llms.txt or a block (writes a file) | `commands guide` | `hydrolog_commands_guide` | `szkarpawa.catalog.meta.commands_guide` |
| | List the commands | `commands list` | `hydrolog_commands_list` | `szkarpawa.catalog.meta.commands_list` |
| | Options, units, rules and examples of a command | `commands schema` | `hydrolog_commands_schema` | `szkarpawa.catalog.meta.commands_schema` |

## When to use

Hydrolog computes the standard quantities of watershed hydrology:

- design direct-runoff hydrograph (peak discharge, time to peak, volume): a block, triangular or Beta design hyetograph (Polish hietogram) of a total, or the Euler type II storm of ATV-DVWK-A 118 built from the depth-duration curve of one probability (PMAXTP, KOSTRA-DWD or a local formula), SCS-CN effective rainfall and an SCS, Nash, Clark or Snyder unit hydrograph;
- lumped flood routing of a discharge hydrograph at a regular time step: lag (`route lag`), Muskingum with sub-reaches (`route muskingum`), Muskingum-Cunge from the slope and the channel section or celerity of the reach (`route muskingum-cunge`), a cascade of linear reservoirs with an exact kernel for any time step (`route cascade`) and a reservoir or a reach with a storage-outflow table, by storage indication (`route level-pool`), and down a river network of subcatchments, reaches, reservoirs and junctions described in a JSON document (`route network`); in Python the network is made of objects, a subcatchment given its hydrograph or making it from a watershed and a rainfall of its own (a design storm or a record, SCS-CN and a unit hydrograph), and `ControlPointNetwork` builds it as an application picks points on the streams, outlet first; the outflow is returned or written to a CSV file that the next `route` command reads, a network writes one file per node;
- time of concentration (Kirpich, NRCS, Giandotti, FAA, Kerby, Kerby-Kirpich), TR-55 curve numbers (CN) and the area-weighted CN of a watershed;
- hydrologic soil groups (HSG) from clay, sand and silt rasters such as SoilGrids;
- watershed shape and relief indicators, river network order (Strahler, Shreve), areal precipitation (Thiessen, IDW, isohyets);
- hydrological statistics of daily flow series: characteristic flows (Polish WWQ to NNQ), low-flow frequency and low-flow (drought) sequences, runoff volumes, the flow regime, baseflow, rating curves, water level zones;
- a Markdown calculation report of a design hydrograph.

The same commands run from Python, from a shell or a CI job, from an AI agent over MCP and, for a person, in the web GUI; results are JSON documents.

## When not to use

- Downloading or preparing spatial data (digital elevation model (DEM, Polish NMT), land cover, the topographic database BDOT10k, soil rasters): use [Kartograf](https://github.com/Daldek/Kartograf). Hydrolog only reads the files it is given.
- Measurement series and stations of IMGW-PIB (Polish Institute of Meteorology and Water Management) and CHMU (Czech Hydrometeorological Institute): use [Obserwator](https://github.com/Daldek/Obserwator); `obserwator series export` writes the CSV that the `stats` and `hydrometrics` commands read.
- General statistics of a series (flood frequency, Mann-Kendall trend and Sen's slope, homogeneity tests, duration curves, the season of floods and low flows, the annual cycle, threshold events, daily and monthly statistics): use [Statystyk](https://github.com/Daldek/Statystyk). Climatology of a weather station (precipitation, spells, SPI, air temperature, snow cover, the hydrothermal coefficient): use [Meteorolog](https://github.com/Daldek/Meteorolog). Hydrolog's former commands of these analyses (`stats flood-frequency`, `meteo spi`, …) were deprecated aliases of theirs through 0.14.x and were removed in 0.15.0 (see Capabilities).
- Watershed delineation from a DEM: use [Hydrograf](https://github.com/Daldek/Hydrograf) or a GIS; Hydrolog takes the resulting area, lengths and elevations.
- Hydraulics (water levels, inundation mapping, backwater) and channel routing by the Saint-Venant equations: use [Hydraulik](https://github.com/Daldek/Hydraulik) (2D flood screening, research stage) or an external tool such as HEC-RAS. Hydrolog routes discharge only, with lumped hydrologic methods.
- Reservoir operation (gates, release rules), water quality, groundwater, snowmelt, erosion, Green-Ampt infiltration: not covered ([docs/SCOPE.md](https://github.com/Daldek/Hydrolog/blob/main/docs/SCOPE.md)); use a specialised external model.

## Related tools

- [Kartograf](https://github.com/Daldek/Kartograf) downloads Polish and Czech geodata (elevation, land cover, soils); the `files[].path` values in the `--json` result of `kartograf soil download --output-dir DIR` are the clay, sand and silt rasters of `soil hsg`.
- [Obserwator](https://github.com/Daldek/Obserwator) provides IMGW-PIB and CHMU series: `obserwator series export --output FILE` writes the CSV that `--input-file` of the `stats` and `hydrometrics` commands (and of Statystyk's and Meteorolog's) reads; `obserwator pmaxtp fetch` fetches the PMAXTP table of a point, whose depths are typed as the `--total-mm` of a design storm or, for all durations at one probability, as the curve of an Euler II storm.
- [Statystyk](https://github.com/Daldek/Statystyk) computes the general statistics of a series (frequency, trend, homogeneity, duration curves, seasonality, harmonics, threshold events, daily and monthly aggregates); Hydrolog's hydrological statistics and its GUI use it. [Meteorolog](https://github.com/Daldek/Meteorolog) computes the climatology of a weather station. Both are Nogat computation tools on [Szkarpawa](https://github.com/Daldek/Szkarpawa), as Hydrolog is.
- [Hydrograf](https://github.com/Daldek/Hydrograf) is a web app for watershed delineation and design hydrographs built on Hydrolog; watersheds travel as `WatershedParameters` JSON, and watersheds and the networks it delineates at control points as hand-offs `nogat-handoff/1` with the origin of each node ([docs/INTEGRATION.md](https://github.com/Daldek/Hydrolog/blob/main/docs/INTEGRATION.md)).
- [Retman](https://github.com/Daldek/Retman) is a Polish natural-language command layer over the ecosystem tools; it is designed to drive Hydrolog through the command layer (`hydrolog.operations`).
- [Hydraulik](https://github.com/Daldek/Hydraulik) screens 2D floods (research stage) and uses the Beta and Euler type II hyetograph classes of Hydrolog; [Nogat](https://github.com/Daldek/Nogat) holds the shared standards and the registry of these tools.
- External alternatives: HEC-HMS when a study needs several sub-basins, channel routing, reservoirs or calibration; HEC-RAS for hydraulics and inundation; EPA SWMM for urban drainage networks; WhiteboxTools or pysheds for watershed delineation and flow routing on a DEM.

## For AI agents

- [llms.txt](https://github.com/Daldek/Hydrolog/blob/main/llms.txt) and [AGENTS.md](https://github.com/Daldek/Hydrolog/blob/main/AGENTS.md) state the scope, the workflow, the error codes and typical flows (design hydrograph of a watershed file, low-flow frequency from an Obserwator export, HSG from SoilGrids rasters); both are generated from the command catalog. `hydrolog commands guide --format agents` (or `llms`) prints them; `--format agents-md-block --inject AGENTS.md` puts a compact block into another repository's AGENTS.md.
- The catalog is served by the tool: `hydrolog commands list` (names, operation ids, summaries, computation versions) and `hydrolog commands schema --command "tc kirpich"` (options with units, bounds and allowed values, result schema, rules, examples, errors, the `computation_version`, and the typical ranges the command checks with their sources, `typical_ranges`, which only the document of one command carries). In MCP these are the tools `hydrolog_commands_list` and `hydrolog_commands_schema`; `--schema` after any command prints its description instead of running it.
- Work in four steps: discover, check, run, read. A result is a `hydrolog-result/1` envelope (`status` is `ok`; a failing command ends with an error instead, and `commands batch` with failed calls is `partial` or `failed` with an `items` entry per call, exit 10 or 11), an error a `hydrolog-error/1` document.
- Calculations are read-only. Four commands write one file (`report generate`, `soil hsg`, `commands guide`, `commands batch`), and so does every `route` command that is given `--output`; they take `--output`, `--check` and `--force`: `--check` writes nothing and returns the plan, `result.targets[]` with `option`, `path` and `action` (`write`, `replace` or `conflict`); an existing file is replaced only with `--force`. `route network` writes one table per node into the directory of `--output-dir` (`-o`), and its schematic into the SVG file of `--schematic-output`, the same way: its plan lists every file, and a directory that is, or lies in, the store of another Nogat tool is refused (`conflict`, `details.reason` `output_in_store`). `--include-schematic` puts the schematic in the result instead, the document as `schematic` and its SVG as `schematic_svg`, and writes nothing (the way `hydrolog server` gives it). A `route` command without `--output`, and `route network` without `--output-dir` or `--schematic`, has no file to plan: it returns the routed hydrographs, also with `--check`.

```bash
hydrolog commands schema --command "tc kirpich" --json
hydrolog commands guide --format llms --output guide.txt --check --json
```

```json output
{
  "command": "commands guide", "check": true,
  "result": {"schema": "hydrolog-plan/1", "targets": [{"option": "output", "path": "...", "action": "write"}]}
}
```

## Installation details

Hydrolog needs Python 3.12 or newer, Git and [uv](https://docs.astral.sh/uv/getting-started/installation/); it is not on PyPI and is installed from a release tag of its Git repository. `uv tool install "hydrolog[gui] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1"` installs the CLI and the web GUI (the `gui` extra adds Starlette and uvicorn); `uv tool install "git+https://github.com/Daldek/Hydrolog.git@v0.17.1"` installs the CLI without the GUI, and `uv add "hydrolog @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1"` adds the Python library to a uv project. `hydrolog --version` prints the installed version. `hydrolog gui serve` opens <http://127.0.0.1:8070/> (open it yourself if the browser does not); Ctrl+C stops it, and it has no sign-in ([Running it as a service behind a proxy](#running-it-as-a-service-behind-a-proxy)). MCP client setup: [5. The MCP server](#5-the-mcp-server).

Optional dependencies are extras; add them in brackets, for example `"hydrolog[raster,mcp] @ git+https://github.com/Daldek/Hydrolog.git@v0.17.1"`. Without extras, the library, the CLI and every command except the two raster commands, `gui serve` and `hydrolog server` run on NumPy, SciPy, platformdirs and [Szkarpawa](https://github.com/Daldek/Szkarpawa) (`szkarpawa`, the framework of the Nogat computation tools that makes Hydrolog's CLI, MCP and REST interfaces from its catalog, installed from its Git tag).

| Extra | Brings | Needed for |
|---|---|---|
| `raster` | rasterio, pyproj | `soil hsg` and `soil hsg-stats` (GeoTIFF rasters) |
| `mcp` | mcp >= 2.3, < 3 | the MCP server |
| `server` | starlette, uvicorn | the REST server (`hydrolog server`) |
| `gui` | starlette, uvicorn | the web GUI (`hydrolog gui serve`) |
| `viz` | matplotlib, seaborn | plots in `hydrolog.visualization` (Python only, outside the command catalog) |
| `all` | all of the above | everything |
