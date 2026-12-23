# 0085. Values that are no measurement, and years the record cuts

- Status: accepted
- Date: 2026-12-24
- Builds on: [ADR-0029](0029-station-analyses-for-obserwator.md) (a day without a value),
  [ADR-0063](0063-the-station-statistics-by-specs.md), [ADR-0082](0082-the-declared-unit-of-a-series-input.md)

## Context

An independent check of the station statistics found two inputs that gave a wrong result
without a word:

- A file may carry the code its provider writes where it has no value. IMGW-PIB's
  `99999.999` became the highest discharge of a period (WWQ) and a volume of millions of
  cubic metres; `-999` became NNQ and a negative volume.
- A record from 1 January to 31 December begins and ends inside a hydrological year. The
  minimum of its last two months is no annual minimum, yet it entered SNQ. For the Kaczawa at
  Świerzawa SNQ rose by 4 % (1991-2020) to 35 % (2016-2020), and the deficit below it up to
  seven times. `stats low-flow-sequences` said nothing.

## Decision

1. **A discharge below 0 and a provider's code of a gap are refused** by every command that
   reads a discharge, a stage or a water temperature it knows as such: `stats …` (the daily
   series and the half-years), `hydrometrics rating-curve` and `water-level-zones`, and the
   hydrographs of `route …` and `route network`. The error is `validation_error` with
   `details.reason` `gap_code` or `outside_physical_range`, `count`, the first `value` and its
   `first_date` (`first_time_min` of a hydrograph) and `first_row`. A stage and a temperature
   may be negative.
2. **One list, `GAP_CODES` of `hydrolog.catalog.inputs`**, holds the codes with the provider's
   document: 99999.999 (IMGW-PIB: daily discharge; every half-year characteristic), 9999 for a
   stage and 99.9 for a water temperature (IMGW-PIB's daily files), -999 for a discharge (GRDC).
   A value is a code when it equals the number in the file, before a conversion of units, never
   when it is near it. 9999 and 99.9 are codes in the provider's unit only: 9999 mm is a stage.
   Refused, not read as a gap: a number the program silently drops hides a file that was read
   wrongly.
3. **A hydrological year that the record begins or ends inside is cut**: the year of the first
   day with a value unless that is 1 November, of the last unless that is 31 October. The
   record is the whole input, so `first_year` and `last_year`, which name whole years, cut
   none.
4. **`stats characteristic` leaves cut years out** of the first and the second degree, their
   half-years too, so that every value of a result is of the same years. The threshold SNQ or
   SNW of `stats low-flow-sequences` is taken from the same years. `cut_years`, `years` and
   `threshold_years` say which.
5. **`stats regime` leaves cut years out.** Pardé's coefficient is the long-term mean of a
   month over the long-term mean of the year; both are means of whole years, in which every
   month counts as often. `hydrological_years` lists the years used.
6. **`stats runoff-volume` names a cut year and computes as before.** The volume of a year
   stands with `complete` false; the annual mean and the mean cumulative volume are already
   those of complete years. A mean monthly volume needs whole months, and a cut year has them.
7. **A record without a whole year has no annual values**: `calculation_error`,
   `details.reason` `no_whole_year`, from `characteristic`, `regime` and the threshold SNQ.
8. **A year with days without a value inside the record stays**, as before, named by
   `years_with_missing_days`; the threshold SNQ now names it too. `stats low-flow` keeps its
   stricter rule (complete years only), `stats baseflow` its own (300 days), and a threshold
   from the duration curve describes all days of the period.
9. **`stats low-flow` names repeated zeros**: when no distribution fits because the river runs
   dry, the error says in how many years, with `details.zero_minima`.

## Consequences

- Results change only for records that begin or end inside a hydrological year, and errors for
  values that were never measured. The commands' `computation_version` is raised.
- The highest flood of a cut year is not in WWQ. The notice `record_cuts_years` names the year.
- A series of a single calendar year has no characteristic values and no regime.

## Alternatives considered

- **A notice only**: leaves the shifted SNQ and the threshold taken from it.
- **Complete years only, as `stats low-flow`**: one missing day would drop a year from WWQ and
  SSQ, which IMGW-PIB's records of the past often have.
- **Codes read as gaps**: convenient, but 9999 or 99.9 of another provider may be a
  measurement, and the reader would not learn that it was dropped.
