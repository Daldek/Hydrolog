"""A client on the server's own computer, whose name every server answers for."""

from typing import Any

from starlette.testclient import TestClient


def local_client(app: Any, **settings: Any) -> TestClient:
    """Return a ``TestClient`` of ``localhost``, not of Starlette's ``testserver``."""
    return TestClient(app, base_url="http://localhost", **settings)
