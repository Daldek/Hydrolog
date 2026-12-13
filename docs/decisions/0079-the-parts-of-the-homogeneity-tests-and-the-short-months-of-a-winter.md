# 0079. The parts of the homogeneity tests and the short months of a winter

- Status: accepted
- Date: 2026-12-05
- Amends: [ADR-0022](0022-homogeneity-tests.md) (the result of `stats homogeneity` describes its two parts) and
  [ADR-0032](0032-meteorological-statistics-of-a-station-the-group-meteo.md) (a winter of `meteo snow` names the
  months that fail the completeness rule)
- Builds on: Nogat plan `2026-12-05-obserwator-feedback`, step H1 (approved by the author on 2026-12-05, answer 5:
  „H1 in Hydrolog `0.12.0`”), its requests R5 and R7 and the contract it fixes between Hydrolog and Obserwator; Nogat
  AGI-4.1 (an optional field keeps the version)

## Context

Obserwator shows `stats homogeneity` of a station's annual maxima and `meteo snow` of its winters. Two reports of its
„Zgłoś uwagę” (#18.3 to #18.6) asked what Hydrolog computes but does not give:

- The Mann-Whitney and Kolmogorov-Smirnov tests compare the values before `split_year` with those from it on, but the
  result names the split only (`split_index`, `split_year`): a reader who sees „not homogeneous” cannot see by how
  much or in which direction the parts differ, and the medians of the two periods were asked for by name (R7).
- A winter of `meteo snow` is counted only when every month from October to May has enough days (WMO-No. 1203,
  4.4.1 d), and `SnowYear` says only `complete`. Obserwator lists an incomplete winter as „bez dość pomiarów” without
  saying which months fall short (R5); the rule is Hydrolog's, so the months it rejects must come from Hydrolog.

## Decision

1. **The parts of `stats homogeneity`.** `HomogeneityResult` (and so `hydrolog-stats-homogeneity/1`) gains `before`
   and `after`, after `split_year`, each a `HomogeneityPart` `{first_year, last_year, n, mean, median}`: the years of
   the first and the last value of the part (`null` when the series has no years), the number of its values, their
   arithmetic mean and their median (numpy's: of an even number the mean of the two middle values), in the unit of
   the series. `before` is the first `split_index` values, the part before `split_year`; `after` the rest, from
   `split_year` on; `before.n + after.n = n_years`. They are the two samples the two-sample tests compare, whatever
   chose the split (`split_year` or the halves). A Tier B row `homogeneity_parts` declares them (Nogat CMP-2.2, as
   `daily_statistics` declares the mean and median of the days of the year); the handbook shows it in chapter 10.
2. **The short months of a winter.** `SnowYear` (a row of `years` of `hydrolog-meteo-snow/1`) gains `short_months`,
   after `complete`: the months from October to May, in the winter's order (10, 11, 12, 1, …, 5), that do not have
   enough days by the rule that already decides `complete`, `MonthQuality.enough` of WMO-No. 1203 4.4.1 d: more than
   10 days missing, or 5 or more missing in a row (a month without a value fails both). A complete winter has `[]`;
   `complete` is exactly `short_months == []`. No rule changes, so the Tier B rows `snow_cover_day` and `snow_season`
   keep their texts.
3. **Both documents keep `/1`.** Hydrolog's result schemas are loose (top-level types, extra fields allowed;
   `scripts/generate_result_schemas.py`), a field added after the first version is never `required` (`_ADDED_FIELDS`:
   `before` and `after` there; `short_months` is a key of a nested row, which the schema does not describe), and a
   consumer of `/1` reads the fields it knows. Under AGI-4.1 an optional field is an additive change, as [ADR-0015](0015-catalog-additions-for-the-gui.md),
   [ADR-0021](0021-fit-methods-of-flood-frequency.md), [ADR-0042](0042-the-euler-type-ii-storm-from-a-depth-duration-curve.md) and [ADR-0074](0074-intervals-of-the-quantiles-and-of-the-median-annual-flow-duration-curve.md) added theirs to `/1`. The fields are always present in the results of Hydrolog
   0.12.0 and absent from those of earlier releases, so a consumer must accept their absence (stored results of
   Obserwator's analyses).

## Consequences

- The release that carries this is 0.12.0 (a minor release: new fields of public results); Obserwator's
  `v3.6.0` reads the fields when its release set takes that Hydrolog (the plan's O2: the medians of the parts and the
  short months of a winter), and must still read a stored result without them.
- The library's `HomogeneityResult` and `SnowYear` gain required constructor fields: code that built them itself must
  pass the new ones (no such code in the ecosystem: Hydrolog builds them; Obserwator reads the JSON).
- The CLI's text shows the parts under `before` and `after` and the months as a column of the table of winters; the
  GUI's „Wszystkie polecenia” labels `before`, `after` and their `n` in Polish.
- Tests: the parts of a series with a known split by hand (`tests/unit/test_homogeneity.py`), the short months of a
  winter with 11 days missing in January, one with 5 in a row in March and a complete one
  (`tests/unit/test_meteo_snow.py`), and the catalog's example excerpts (`tests/contract/test_catalog.py`).

## Rejected

- **A new version `/2`** of either document: nothing is removed or changed in meaning; a new version would make every
  consumer move for two fields.
- **The missing days per month** instead of the months: the plan asked for the months the rule rejects; the counts
  are another quantity, which no consumer asked for.
- **The parts' medians only**: `n` and the years say what the medians are of; the mean costs nothing and is what
  the tests' parts are usually compared by.
