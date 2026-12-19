# 0082. The declared unit of a series input

- Status: accepted
- Date: 2026-12-17
- Builds on: Nogat's units table and DEV-8.2; the series reader in
  `hydrolog.catalog.inputs` and the input-unit correction for Hydrolog 0.15.0

## Context

A series exported by Obserwator can name its column `Q [m3/s]` or
`spring_yield [l/s]`. Previously, `stats runoff-volume` treated both as m³/s:
ten days at 1 l/s yielded 864,000 m³ instead of 864 m³, with no warning.
A `hydrolog-series/1` also declares the unit of its variable. Some commands
compute in a specified unit, while others report values in their input unit.

## Decision

1. A command that computes in a fixed unit reads the declaration in a CSV/JSON
   column's trailing `[unit]` or the `unit` of a `hydrolog-series/1` variable.
   A column named with the command's unit suffix (for example `discharge_m3s`)
   declares that unit as well. Conversion uses Szkarpawa's copy of Nogat's
   units table (`l/s` to `m3/s`, `cm` or `m` to `mm`); the unit's quantity must
   match the command's. The values used by the calculation are in its unit.
2. A declared unit of another quantity or not in the table is a
   `validation_error` with `details.reason: unit_mismatch`, `details.unit`
   and `details.expected`; for a file the details also name its path and column.
   A column without a declared unit and inline values are taken in the
   command's unit with a `unit_assumed` notice. The previous implicit-unit
   inputs remain usable, but are no longer silently ambiguous.
3. A command that does not convert values keeps the declared input unit in
   its result (`unit`, or `level_unit` for the levels of
   `hydrometrics rating-curve`); without one the field is null. The result
   schema keeps its `/1` name because these fields are optional.

## Consequences

- `stats runoff-volume` on 1 l/s for ten days now returns 864 m³, rather than
  864,000 m³. A non-convertible declaration fails instead of producing an
  incorrectly scaled answer.
- Consumers can inspect the unit in results that retain the input's scale;
  the calculation's unit does not depend on the input's column name alone.
- The input-unit behavior and error/notice details are documented in
  [USAGE](../USAGE.md) and [CHANGELOG](../CHANGELOG.md); the related command
  results and corpus cases check the behavior.
