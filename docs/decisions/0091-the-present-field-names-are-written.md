# 0091. The present field names are written

- Status: accepted
- Date: 2026-12-24
- Follows: [ADR-0090](0090-documents-are-open-and-read-by-both-names.md), which taught the readers
  both names, and Nogat's data model (DAT-1.2, DAT-6.2, DAT-7.1, DAT-10)
- Amends: [ADR-0008](0008-routing-conventions.md) (the hydrograph table),
  [ADR-0077](0077-english-identifiers-in-the-guis-addresses-and-the-public-names.md)
  (`hietogram_type`)

## Context

ADR-0090 let every reader take `discharge_m3_per_s` beside `discharge_m3s`. Once that version is
in use, the writers can change.

## Decision

1. **Results, networks, watersheds and tables have the present names alone**, and the schemas of
   the package describe them alone. The old names of a stored document, table or watershed are
   read for good.
2. **The options that the convention of the command line replaced are gone** (`--first-year`,
   `--values`, `--x`...), and `--bbox` needs `--crs`.
3. **In Python an old attribute and an old argument work until 0.23.0**, with the warning
   `Deprecated`. Formulas, their specs and the ordinates of a unit hydrograph take the same
   suffixes, so that one quantity has one spelling in the code; their `formula_version` stays,
   since nothing is computed otherwise.
4. **A table ends its lines with CRLF**, and `PROVENANCE.json` stands beside it. The envelope
   names each input file with its SHA-256, its variable and unit and, for a hand-off, the
   provider and the station (`provenance.inputs`).
5. **`hietogram_type` of a design rainfall is refused** (`former_name`), and the error names
   `hyetograph_type`. A field that is passed over in silence would lose the shape of the storm.

## Consequences

- `computation_version` rises for the 16 commands whose documents changed; no number did.
- A network of Hydrograf from before Hydrolog 0.11.1 needs one field renamed.
