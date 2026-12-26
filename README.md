# Hydrolog: watershed hydrology calculations for engineers, researchers and AI agents

## What it is

Hydrolog computes design rainfall, effective rainfall, unit and runoff hydrographs, flood routing through reaches, reservoirs and river networks, time of concentration, curve numbers, watershed morphometry and characteristic flows. Engineers and researchers use its Python library or command line; AI agents use its MCP server, and other programs its REST API. Calculations work offline: Hydrolog downloads nothing.

## Installation

Prerequisites: Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```sh
uv tool install "git+https://github.com/Daldek/Hydrolog.git@v0.18.1"
```

Check: `hydrolog --version`.

## First use

List the commands, inspect one, then calculate a time of concentration and a design runoff hydrograph:

```bash
hydrolog commands list --lang en
hydrolog commands schema --command "tc kirpich"
hydrolog tc kirpich --length-km 8.2 --slope-m-per-m 0.023 --json
hydrolog hydrograph generate --area-km2 45.3 --cn 72 --tc-min 86 --hyetograph-type beta --total-mm 38.5 --duration-min 60 --json
```

Hydrolog has no web page of its own: its page, in Polish, is served by Latarnik, the front of a deployment of the Nogat tools ([where the page is](https://github.com/Daldek/Hydrolog/blob/main/docs/USAGE.md#8-the-web-page)).

## More

- [Usage guide](https://github.com/Daldek/Hydrolog/blob/main/docs/USAGE.md): tasks, command catalog, Python, MCP and REST.
- [Handbook of applied hydrology](https://github.com/Daldek/Hydrolog/blob/main/docs/podrecznik/README.md) (Polish, CC BY 4.0): the methods, formulas and commands of Hydrolog, Statystyk and Meteorolog.
- [Changelog](https://github.com/Daldek/Hydrolog/blob/main/docs/CHANGELOG.md).
- [Licence](https://github.com/Daldek/Hydrolog/blob/main/LICENSE).

MIT licence · Author: Piotr de Bever
