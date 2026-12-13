# Hydrolog: watershed hydrology calculations for engineers, researchers and AI agents

Hydrolog computes design rainfall and runoff hydrographs, flow routing, watershed properties and hydrological flow statistics. Engineers and researchers can use its Python library, command line or Polish web GUI; agents can use its MCP server. Calculations work offline except `precip pmaxtp`, which fetches IMGW-PIB rainfall depths through Obserwator.

## Install

1. Install Python 3.12 or newer, Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). Hydrolog is not on PyPI; install release **v0.14.2** from its Git tag.
2. Install the CLI and web GUI (the `gui` extra adds Starlette, uvicorn and Obserwator):

   ```sh
   uv tool install "hydrolog[gui] @ git+https://github.com/Daldek/Hydrolog.git@v0.14.2"
   ```

3. Check the installed version:

   ```sh
   hydrolog --version
   ```

4. To use the GUI, run `hydrolog gui serve` and open <http://127.0.0.1:8070/> if your browser does not open automatically. Ctrl+C stops it. The GUI has no sign-in; keep its default localhost address unless you protect it behind a proxy.

For the CLI without the GUI, install `uv tool install "git+https://github.com/Daldek/Hydrolog.git@v0.14.2"`. To add the Python library to a uv project, run `uv add "hydrolog @ git+https://github.com/Daldek/Hydrolog.git@v0.14.2"`. Optional extras and MCP client setup are in the [usage guide](docs/USAGE.md#installation-details).

## First use

Explore the catalog, inspect the options of one command, then calculate a time of concentration and a design runoff hydrograph:

```sh
hydrolog commands list --lang en
hydrolog commands schema --command "tc kirpich"
hydrolog tc kirpich --length-km 8.2 --slope-m-per-m 0.023 --json
hydrolog hydrograph generate --area-km2 45.3 --cn 72 --tc-min 86 --hyetograph-type beta --total-mm 38.5 --duration-min 60 --json
```

In the GUI, choose **Hydrogram zlewni** to enter a watershed and rainfall, or **Kalkulatory** for a single calculation. `--json` returns an envelope with the result and any warnings; without it the CLI prints a Polish summary.

## More

- [Usage guide](docs/USAGE.md): tasks, command catalog, Python, MCP, REST and the web GUI.
- [In-app guide](src/hydrolog/gui/web/guide/index.html) (Polish) and [hydrology handbook](docs/podrecznik/README.md) (Polish).
- [Changelog](docs/CHANGELOG.md): changes and migration notes, including aliases moved to Statystyk and Meteorolog in 0.14.0.
- [MIT licence](LICENSE). Author: Piotr de Bever. Part of the [Nogat](https://github.com/Daldek/Nogat) ecosystem (standard 1.9).
