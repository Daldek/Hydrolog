"""The start page's social preview tags (Nogat DEV-15.18, ECO-102; ADR-0078).

The package's own page and image: with Hydrolog's address in ``[nogat] gui`` the
server fills ``og:url`` (that address, the page's own path and the request's query)
and ``og:image`` (``nogat/og-image.png`` under it) with its type, size and alt, never
from the request's ``Host`` and never doubling a host's mount prefix; without it they
are left out and the fixed tags stay. The image answers ``image/png`` of 1200 x 630,
and the guide carries no tag.
"""

import struct
from html.parser import HTMLParser

import pytest

pytest.importorskip("starlette")

from starlette.applications import Starlette
from starlette.routing import Mount

from hydrolog.gui import WEB_DIR
from hydrolog.gui._app import PREVIEW_TAGLINE
from tests.integration._client import local_client

ADDRESS = "https://hydrolog.example/"
FIXED_TAGS = {
    "description": PREVIEW_TAGLINE,
    "og:type": "website",
    "og:site_name": "Hydrolog",
    "og:title": "Hydrolog",
    "og:description": PREVIEW_TAGLINE,
    "twitter:card": "summary_large_image",
}
"""The tags of the page itself, whatever the deployment."""
ADDRESS_TAGS = {
    "og:image": f"{ADDRESS}nogat/og-image.png",
    "og:image:type": "image/png",
    "og:image:width": "1200",
    "og:image:height": "630",
    "og:image:alt": f"Hydrolog, Nogat ecosystem: {PREVIEW_TAGLINE}",
}
"""The tags the server adds with Hydrolog's address, but ``og:url``."""


class _Tags(HTMLParser):
    """The ``<meta>`` tags of a page with ``content``, by ``property`` or ``name``."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.found: dict[str, str] = {}
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        key = values.get("property") or values.get("name")
        if tag == "meta" and key and values.get("content") is not None:
            self.found[key] = str(values["content"])


def preview(text: str) -> dict[str, str]:
    """The social preview tags of a page (``description``, ``og:*``, ``twitter:*``)."""
    return {
        key: value
        for key, value in _Tags(text).found.items()
        if key == "description" or key.startswith(("og:", "twitter:"))
    }


@pytest.fixture
def page(web, monkeypatch):
    """Serve the package's own page instead of the tests' small one."""
    from hydrolog.gui import _app

    monkeypatch.setattr(_app, "WEB_DIR", WEB_DIR)


def gui(address=ADDRESS, **others):
    return {"nogat": {"gui": {"hydrolog": address, **others}}}


def test_the_start_page_names_its_address_from_nogat_gui(page, make_app):
    client = local_client(
        make_app(config=gui(obserwator="https://obserwator.example/"))
    )

    # of a host the server answers for too, which is not the page's address
    host = {"host": "obserwator.example"}
    start = client.get("/?station=150160180&tab=flow", headers=host)
    index = client.get("/index.html")
    image = client.get("/nogat/og-image.png")

    assert start.status_code == 200
    assert start.headers["content-type"] == "text/html; charset=utf-8"
    assert start.headers["cache-control"] == "no-cache"
    assert "<!-- og:address -->" not in start.text
    assert f'content="{ADDRESS}?station=150160180&amp;tab=flow"' in start.text
    assert preview(start.text) == {
        **FIXED_TAGS,
        "og:url": f"{ADDRESS}?station=150160180&tab=flow",
        **ADDRESS_TAGS,
    }
    assert preview(index.text) == {
        **FIXED_TAGS,
        "og:url": f"{ADDRESS}index.html",
        **ADDRESS_TAGS,
    }
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert image.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", image.content[16:24]) == (1200, 630)
    assert preview(client.get("/guide/").text) == {}


def test_an_address_without_its_slash_and_with_markup_is_joined_and_escaped(
    page, make_app
):
    client = local_client(make_app(config=gui('https://example.org/a"b')))

    text = client.get("/").text

    assert 'content="https://example.org/a&quot;b/nogat/og-image.png"' in text
    assert preview(text)["og:url"] == 'https://example.org/a"b/'


def test_a_hosts_mount_prefix_does_not_double_in_og_url(page, make_app):
    host = Starlette(routes=[Mount("/m/hydrolog", app=make_app(config=gui()))])

    tags = preview(local_client(host).get("/m/hydrolog/?lang=en").text)

    assert tags["og:url"] == f"{ADDRESS}?lang=en"
    assert tags["og:image"] == f"{ADDRESS}nogat/og-image.png"


@pytest.mark.parametrize(
    "config",
    [
        {"nogat": {"lang": "pl"}},
        {"nogat": {"gui": {"obserwator": "https://obserwator.example/"}}},
        gui("   "),
    ],
    ids=["no-table", "others-only", "blank"],
)
def test_without_its_address_the_page_names_no_url_and_no_image(page, make_app, config):
    start = local_client(make_app(config=config)).get("/?station=1")

    assert start.status_code == 200
    assert "<!-- og:address -->" not in start.text
    assert preview(start.text) == FIXED_TAGS


def test_the_filled_page_is_revalidated_and_a_new_address_is_a_new_page(page, make_app):
    first = local_client(make_app(config=gui()))
    other = local_client(make_app(config=gui("https://other.example/")))

    served = first.get("/")
    again = first.get("/", headers={"if-none-match": f"W/{served.headers['etag']}"})
    moved = other.get("/", headers={"if-none-match": served.headers["etag"]})

    assert again.status_code == 304
    assert again.headers["etag"] == served.headers["etag"]
    assert again.content == b""
    assert moved.status_code == 200
    assert preview(moved.text)["og:url"] == "https://other.example/"
