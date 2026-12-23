"""Fixtures of the GUI's tests: a page directory, apps and their end.

The page of the package (``src/hydrolog/gui/web``) belongs to the frontend; these
tests serve a small page of their own (with a stylesheet of the kit and an admin
page), so they test the server alone. Clients do not run the lifespan unless a test
says so: the workers start with the first run, as in a host that mounts the app
without running its lifespan, and the fixtures stop them and write a public GUI's
totals (:func:`close`).

Starlette is imported inside the fixtures: without the ``gui`` extra the test modules
skip themselves (``pytest.importorskip``).
"""

import os
from unittest import mock

import pytest

PAGE = "<!doctype html><title>Hydrolog</title><script type=module src=src/main.js>"
MAIN_JS = 'import "./app.js";\n'
ADMIN = "<!doctype html><title>Zgłoszenia</title>"
TOKENS = ":root { --nogat-space: 4px; }\n"


def close(app):
    """End an app that ran no lifespan: its workers, then its day's totals."""
    app.state.server.close()
    app.state.gui.close()


@pytest.fixture(scope="package")
def web(tmp_path_factory):
    """Serve a small page of the tests instead of the package's ``web/``."""
    from hydrolog.gui import _app

    directory = tmp_path_factory.mktemp("web")
    (directory / "index.html").write_text(PAGE, encoding="utf-8")
    (directory / "src").mkdir()
    (directory / "src" / "main.js").write_text(MAIN_JS, encoding="utf-8")
    (directory / "admin").mkdir()
    (directory / "admin" / "index.html").write_text(ADMIN, encoding="utf-8")
    (directory / "nogat").mkdir()
    (directory / "nogat" / "tokens.css").write_text(TOKENS, encoding="utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_app, "WEB_DIR", directory)
        yield directory


@pytest.fixture(scope="package")
def app(web, tmp_path_factory):
    """Yield one app (two workers) for the tests of the package; reports go to a
    data directory of the tests.

    Built before any test's own isolation (``tests/conftest.py``), so it reads no
    setting or key file of the developer's machine: a ``nogat.toml`` with
    ``[nogat.operator]`` would make it public, with its request limit."""
    from hydrolog.gui import create_app

    data_dir = tmp_path_factory.mktemp("data")
    settings = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("HYDROLOG_", "NOGAT_"))
    }
    settings["NOGAT_CONFIG"] = str(data_dir / "absent.toml")
    settings |= dict.fromkeys(("XDG_CONFIG_HOME", "LOCALAPPDATA"), str(data_dir))
    with mock.patch.dict(os.environ, settings, clear=True):
        created = create_app(data_dir=data_dir)
    yield created
    close(created)


@pytest.fixture
def client(app):
    """Return a client of the package's app."""
    from tests.integration._client import local_client

    return local_client(app)


@pytest.fixture
def make_app(web, tmp_path):
    """Yield ``make_app(**options)``: apps of ``create_app`` with one worker and their
    data in ``tmp_path / "data"`` unless the options say otherwise, closed at the
    end."""
    from hydrolog.gui import create_app

    made = []

    def make(**options):
        options.setdefault("workers", 1)
        options.setdefault("data_dir", tmp_path / "data")
        created = create_app(**options)
        made.append(created)
        return created

    yield make
    for created in made:
        close(created)
