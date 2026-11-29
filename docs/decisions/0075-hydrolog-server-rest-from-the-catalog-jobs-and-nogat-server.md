# 0075. `hydrolog server`: REST from the catalog, jobs and `nogat-server/1`

- Status: accepted
- Date: 2026-11-29
- Builds on: Nogat plan `docs/plans/2026-11-24-latarnik.md`, step H1 (approved by the author on 2026-11-24, „Latarnik:
  wszystko ok”), Nogat ECO-094, ECO-095, AGI §6 (AGI-6.1 to AGI-6.10) of standard 1.4, `schemas/exchange/server-1` and
  `job-1`; Kartograf's ADR-063 (`kartograf server`) and Hydrograf's ADR-091 (`/api/v1` with jobs) as the models
- Amends: [ADR-0014](0014-web-gui-enters-the-scope.md) and the deviation „AGI section 6” of `CLAUDE.md` (Hydrolog had
  no `/api/v1`); [ADR-0037](0037-nogats-logs-in-gui-serve.md) (Nogat's `nogat_logging.py` moves, unchanged, to
  `hydrolog/server/`)

## Context

The author decided on 2026-11-24 that Hydrolog gets its own server (the Latarnik plan's decision 2): every tool's
server answers one API, so Latarnik, Obserwator's analyses on request (G3) and the GUIs (G1, G4) reach Hydrolog the
same way. Until now Hydrolog had a CLI, MCP and Python, and its GUI computed behind a private API of its own
(`POST api/run/{group}/{verb}`, uploads into per-session work directories); `CLAUDE.md` recorded „no `/api/v1`, no
OpenAPI” as a deviation from AGI §6.

## Decision

1. **`hydrolog server`** (extra `server`: Starlette, uvicorn and Obserwator for `precip pmaxtp`), outside the catalog
   like `hydrolog mcp`, since AGI-6.1 reserves the groups `server` and `jobs`: `--host` (`127.0.0.1`), `--port`
   (8070, the port of Hydrolog's one process, its API and its GUI). The package `hydrolog.server` holds the routes,
   the problem documents, the jobs, the provider's cache, OpenAPI and `nogat-server/1`, and the warm worker processes,
   uvicorn with Nogat's logs and `nogat_logging.py`, which move there from `hydrolog.gui` unchanged.
2. **The routes are the catalog's** (AGI-6.1): `Command.rest` gives `{method, path, key}` or `null`, in
   `hydrolog-commands/1` (with `long`) and in every entry of `commands list` (with `check`, AGI-6.7; `effects`, which a
   list MAY carry, stays in `commands schema`, so the whole list keeps within the page of DOC-1.7).
   `GET` when every option the server takes is a scalar (number, whole number, text, choice, switch), `POST` with a
   JSON object otherwise; both read-only. Not served (`rest: null`, the path answers `403 forbidden`, reason
   `not_served`): `gui serve` (it starts a server) and `soil hsg`, `soil hsg-stats` (their inputs are rasters, which
   have no inline form).
3. **The server takes no path and writes no file** (AGI-6.1, AGI-6.8): an option with a `path_role` is `403
   forbidden`, reason `local_option`, whose `details.inline` names the alternatives that give the data inline. The
   inline forms the catalog lacked are added: `calls` of `commands batch` (its `input_file` and `output` become
   optional; without `output` the results are in `results`), `markdown` of `report generate` (its `output` becomes
   optional) and `half_years` of the five commands with `half_year_file`. Hydrolog's ten writing commands are
   therefore read-only on the server, and `rest.key` is false for them.
4. **Access and caching from the catalog** (AGI-6.8): `rest.key` is true for `commands batch` (heavy, kept for the
   operator) and `config show` (the server's settings); a run of such a command needs `X-API-Key` equal to
   `HYDROLOG_API_KEY` (or the text of `HYDROLOG_API_KEY_FILE`), compared in constant time and read on every request,
   else `401 unauthorized` (`api_key_missing`, `api_key_invalid`, `api_key_not_configured`). A `GET` answer of a
   read-only command that uses no network is `Cache-Control: public, max-age=3600` with an `ETag` (`304` to
   `If-None-Match`); `precip pmaxtp` answers from the server's cache of a day per normalized options (at most 4096,
   one provider request per key even for concurrent clients), `public` for the cache's remaining life; every other
   answer is `no-store`.
5. **Envelopes and problems** (AGI-6.3, AGI-6.4): the answer is `hydrolog-result/1` as `--json` prints it; an error
   is `application/problem+json` that is also `hydrolog-error/1` (`type` the registry's entry, `title` in the
   language of `Accept-Language`, `status`, `detail`, `instance`, `code`, `message`, `hint`, `details`,
   `exit_code`, `command`, and `errors[]` with a JSON Pointer `/query/<option>` or `/body/<option>`). Only the titles
   are translated, as in the CLI's error documents: Hydrolog's messages are English.
6. **`GET /api/v1/server`** answers `nogat-server/1` (AGI-6.7): `tool` `hydrolog`, the version, `api` `{"1":
   "/api/v1"}`, `capabilities` in Hydrolog's own words (each served command group, then `jobs`), PMAXTP's lines (the
   only data Hydrolog fetches itself) and, with the GUI, its address and regulamin. **OpenAPI 3.1** at
   `/api/v1/openapi.json` (AGI-6.2), from the catalog, `servers` the relative `../v1`, `operationId` the catalog's.
7. **Jobs, `nogat-job/1`** (AGI-6.10): a `long` command (`commands batch`, `route network`) is also served as a job
   (S6: „served as a job too”), its synchronous route kept within the request's limit. `POST /api/v1/jobs` with
   `{"command", "options"}` checks access and options as the route would and answers `202`, `Location: jobs/<id>`
   (relative) and the job; `GET jobs/<id>`, `GET jobs/<id>/result` (`409 conflict`, `job_running`, before it ends;
   `job_interrupted` for a job a stop ended) and `POST jobs/<id>/cancel` (`202`). A command that is not long is
   `400 validation_error`, `not_a_job`. Ids of 128 random bits; an ended job is kept an hour, then `404 not_found`,
   `job_expired` (an id never given: `no_job`); options and results in memory only (ECO-059); each client address
   has at most two active jobs (`429 rate_limited`, `job_limit`, `Retry-After: 10`). The jobs run on worker processes
   of their own (one by default, 600 s each), so a long job never holds the two workers and 30 s of the requests. With
   a state directory the ids and times of the active jobs are written to `<state_dir>/hydrolog/jobs.json`, so the next
   start keeps them `interrupted`. `commands batch` reports its progress (`hydrolog._progress`), which the job's
   `progress` shows. A cancelled job's result is the `cancelled` envelope with the new notice `job_cancelled`.
8. **The client's address** (AGI-6.9): the right-most address of `X-Forwarded-For` that is no trusted proxy, and the
   scheme from `X-Forwarded-Proto`, believed only from `FORWARDED_ALLOW_IPS` (`127.0.0.1` by default), applied by the
   app itself (uvicorn's `ProxyHeadersMiddleware`), so the tests see what a deployment does.

## Consequences

- Hydrolog meets AGI-6.1 to AGI-6.10; the deviation „AGI section 6” of `CLAUDE.md` is gone. Nogat's registry can give
  Hydrolog's `interfaces.rest` (N2).
- `commands list` grows by `check` and `rest` per entry (additive, AGI-4.1); `hydrolog-commands/1` by
  `rest` and `long`. `config show` lists the two new credential variables.
- `commands batch` and `report generate` no longer require `output`, and `commands batch` no longer requires
  `input_file`: a call that gave them is unchanged (additive). Their result schemas gain `results` and `markdown`
  (`output_path` may be null).
- The server's tests run the real workers: every command's route against the catalog, OpenAPI against OpenAPI 3.1,
  `nogat-server/1`, `command-list-1` and `nogat-job/1` against Nogat's schemas (copied into `schemas/nogat/`), CLI =
  Python = REST for a command of each group, and a cancelled, an expired and a long job.
- Not in this decision: the GUI as a client of the server and the end of its private API (the plan's G4), and the
  end of the entry point `nogat.gui` (G8); they follow on this server.

## Amendment (2026-11-29): the entry point `nogat.gui` removed (G8)

The entry point group `nogat.gui` (`hydrolog = "hydrolog.gui:gui_module"`), `gui_module()`, `GuiModule` and
`hydrolog.gui.SECTIONS` are removed, the Latarnik plan's G8 (Nogat ECO-095: stage 2's hosting of the GUIs in one
process is retired, Latarnik reaches each tool's own server over HTTP). This ends [ADR-0014](0014-web-gui-enters-the-scope.md)'s
„Hosting by the entry point group `nogat.gui` (D4)”; an application may still mount the app of
`hydrolog.gui.create_app` at a prefix of its origin, and `?nogat=1` stays for frames, a later level of Latarnik.
