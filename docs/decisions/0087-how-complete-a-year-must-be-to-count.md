# 0087. How complete a year must be to count

- Status: accepted
- Date: 2026-12-24
- Amends: [ADR-0085](0085-values-that-are-no-measurement-and-years-the-record-cuts.md)
  points 4, 5 and 8 (which years have annual values)
- Follows: Statystyk's
  [ADR-005](https://github.com/Daldek/Statystyk/blob/develop/docs/decisions/005-how-complete-a-year-must-be-to-count.md),
  which holds the test and the sources in full

## Context

Hydrolog had two rules for a year with days without a value. `stats low-flow` left it out for
one missing day; `stats characteristic`, the threshold SNQ and `stats regime` kept it with any
number of days, so a year with three days gave an "annual minimum". Both rules lose something:
the first throws away measured floods and low flows, the second mixes seasons into the means.

The texts gave KZGW (2017) and WMO-No. 1029 (2009) as the source of complete years. Read again,
**neither asks for them**. KZGW (2017, pp. 6-9) defines the annual maximum as the highest value
in the year and asks for 30 of them, without a rule for a year with missing days. WMO-No. 1029
(p. 27) reports limits of 5 or 10 % of missing days as often used (347 or 329 days with a value)
and leaves the choice to the study. IMGW-PIB publishes no characteristic of a period with a
break.

Statystyk tested the limits on 40 complete Polish records of 40 years, with the real gaps of
other gauges put into them. The error of a value against the complete record (root mean square,
%):

|Years that count|SNQ|SWQ|100-year flood|
|---|---|---|---|
|any number of days|40.1|5.0|6.0|
|300 days or more|4.3|3.6|7.7|
|330 days or more|5.1|4.4|9.1|
|350 days or more|6.1|5.2|10.2|
|every day|8.3|5.8|11.7|

## Decision

1. **A hydrological year has an annual minimum, mean and maximum when at least 300 of its days
   have a value**, in `stats characteristic`, `stats low-flow`, the threshold
   `mean_annual_minimum` of `stats low-flow-sequences` and `stats regime`. The option
   `min_year_days` (1 to 366) moves the limit. A year that the record begins or ends inside
   never counts (ADR-0085, point 3).
2. **The rule, its words and its default are Statystyk's**: `usable_years`, `annual_extremes`
   and `record_cut_years` of `statystyk`, its notices `record_cuts_years`,
   `short_years_left_out`, `years_with_one_half_left_out` (IMGW-PIB's half-years),
   `years_with_missing_days` and `extreme_left_out`, and the text of its
   option. Hydrolog keeps no copy of them.
3. **The default is wider than the limits in use**, by the test and not by a source, and every
   text that names it says so. A study that must rest only on maxima known to be the highest of
   their year (KZGW, 2017) or on characteristics as IMGW-PIB publishes them sets 366; 347 and
   329 are the limits WMO-No. 1029 reports. Against 366 the default gains years, and floods that
   were measured; it loses the certainty that each annual value is the true one.
4. **WWQ and NNQ stay values of all days.** One that lies in a year left out for its days is
   named as one of a cut year is (`partial_year_extremes`, `extremes_of_partial_years`).
5. **The result says what it rests on**: `years_with_missing_days` gives each year used with
   missing days and the number of its days with a value, `incomplete_years` of `stats low-flow`
   and `short_years` and `cut_years` of `stats characteristic` the years left out.
   `extreme_left_out` names a year left out whose minimum is lower than every one used.
6. **Sums keep needing every day** (`stats runoff-volume`), because a missing day lowers a sum
   and not a mean. `stats baseflow` had 300 days already.

## Consequences

- Values change for records with gaps. Of 2,772 European gauges with ten or more years they
  change at 420; by more than 5 %, SNQ at 111, SWQ at 62 and NWQ at 169. The
  `computation_version` of the four commands is 4.
- `stats low-flow` gains years and can fit a record it refused. `stats characteristic` loses
  years with few days. A record without a year that counts is refused as before
  (`no_whole_year`, now with `min_year_days` and `short_years`).
- `hydrolog.statistics._hydrological_year` (private) has `days_of_usable_years` in place of
  `record_cut_years`, `days_of_whole_years` and `annual_extremes`; the Tier B rule of that name
  replaces `record_cut_years` and `complete_year_extremes`.
