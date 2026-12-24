# 0086. The curve numbers of BDOT10k's land cover as data that other tools read, and loamy sand in group A

- Status: accepted
- Date: 2026-12-24
- Builds on: [ADR-0051](0051-the-tr55-table-as-data-no-invented-fair-rows.md) (the TR-55 table as data)
- Amends: [ADR-0066](0066-the-soil-texture-and-hsg-tables-as-data.md) (the group of loamy sand, the rows of `texture_hsg.csv`)
- Amended by: [ADR-0088](0088-loam-silt-loam-and-silt-are-soil-group-c.md) (point 6: loam, silt loam and silt are group C)

## Context

Hydrograf and Hydraulik give the same place different curve numbers: each keeps its own table from the classes of the
topographic database BDOT10k to the covers of TR-55. Kartograf keeps a copy of Hydrolog's table of soil groups, and a
raster it stored with one table would be used again after the table changed. Hydrolog holds the TR-55 numbers that all of
them take.

`soil texture` puts loamy sand in group A, while the text of `cn lookup` called it typical of B. The same text called
loam and silt loam typical of C, where `soil texture` answers B.

## Decision

1. **`cover_cn.csv` is the one cover table.** It gives each class of BDOT10k (a layer and the value of its attribute) a
   cover and a condition of `tr55_cn.csv`, with the reason. It holds no curve numbers, so they cannot part from the
   TR-55 table. The assignment is Hydrograf's (its ADR-0074, ADR-0075 and ADR-0078), of which it lists every class. It
   agrees with Hydrograf's code at 56ac012b on all 46 classes and four soil groups (frozen oracle).
2. **Other tools read it through the library**: `hydrolog.cover_cn` with `COVER_ROWS`, `cover_curve_number` and the
   spec `COVER_CN`, whose `formula_version` is the version of the table; `hydrolog.texture` gives the same for the table
   of soil groups. The path of a file is no interface.
3. **A class that the table lacks is refused.** It is never given the cover of another. A polygon without the attribute
   has a row of its own (value `none`).
4. **A changed table has a new version.** `tests/contract/shared_tables.json` records, for each version of the two
   tables, the SHA-256 of their values (for the cover table with its curve numbers).
   `tests/contract/test_shared_tables.py` fails when the values change under an old version.
5. **Loamy sand is in group A, in both commands.** Table 7-1 of NEH 630 ch. 7 gives A to its conductivity in a soil
   deeper than 100 cm to rock and water; B needs a denser layer or a water table within that depth, which a texture alone
   does not show. `cn lookup` now names, for each group, the textures that `soil texture` puts there; a test compares
   them.
6. **`texture_hsg.csv` has one row for the classes that share a group and a source.** Loam, silt loam and silt are one
   row, because they are one question ([ADR-0066](0066-the-soil-texture-and-hsg-tables-as-data.md), still open). No
   group changes.

## Consequences

- No result of a command changes, so no `computation_version` does.
- A tool stores the version with every product made with a table and compares it before it uses the product again.
- CORINE Land Cover has no table: no tool computes a curve number from it.

## Alternatives considered

- **The curve numbers written into `cover_cn.csv`:** a second copy of the TR-55 numbers.
- **A command that prints the table:** the tools that need it are Python programs that already depend on Hydrolog; a
  command can follow when someone needs one.
