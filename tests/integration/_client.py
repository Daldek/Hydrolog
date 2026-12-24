"""A client on the server's own computer, whose name every server answers for, and the
refusals of the layer in front of a server (Tuga's)."""

from typing import Any

from starlette.testclient import TestClient


def local_client(app: Any, **settings: Any) -> TestClient:
    """Return a ``TestClient`` of ``localhost``, not of Starlette's ``testserver``."""
    return TestClient(app, base_url="http://localhost", **settings)


def assert_layer_refuses(response: Any, status: int, code: str, reason: str) -> None:
    """Check the problem document of the server's layer: RFC 9457, no tool's fields."""
    document = response.json()
    assert response.status_code == status, document
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert (document["code"], document["status"]) == (code, status)
    assert document["details"]["reason"] == reason
