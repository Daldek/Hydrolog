# Copies of the Nogat standard

Verbatim copies (ERR-3, AGI-4.1, DEV-15.6) of the files below, from the
[Nogat](https://github.com/Daldek/Nogat) repository at commit `7786271` (2026-11-12). The
standard is numbered 1.0 since Nogat `55a191a` (the drafts called 2.0 and 2.1 became 1.0); it
is not tagged yet, so replace the copies by the tag when it is. Nogat's `scripts/ecosystem.py
drift` reports each copy as current, behind or modified.

- `error_registry.json` (Nogat `standards/error_registry.json`, copied again from Nogat
  `1fc158e` of `develop`, 2026-11-30, whose `standard_version` is 1.5; Nogat's release-set
  commit sets the version of the standard it publishes, and the copy follows at the
  candidate; codes, exit codes and HTTP statuses as in the standard 1.4 of `920603b`, which
  widened the meanings of `not_found`, `conflict` and `forbidden` with the reasons of a
  server's jobs and of a provider's credentials): error codes, exit codes and HTTP
  statuses. `src/hydrolog/_errors.py` is generated from it with `uv run scripts/generate_errors.py`.
- `result-1.schema.json`, `error-1.schema.json`, `commands-1.schema.json` (Nogat
  `schemas/agent/`; `commands-1.schema.json` copied again from Nogat `920603b`, with the
  optional `rest`, `long`, `one_of`, `section`, `requires`, `excludes`, `applies_to`,
  `required_when`, `items`, `format` and `i18n` and the groups `server` and `jobs` reserved,
  AGI-6.1): the schemas of the result envelope, the error document and the
  command catalog. `tests/contract/` validates Hydrolog's documents against them.
- `command-list-1.schema.json` (Nogat `schemas/agent/`), `server-1.schema.json` and
  `job-1.schema.json` (Nogat `schemas/exchange/`), copied from Nogat `920603b` (the standard
  1.4; SHA-256 `a2e27b6c…`, `b9a2b2c2…`, `a1d515a7…`): the command list with its `rest`,
  `nogat-server/1` of `GET /api/v1/server` and `nogat-job/1` of the jobs of `hydrolog server`
  (ADR-0075). `server-1.schema.json` copied again from Nogat `18a9f81` of `develop` (the
  standard 1.7, 2026-12-02; SHA-256 `6ff125d7…`), whose examples name the terms `terms.html`.
  `tests/integration/server/test_server.py` validates the server's documents against them.
- `handoff-1.schema.json` (Nogat `schemas/exchange/handoff-1.schema.json` at `b29eada` of Nogat's
  `develop`, whose ECO-065 made `terms_notice` the links to the providers' terms only, RD, RH
  and RK, in its description and examples; `edd559b` had added the optional `attribution` and
  `terms_notice`, the providers' lines of DEV §20, and `8848c26` `node_provenance`, the origin
  of each node of a network; then the recorded result of its first example, 57.9 m³/s at
  400 min and 1 046 737.6 m³, of Hydrolog's Beta hyetograph by exact block integrals
  (ADR-0046) and Kirpich's constant 0.0078 with the exact foot (ADR-0052); SHA-256
  `10de3e18aafe37d413d19bd849730a2bee2b64603eb5d2c01c992f80c662c62f`): the envelope
  `nogat-handoff/1` of data handed between the GUIs of the ecosystem. The GUI writes and reads
  it with the payload `hydrolog-network/1` and the origin of each of its nodes
  (`src/hydrolog/gui/web/src/handoff/`, through Nogat's kit `web/nogat/nogat-handoff.js`).
  `tests/contract/test_gui_handoff.py` validates hand-offs against this copy; the browser
  checks the envelope against its validation keywords (`handoff/envelope.js`, which
  `tests/e2e/test_exports.py` compares with the copy).
- `record-1.schema.json` (Nogat `schemas/log/record-1.schema.json` at `a41d971` of Nogat's
  `develop`, ECO-066; SHA-256
  `cac452bd338054916d7837820053b0a5ed8f5a076a33f95ed0448ded170984d0`): `nogat-log/1`, one record
  of the logs of `hydrolog gui serve` (DEV-12.4 to DEV-12.9), written by Nogat's reference module
  `standards/reference/nogat_logging.py`, which is copied from the same commit, unchanged, to
  `src/hydrolog/gui/nogat_logging.py` (SHA-256
  `66964a5167ab8edd40f5bcae4462bf685bbe2e34456e8bead6722fe8cf0d32b7`).
  `tests/integration/gui/test_serve.py` and `test_public.py` validate the records against this copy.
- `card-1.schema.json` (Nogat `schemas/formula/card-1.schema.json` at `c3423da` of Nogat's
  `develop`, ECO-078, unchanged in Nogat since; SHA-256
  `b4b99807f226843f3c892c2b675694b8b8c297f91394bc41a2add032bd318804`): `nogat-formula-card/1`,
  the card of a Tier A formula (CMP-2.6) that `scripts/generate_formulas.py` writes to
  `formulas/<name>.toml` with Nogat's reference module `standards/reference/nogat_formulas.py`,
  copied, unchanged, to `src/hydrolog/nogat_formulas.py` (CMP-8.1) from Nogat `6920f91` of
  `develop` (2026-11-25, the interval estimators of CMP-6.11 and ECO-091: `assert_coverage`,
  `assert_interval_properties`, `Coverage` and the coverage in `formulas_markdown`; SHA-256
  `f597461285e4b591993de0436fec39dcd7709c9c1d564edf581ab5f6c788755b`; it was copied from
  `c3423da` before). `tests/contract/test_formulas.py` validates the cards against this copy.

Do not edit these files; copy them again when the standard changes.
