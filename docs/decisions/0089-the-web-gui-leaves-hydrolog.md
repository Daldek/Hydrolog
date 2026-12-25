# 0089. The web GUI leaves Hydrolog

- Status: accepted
- Date: 2026-12-24
- Builds on: Nogat ECO-120 (Latarnik is the front of a public deployment: the GUIs and their users' data, over the
  tools' servers), DEV-2.6 (a published address stays valid)
- Supersedes: [ADR-0014](0014-web-gui-enters-the-scope.md), [ADR-0016](0016-gui-feedback-and-data-dir.md),
  [ADR-0027](0027-nogats-gui-kit-the-app-menu-and-the-handoff.md),
  [ADR-0034](0034-a-public-gui-regulamin-limit-logs-totals.md),
  [ADR-0035](0035-one-strip-of-the-providers-lines-per-gui-view.md), [ADR-0037](0037-nogats-logs-in-gui-serve.md),
  [ADR-0038](0038-nogats-admin-panel.md), [ADR-0039](0039-the-regulamin-in-the-rail-and-the-welcome-no-footer.md),
  [ADR-0072](0072-the-admin-panel-says-what-each-daily-total-counts.md),
  [ADR-0076](0076-the-charts-are-nogats-kit-chart-module.md) and
  [ADR-0078](0078-the-start-pages-open-graph-tags-from-nogat-gui.md)
- Amends: [ADR-0004](0004-settings-and-config-show.md) (no admin key), [ADR-0015](0015-catalog-additions-for-the-gui.md)
  (no `gui serve`), [ADR-0075](0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md) (no page beside the
  server), [ADR-0077](0077-english-identifiers-in-the-guis-addresses-and-the-public-names.md) (whose addresses they are)
  and [ADR-0081](0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md) (Statystyk's API is not mounted)

## Context

Hydrolog's page moved to Latarnik, which serves the pages of the tools of a deployment, keeps what their users send and
has one admin panel and one regulamin for all of them. Its copy of the page computes through `hydrolog server` and
`statystyk server`. A second page in Hydrolog would be the same code maintained twice.

## Decision

1. **`gui serve`, `hydrolog.gui` and the extra `gui` are removed**, with the page, its guide and its copies of Nogat's
   kit, the routes that served the page only, the reports, the daily totals, the admin panel with its key, and the
   regulamin. There is no deprecated alias: the command served a page for a person, who finds it at its public address.
2. **What a page needs of the catalog stays**: `format_command` and `parse_command`, `NOTICES`, `route schematic`,
   `view attribution`, the ordinates of the unit hydrograph, the typical ranges, and every route of `hydrolog server`.
3. **The formats of the exchange stay Hydrolog's**: `hydrolog-network/1`, `hydrolog-series/1` and their schemas in the
   package; `tests/contract/test_handoff.py` holds the computation of a handed-over payload.
4. **Statystyk stays a dependency** of the hydrological statistics. Hydrolog no longer serves its REST API.

## Consequences

- A person on one computer has the command line, Python, MCP and `hydrolog server`; a page needs a Latarnik.
- A command, an option, a notice code or a result field that the page uses has an outside consumer, whose tests hold its
  use of the catalog.
- The gate has no browser tests and needs no Chromium.
