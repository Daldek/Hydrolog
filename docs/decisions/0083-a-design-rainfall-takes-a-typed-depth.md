# 0083. A design rainfall takes a typed depth

- Status: accepted
- Date: 2026-12-23
- Supersedes: [ADR-0018](0018-pmaxtp-through-obserwator.md) (`precip pmaxtp` and the PMAXTP source of the GUI)
- Amends: [ADR-0005](0005-error-registry.md) (`ERROR_CODES` loses `source_unavailable`),
  [ADR-0014](0014-web-gui-enters-the-scope.md) (Hydrogram zlewni and Sieć take a typed depth or curve),
  [ADR-0028](0028-the-providers-lines-in-every-product.md) (PMAXTP is no longer a provider Hydrolog knows the lines
  of), [ADR-0042](0042-the-euler-type-ii-storm-from-a-depth-duration-curve.md) (the curve is given, not fetched),
  [ADR-0067](0067-the-precipitation-formulas-by-specs.md) (the Tier B row `pmaxtp_depth` is removed) and
  [ADR-0075](0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md) (no command uses the network, so no
  cache of a day)

## Context

`precip pmaxtp` fetched the PMAXTP depth of IMGW-PIB through Obserwator, and the GUI ran it under the source PMAXTP.
It computed nothing: Obserwator's `pmaxtp fetch` gives the same table with every duration and probability, the
confidence bounds and the errors. For that one lookup a computation tool depended on a data tool, needed the network,
had an error code, a cache and a live test of its own, and bound its installs to Obserwator's releases.

## Decision

1. `precip pmaxtp` is removed with its operation, result schema, REST route, MCP tool, the notice
   `pmaxtp_attribution`, the error code `source_unavailable`, the Tier B formula `pmaxtp_depth` and the extra
   `pmaxtp`. Hydrolog no longer depends on Obserwator and makes no network request. There is no alias: a replacement
   inside Hydrolog would keep the dependency.
2. A design rainfall takes a depth the user gives: `total_mm`, or for an Euler type II storm the depth-duration curve
   (`depth_duration_mm`, `depth_duration_file`). `obserwator pmaxtp fetch` supplies both for a point in Poland.
3. In the GUI step 2 offers a design hyetograph or a series (Sieć also „Brak” and „Jak w sieci”). Euler type II, which
   was reachable only under PMAXTP, gets a field for its curve: a row per duration with the duration [min] and the
   depth [mm], typed or pasted. Its total is the curve's depth at the duration.
4. A hand-off or a network document whose rainfall came from PMAXTP opens as a design hyetograph of its depth, duration
   and curve. Its origin and its providers' lines travel on while the rainfall is unchanged. Inputs the browser kept
   under PMAXTP open as a design hyetograph whose depth is to be typed.
5. The lines of the depth's source are the user's to give (`--attribution`, the file, the hand-off). Hydrolog carries
   them verbatim and no longer completes PMAXTP's lines from one of them.

## Consequences

- Breaking for callers of `precip pmaxtp`; the [CHANGELOG](../CHANGELOG.md) maps each removed name to its
  replacement. A call of it is an unknown command (`not_found`).
- Every command and the whole GUI work offline, and the same input always gives the same result.
- The user is responsible for the depth belonging to the point, probability and duration they mean; a depth
  typed in the GUI has the origin „user” in a hand-off.
- Nogat DEV §20 still binds a product made with PMAXTP depths: whoever passes the depth passes its lines.

## Alternatives considered

- **Keep the command as a thin call of Obserwator:** the dependency, the network and the extra stay for a lookup that
  Obserwator already offers.
- **Leave Euler type II out of the GUI:** the shape was available there, and its curve can be given as text.
- **Keep PMAXTP's lines in Hydrolog's attribution:** they would describe a source Hydrolog neither reads nor fetches.
