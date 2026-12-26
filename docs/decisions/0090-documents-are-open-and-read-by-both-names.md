# 0090. Documents are open, and their fields are read by the old and the new names

- Status: accepted
- Date: 2026-12-25
- Amends: [ADR-0010](0010-route-network-document-and-output-directory.md),
  [ADR-0020](0020-a-stations-series-through-the-handoff.md) and
  [ADR-0023](0023-positions-and-descriptions-in-the-network.md): an unknown field of
  `hydrolog-network/1` and `hydrolog-series/1` is no longer an error
- Follows: Nogat's data model (DAT-1.1, DAT-4.1, DAT-6.1)

## Context

A strict reader shows a misspelt field, and that is why ADR-0010 and ADR-0023 refused what they
did not know. It also makes every added field a break: a Hydrolog from before `position` refuses
every network that has one. Nogat's data model gives fields new names (`discharge_m3_per_s` for
`discharge_m3s`), which no producer can write while one reader refuses them.

## Decision

1. **A reader passes over a field it does not know**, at the top of a network, in a node, its
   `position`, its `watershed`, `runoff` and `rainfall`, and in a series. One notice
   `unknown_field` names them all by their place (`R1.lenght_m`), so a misspelt one is still
   seen. A series inside a hand-off gives none: a program wrote it.
2. **A field whose unit suffix changed is read by either name**, in a document and as a column of
   a hydrograph or rating table. In a document both may stand with one value; two different values
   are an error (`names_disagree`), and a `null` hides nothing. The pairs are those of
   Nogat's `vocabulary.json`, which Szkarpawa holds. An error names the field as the document
   does.
3. **Hydrolog writes the old names still.** The schemas of the package name both, the old one
   `deprecated`, and a document needs one of them. The objects of the library have the new names
   beside the stored ones (`hydrograph.discharge_m3_per_s`).
4. A subcatchment still has one source: discharges beside a watershed stay a `conflict`.
5. `hydrological_year`, its start and its length are Statystyk's.

## Consequences

- A field that belongs to another kind of node (`lag_min` of a `muskingum` reach) is a notice,
  not an error. Read the notices of a network you wrote by hand.
- A Hydrolog before this decision refuses a document with the new names: producers write them
  only after this version is released.
- The old attributes stay the stored ones, since a result is written from them; they become the
  aliases when Hydrolog writes the new names.
