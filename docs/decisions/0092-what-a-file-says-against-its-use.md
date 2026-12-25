# ADR-0092: What a file says against its use

Status: accepted · Date: 2026-12-25

## Context

The unit of a column is converted or refused since 0.17.1. A file may contradict its use in
other ways, and Hydrolog passed over them:

- a rain file with the times of its rows, 10 minutes or an hour apart, was read in steps of
  `timestep_min`, 5 minutes by default;
- a stage (`H [cm]`) given to `stats low-flow`, or to `stats characteristic` with the default
  `--parameter Q`, was analysed as a discharge;
- `1,234` in a column with decimal points was read as 1.234;
- a unit in parentheses (`t (h)`) was no unit.

## Decision

1. **A unit of another quantity than the variable is refused** (`unit_mismatch`) also where the
   series keeps its own unit: a discharge, a stage or a water temperature by `parameter`, the
   levels of `hydrometrics`. A text that is no unit of Nogat's table changes nothing.
2. **A rain file gives its own step** to `hydrograph generate` and `report generate` when it
   has a column `time_min`, `time`, `date` or `datetime` and `timestep_min` is not given: the
   median step of its rows, so a gap does not change it. The notice `step_of_the_file` says so
   when it is not 5 minutes, the step of a file without times and of a design storm. A
   `timestep_min` that is given still decides. Rows that are not all as far apart as the step
   used are told: `step_not_of_the_file`. A row earlier than the one before it is refused
   (`times_not_increasing`), also in `scs effective`: the retention depends on the order of the
   depths, and a file with the newest row first gave the storm backwards.
3. **Numbers with both marks**: a column with decimal points and a `1,234`, or with decimal
   commas and a `1.234`, is refused (`thousands_separator`). A column of whole numbers with
   `1,234` and no point stays 1.234: nothing in it tells one comma from the other.
4. **A unit of the table in parentheses is a unit** (`t (h)`, `Q (l/s)`); `Q (mean)` declares
   none. The end of a name declares one too, as Nogat's names do (DEV-8.2): `Q_l_per_s` was
   taken as m³/s with the notice `unit_assumed`, and in the `route` commands without a word. It
   counts when it is a unit of the command's quantity, or a rate (`P_mm_per_h`, refused). `_in`
   and, but for a time, a single letter (`_m`) do not count: `P_m` may be a mean.
5. `computation_version` rises by one for the 14 other commands that read a table; the six
   `route` commands have risen since the last release already. The result of a file without
   such a contradiction does not change.
