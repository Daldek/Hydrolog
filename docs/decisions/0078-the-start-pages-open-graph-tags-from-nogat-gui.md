# 0078. The start page's Open Graph tags, its address from `[nogat] gui`

- Status: accepted
- Date: 2026-12-02
- Amends: [ADR-0027](0027-nogats-gui-kit-the-app-menu-and-the-handoff.md) (the copy of Nogat's files holds the social
  preview image) and [ADR-0075](0075-hydrolog-server-rest-from-the-catalog-jobs-and-nogat-server.md) (the start page
  is a route of the page, not a file of `StaticFiles`)
- Builds on: Nogat plan `2026-12-02-social-preview-images`, step H1s (approved by the author on 2026-12-02: „Sztos.
  Jest super.”, with the answers to its open questions 1 to 5), its decisions S3 to S5; Nogat DEV-15.18 and ECO-102
  (standard 1.7), DEV-15.4 and DEV-18.1 (`[nogat] gui`), DEV-15.6 (copies of Nogat's files)

## Context

The GUI's start page held its title, its favicon and its stylesheets only: no description and no Open Graph tag, so
a link to `hydrolog-test.debever.pl` on LinkedIn showed a bare address. LinkedIn needs `og:title`, `og:description`,
`og:image` and `og:url`, the image absolute and readable without a login. `StaticFiles(html=True)` served
`index.html` as it is, and an absolute address cannot be in the file: each deployment has its own. The GUI already
knows its public address, its entry `hydrolog` of `[nogat] gui`, from which it fills the regulamin's `service_url`.

## Decision

1. **The image.** Nogat's `design/social/hydrolog/og-image.png` (1200 × 630) of `develop` `843f8dc` is copied byte
   for byte to `web/nogat/og-image.png` and listed in `web/nogat/nogat.json` with `from`, its own `commit` and
   `sha256`. The record's top `commit` stays `920603b`, the one the copy of `tokens.css` names.
2. **The page.** `index.html` carries after its `<title>` a `description` and `og:description` (the image's English
   tagline, `PREVIEW_TAGLINE` of `hydrolog.gui._app`: „Hydrologic calculations: tc, SCS-CN, hydrographs, routing”),
   `og:type` `website`, `og:site_name` and `og:title` „Hydrolog”, `twitter:card` `summary_large_image`, and the line
   `<!-- og:address -->`. The raw file is a valid page with that line as a plain comment.
3. **The server fills the address.** `build_app` reads `index.html` once and answers `GET /` and `GET index.html`
   (and their `HEAD`) from memory, routes before the `StaticFiles` mount at `/`. At each request it reads
   `[nogat] gui` as `api/terms` does (`gui_addresses`, the app's `config` or the file) and replaces the line with
   `preview_tags`: with Hydrolog's entry, `og:url` (the entry, a `/` added if it has none, joined with the page's own
   path below it, `""` or `index.html`, and `?` with the request's query when there is one), `og:image` (the entry
   joined with `nogat/og-image.png`), `og:image:type` `image/png`, `og:image:width` `1200`, `og:image:height` `630`
   and `og:image:alt` „Hydrolog, Nogat ecosystem: <tagline>”, each value HTML-escaped; without the entry, nothing.
   The page's own path, not the request's, keeps a host's mount prefix from doubling, and the request's `Host` is
   never used.
4. **The answer stays the page's.** `text/html; charset=utf-8`, the security headers and `Cache-Control: no-cache`
   of every file, and an `ETag` of the filled page, so a browser revalidates it (`304`) as it did the file and a
   changed address is a new page; it still counts as a page view of a public GUI. The guide and the regulamin carry
   no tag.

## Consequences

- With `[nogat] gui` naming Hydrolog (as on hydrolog-test), a link to the page shows Hydrolog's card; a deployment
  without its entry serves the fixed tags only, which name no address.
- A change of `index.html` needs a restart of the server, as a change of the regulamin does; a changed address does
  not.
- The start page no longer answers `If-Modified-Since` (no `Last-Modified`): the `ETag` covers the address too.
- `tests/integration/gui/test_preview.py` checks the tags with and without the entry, the mount prefix, the escaping,
  the revalidation and the image; `tests/contract/test_gui_web.py` checks the copy against `nogat.json`.

## Rejected

- The request's `Host` for the address: a local `gui serve` answers `127.0.0.1`, and a header the client sends is no
  address to publish (the plan's S4).
- The address in `index.html`: wrong for any other deployment.
- Filling the page in the browser: a crawler runs no script.
