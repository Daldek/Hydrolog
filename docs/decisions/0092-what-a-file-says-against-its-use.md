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
- a unit in parentheses (`t (h)`) was no unit;
- the time of the rows stood in a column of another name (`t [h]`, `czas_h`), as `01.07.2024
  6:00` or as an hour alone, and the step was 5 minutes again;
- a unit stood at the end of a name (`Q_l_per_s`), in another spelling (`dm3/s`, `godz.`) or
  before a remark (`[cm a.s.l.]`), and the numbers were taken in the command's unit;
- a CSV had no header, and its first row was lost.

## Decision

1. **A unit of another quantity than the variable is refused** (`unit_mismatch`) also where the
   series keeps its own unit: a discharge, a stage or a water temperature by `parameter`, the
   levels of `hydrometrics`. A text that is no unit of Nogat's table changes nothing.
2. **A rain file gives its own step** to `hydrograph generate` and `report generate` when it
   has a column of times and `timestep_min` is not given: a column with a unit of time, of
   dates in any order that can be told, or of hours of the clock, whatever its name
   (`hydrolog.catalog._columns`). It is the median step of its rows, so a gap does not change it. The notice `step_of_the_file` says so
   when it is not 5 minutes. When nothing gives the step, 5 minutes are assumed and
   `timestep_assumed` says so, for inline depths too; a design storm has 5 minutes by its own
   choice. A
   `timestep_min` that is given still decides. Rows that are not all as far apart as the step
   used are told: `step_not_of_the_file`. A row earlier than the one before it is refused
   (`times_not_increasing`), also in `scs effective`: the retention depends on the order of the
   depths, and a file with the newest row first gave the storm backwards.
3. **Numbers with both marks**: a column with decimal points and a `1,234`, or with decimal
   commas and a `1.234`, is refused (`thousands_separator`). A column of whole numbers with
   `1,234` and no point stays 1.234: nothing in it tells one comma from the other.
4. **A unit of the table in parentheses is a unit** (`t (h)`, `Q (l/s)`); `Q (mean)` declares
   none. So is one at the end of a name (Nogat DEV-8.2) and the table's column `unit`, in the
   usual spellings. The end of a name counts when it is a unit of the command's quantity or a
   rate (`P_mm_per_h`, refused), and cm or mm at the end of a discharge (refused); `_in` and,
   but for a time, a single letter do not count: `P_m` may be a mean. An unknown unit beside a
   time is refused.
5. **A CSV whose first row holds values is refused** (`no_header`).
6. **One table of the forms**, `hydrolog.testing.file_forms`, says how each is read. Hydrolog's
   tests and those of a page that reads files in the browser hold to it, so that both read a
   file alike.
7. `computation_version` rises by one for the 14 other commands that read a table; the six
   `route` commands have risen since the last release already. The result of a file without
   such a contradiction does not change.
