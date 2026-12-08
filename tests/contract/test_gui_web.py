"""The GUI's static files keep their contracts (GUI plan D9, D10, D16; ADR-0027).

The copies of Nogat's identity and kit and the vendored Preact and htm are
byte-identical to the SHA-256 their manifests record, and every file of ``web/nogat/``
is recorded in one of them; the pages (the app, its guide ``guide/`` and the admin
page ``admin/``, the kit's shell alone) load nothing remote, have no inline script,
style or event handler (CSP ``'self'``, D8) and link only files of ``web/``; the (i)
texts hold no scripts, inline styles, event attributes or remote URLs, and their links
to the guide lead to a part of it; every option and every ``one_of`` group of the
commands the GUI offers, Hydrolog's and Statystyk's analyses (Nogat ECO-108), has a
Polish label, and so does every field of the results of the station commands and of
Statystyk's analyses; every notice code of both programs is worded in Polish.
"""

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from statystyk.tool import TOOL as STATYSTYK

from hydrolog.catalog import NOTICES

WEB = Path(__file__).resolve().parents[2] / "src" / "hydrolog" / "gui" / "web"
NOGAT_COMMIT = "920603bc44fb5096515389a290311506213ccfca"
OG_IMAGE_COMMIT = "843f8dcc5e74eb94e6d00fdfc3363e14ce09438a"
"""The Nogat commit of ``og-image.png``, the merge of ``feat/og-images``."""
GUIS = ("archiwista", "hydrograf", "hydrolog", "obserwator")
"""The GUIs of Nogat's app menu (``GUIS`` of ``nogat-app-menu.js``): each has a mark."""
# XML namespaces are names, not resources the page loads.
NAMESPACE = re.compile(r"https?://www\.w3\.org/(2000/svg|1999/xlink|1998/Math/MathML)")
REMOTE = re.compile(r"(?:https?:)?//[A-Za-z0-9.-]+\.[A-Za-z]{2,}[/\"'\s)]")
PAGES = ["index.html", "guide/index.html", "admin/index.html"]
"""The HTML pages of the GUI: the app, its guide and the admin page."""
OPTION_LABELS = WEB / "src" / "labels" / "options.js"
"""The Polish labels of the generated forms: options, a command's own, ``one_of``."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def js_object(source: str, name: str) -> str:
    """The body of the top-level ``export const <name> = {...};`` of a labels file."""
    found = re.search(
        rf"^export const {name} = \{{\n(.*?)^\}};",
        source,
        flags=re.DOTALL | re.MULTILINE,
    )
    assert found, name
    return found.group(1)


def own_files(*suffixes: str) -> list[Path]:
    """Files of the GUI written for Hydrolog (not the vendored libraries)."""
    return sorted(
        path
        for path in WEB.rglob("*")
        if path.is_file()
        and path.suffix in suffixes
        and "vendor" not in path.relative_to(WEB).parts
    )


def test_nogat_copies_match_their_manifest() -> None:
    manifest = json.loads((WEB / "nogat" / "nogat.json").read_text(encoding="utf-8"))

    assert manifest["commit"] == NOGAT_COMMIT
    assert {name: sha256(WEB / "nogat" / name) for name in manifest["files"]} == {
        name: entry["sha256"] for name, entry in manifest["files"].items()
    }
    assert set(manifest["files"]) >= {
        "tokens.css",
        "marks/nogat.svg",
        *(f"marks/{name}.svg" for name in GUIS),
        "og-image.png",
    }
    # The social preview image (DEV-15.18) is Hydrolog's own, from a later commit.
    image = manifest["files"]["og-image.png"]
    assert image["from"] == "design/social/hydrolog/og-image.png"
    assert image["commit"] == OG_IMAGE_COMMIT


def test_the_kit_matches_its_own_manifest() -> None:
    """The kit's files are Nogat's, byte for byte (DEV-15.6): ``nogat-kit.json``."""
    kit = json.loads((WEB / "nogat" / "nogat-kit.json").read_text(encoding="utf-8"))

    assert {name: sha256(WEB / "nogat" / name) for name in kit["files"]} == kit["files"]


def test_every_file_of_the_nogat_folder_is_a_recorded_copy() -> None:
    folder = WEB / "nogat"
    manifest = json.loads((folder / "nogat.json").read_text(encoding="utf-8"))
    kit = json.loads((folder / "nogat-kit.json").read_text(encoding="utf-8"))
    present = {
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*")
        if path.is_file()
    }

    assert present == {
        "nogat.json",
        "nogat-kit.json",
        *manifest["files"],
        *kit["files"],
    }


def test_tokens_copy_names_its_nogat_commit() -> None:
    header = (WEB / "nogat" / "tokens.css").read_text(encoding="utf-8").splitlines()[0]

    assert NOGAT_COMMIT[:7] in header


def test_vendored_libraries_match_their_manifest() -> None:
    manifest = json.loads((WEB / "vendor" / "vendor.json").read_text(encoding="utf-8"))
    files = {
        name: entry
        for library in manifest["libraries"]
        for name, entry in library["files"].items()
    }

    assert {name: sha256(WEB / "vendor" / name) for name in files} == {
        name: entry["sha256"] for name, entry in files.items()
    }
    assert {library["name"] for library in manifest["libraries"]} == {"preact", "htm"}
    assert all(
        (WEB / "vendor" / lib["license_file"]).is_file()
        for lib in manifest["libraries"]
    )


def test_the_page_loads_nothing_remote() -> None:
    # nogat.json records where the copies came from; the page never reads it. The
    # regulamin's template (nogat-terms.html) links the providers' sites and UODO for a
    # reader to follow; what it loads, its two stylesheets, is local (below). The kit's
    # nogat-sources.js holds the providers' lines and links them (DEV-20.4); it loads
    # nothing. The kit's catalogue of base maps (nogat-basemaps.json) holds their tile
    # addresses for a GUI that draws a map; Hydrolog draws none and never reads it.
    copies = (
        "nogat.json",
        "nogat-terms.html",
        "nogat-sources.js",
        "nogat-basemaps.json",
    )
    found = [
        f"{path.relative_to(WEB)}: {match.group(0)}"
        for path in own_files(".html", ".css", ".js", ".json", ".svg")
        if path.name not in copies
        for match in REMOTE.finditer(
            NAMESPACE.sub("", path.read_text(encoding="utf-8"))
        )
    ]
    readers = [
        path.relative_to(WEB).as_posix()
        for path in own_files(".html", ".js")
        if "nogat-basemaps" in path.read_text(encoding="utf-8")
        and not path.name.startswith("nogat-basemaps")
    ]

    assert found == []
    assert readers == []


def test_the_regulamin_loads_only_its_local_stylesheets() -> None:
    """The template of the regulamin (DEV-15.7) has no script and loads only the two
    stylesheets its fields name, ``tokens.css`` and the kit's ``nogat-terms.css``."""
    page = (WEB / "nogat" / "nogat-terms.html").read_text(encoding="utf-8")

    assert "<script" not in page
    assert "<style" not in page
    assert not re.search(r"\sstyle\s*=", page)
    assert re.findall(r"<(?:link|img|iframe|object|embed)\b[^>]*>", page) == [
        '<link rel="stylesheet" href="{{tokens_href}}">',
        '<link rel="stylesheet" href="{{kit_href}}nogat-terms.css">',
    ]


@pytest.mark.parametrize("name", PAGES)
def test_the_page_has_no_inline_script_style_or_handler(name: str) -> None:
    page = (WEB / name).read_text(encoding="utf-8")
    scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", page, flags=re.DOTALL)

    assert scripts and all(
        "src=" in attrs and not body.strip() for attrs, body in scripts
    )
    assert "<style" not in page
    assert not re.search(r"\sstyle\s*=", page)
    assert not re.search(r"\son[a-z]+\s*=", page)


@pytest.mark.parametrize("name", PAGES)
def test_every_local_file_the_page_links_exists(name: str) -> None:
    page = (WEB / name).read_text(encoding="utf-8")
    linked = re.findall(r'(?:src|href)="([^"#?]+)"', page)
    # A link to a directory is served its index.html (StaticFiles, html=True)
    targets = [(WEB / name).parent.joinpath(link).resolve() for link in linked]
    missing = [
        link
        for link, target in zip(linked, targets, strict=True)
        if not target.is_relative_to(WEB)
        or not (target.is_file() or (target / "index.html").is_file())
    ]

    assert linked and missing == []


def test_the_admin_page_is_the_kit_shell_with_hydrologs_note() -> None:
    """The admin page is Nogat's ``<nogat-admin>`` (DEV-15.13): ``noindex``, the kit's
    script and stylesheet on the tokens, the stored theme, and of the app only
    ``admin.js`` after the kit (what the daily totals count); no app menu, footer or
    regulamin link."""
    page = (WEB / "admin" / "index.html").read_text(encoding="utf-8")
    tags = re.findall(r"<(script|link|meta|nogat-[a-z-]+|footer)\b([^>]*)>", page)
    attributes = [
        (tag, dict(re.findall(r'([a-z-]+)="([^"]*)"', text))) for tag, text in tags
    ]

    assert [a.get("src") for tag, a in attributes if tag == "script"] == [
        "../theme-init.js",
        "../nogat/nogat-admin.js",
        "admin.js",
    ]
    assert [a["href"] for tag, a in attributes if a.get("rel") == "stylesheet"] == [
        "../nogat/tokens.css",
        "../nogat/nogat-admin.css",
    ]
    assert ("meta", {"name": "robots", "content": "noindex"}) in attributes
    assert [
        (tag, a) for tag, a in attributes if tag.startswith(("nogat-", "footer"))
    ] == [
        (
            "nogat-admin",
            {
                "app": "Hydrolog",
                "project": "hydrolog",
                "back": "../",
                "marks": "../nogat/marks/",
            },
        )
    ]
    assert "regulamin" not in page.lower()
    assert sorted(path.name for path in (WEB / "admin").iterdir()) == [
        "admin.js",
        "index.html",
    ]


@pytest.mark.parametrize(
    "pattern",
    [r"<script", r"\sstyle\s*=", r"\son[a-z]+\s*=", r"javascript:", r"https?://"],
)
def test_info_texts_hold_only_trusted_markup(pattern: str) -> None:
    texts = sorted((WEB / "src" / "labels" / "info").glob("*.js"))

    assert [
        path.name
        for path in texts
        if re.search(
            pattern, NAMESPACE.sub("", path.read_text(encoding="utf-8")), re.IGNORECASE
        )
    ] == []


def test_the_info_texts_link_parts_of_the_guide() -> None:
    """The `guide` of an (i) text, its link „Więcej w instrukcji” to the longer
    explanation (Nogat DEV-15.14), is the id of a part of the guide."""
    guide = (WEB / "guide" / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\sid="([^"]+)"', guide))
    linked = [
        (path.name, target)
        for path in sorted((WEB / "src" / "labels" / "info").glob("*.js"))
        for target in re.findall(
            r'^\s+guide: "([^"]+)",$',
            path.read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
    ]

    assert linked
    assert [(name, target) for name, target in linked if target not in ids] == []


def test_the_guides_old_ids_lead_to_its_parts_and_every_link_names_one() -> None:
    """The guide's alias table (``guide.js``, plan 2026-12-02-english-identifiers, E4):
    every old id leads to an id of the page and none is one; every ``href="#…"`` of the
    guide and every link of the app into it (an (i) text's ``guide``, a hint's
    ``anchor``) names an id of the page."""
    guide = (WEB / "guide" / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\sid="([^"]+)"', guide))
    table = re.search(
        r"export const ANCHOR_ALIASES = Object\.freeze\(\{\n(.*?)\n\}\);",
        (WEB / "guide" / "guide.js").read_text(encoding="utf-8"),
        flags=re.DOTALL,
    )
    assert table
    aliases = dict(re.findall(r'^  "?([a-z-]+)"?: "([a-z-]+)",$', table.group(1), re.M))
    hrefs = set(re.findall(r'href="#([^"]+)"', guide))
    linked = {
        target
        for path in sorted((WEB / "src").rglob("*.js"))
        for target in re.findall(
            r'(?:\bguide: |\bEmptyHint\}[^>]*?\banchor=|\{\{ anchor: )"([a-z0-9-]+)"',
            path.read_text(encoding="utf-8"),
        )
    }

    assert len(aliases) == 87  # an alias is never removed
    assert sorted(set(aliases.values()) - ids) == []
    assert sorted(set(aliases) & ids) == []
    assert hrefs and sorted(hrefs - ids) == []
    assert {"example-hydrograph", "example-network", "method-tc-kirpich"} <= linked
    assert sorted(linked - ids) == []


def test_every_notice_code_has_polish_text() -> None:
    """Every code of the NOTICES registries of Hydrolog and of Statystyk, whose analyses
    the page runs, is worded in labels/notices.js (D16)."""
    source = (WEB / "src" / "labels" / "notices.js").read_text(encoding="utf-8")
    worded = set(re.findall(r"^\s{4}([a-z][a-z0-9_]*):", source, flags=re.MULTILINE))

    assert sorted(set(NOTICES) - worded) == []
    assert sorted(set(STATYSTYK.notices) - worded) == []


def test_every_structure_reason_has_polish_text() -> None:
    """Every structure reason of Sieć's editor is worded in labels/network.js (D8)."""
    graph = WEB / "src" / "sections" / "network" / "editor" / "graph.js"
    listed = re.search(
        r"export const REASONS = Object\.freeze\(\[(.*?)\]\);",
        graph.read_text(encoding="utf-8"),
        flags=re.DOTALL,
    )
    labels = (WEB / "src" / "labels" / "network.js").read_text(encoding="utf-8")
    block = re.search(
        r"^  reasons: \{\n(.*?)^  \},", labels, flags=re.DOTALL | re.MULTILINE
    )
    assert listed and block
    reasons = re.findall(r'"([a-z_]+)"', listed.group(1))
    worded = set(
        re.findall(r"^\s{4}([a-z][a-z0-9_]*):", block.group(1), flags=re.MULTILINE)
    )

    assert "cycle" in reasons
    assert sorted(set(reasons) - worded) == []


GUI_LEFT_OUT = frozenset(
    {"gui serve", "config show", "commands guide", "commands batch"}
)
"""Commands „Wszystkie polecenia” leaves out (``api.js`` ``EXCLUDED``), besides those
the server does not serve (no ``rest``) and the views of the group ``view``."""
STATYSTYK_LEFT_OUT = frozenset({"commands", "config", "view"})
"""Statystyk's groups „Wszystkie polecenia” leaves out (``api.js``
``FRAMEWORK_GROUPS``): of Statystyk the GUI offers the analyses only."""


def gui_commands() -> list[tuple[str, Any, dict[str, Any]]]:
    """Return the commands „Wszystkie polecenia” offers: the page's name of each
    (Hydrolog's ``uh nash``, Statystyk's ``statystyk series trend``), its program's
    tool and its catalog entry (commands-1)."""
    from hydrolog.tool import TOOL

    offered: list[tuple[str, Any, dict[str, Any]]] = []
    for tool in (TOOL, STATYSTYK):
        for item in tool.list_commands().to_dict()["commands"]:
            name = item["name"]
            group = name.split(" ")[0]
            if not item.get("rest"):
                continue
            if tool is STATYSTYK and group not in STATYSTYK_LEFT_OUT:
                page = f"statystyk {name}"
            elif tool is TOOL and name not in GUI_LEFT_OUT and group != "view":
                page = name
            else:
                continue
            entry = tool.command_schema(name).to_dict()["commands"][0]
            offered.append((page, tool, entry))
    return offered


def offered_options(entry: dict[str, Any]) -> set[str]:
    """Return the options a form of the GUI offers of a command's catalog entry: no
    path (the server refuses it), no member of a ``one_of`` group holding a path (the
    file's columns) unless it is also in a group without one, a ``*_column`` (a column
    of a file) only in such an offered group, and no ``force`` or ``check`` of the files
    a command writes (a run of the GUI writes none)."""
    options = entry.get("options", [])
    paths = {option["name"] for option in options if option.get("path_role")}
    writes = any(option.get("path_role") == "output" for option in options)
    groups = entry.get("one_of") or []
    kept = {name for group in groups if not paths & set(group) for name in group}
    dropped = {name for group in groups if paths & set(group) for name in group}
    return {
        name
        for name in (option["name"] for option in options)
        if name not in paths
        and not (writes and name in ("force", "check"))
        and (name in kept or (name not in dropped and not name.endswith("_column")))
    }


def test_every_option_and_one_of_group_of_the_gui_has_a_polish_label() -> None:
    """Every option the forms of „Wszystkie polecenia” offer has a Polish label, shared
    (``options``) or the command's own (``commandOptions``), and every ``one_of`` choice
    of two or more offered groups names each of its groups (``oneOf``), so no form shows
    a bare option name (``labels/options.js``)."""
    offered_commands = gui_commands()
    assert len([name for name, _, _ in offered_commands if " series " in name]) == 10

    source = OPTION_LABELS.read_text(encoding="utf-8")
    key = re.compile(r"\b([a-z][a-z0-9_]*):")
    shared = set(
        re.findall(r"^  ([a-z][a-z0-9_]*):", js_object(source, "options"), re.MULTILINE)
    )
    own = {
        command: set(key.findall(body))
        for command, body in re.findall(
            r'^  "([^"]+)": \{(.*?)\},$',
            js_object(source, "commandOptions"),
            flags=re.DOTALL | re.MULTILINE,
        )
    }
    named = {
        command: re.findall(r'"([^"]+)"', groups)
        for command, groups in re.findall(
            r'^  "([^"]+)": \{ title: "[^"]+", groups: \[(.*?)\] \},$',
            js_object(source, "oneOf"),
            flags=re.MULTILINE,
        )
    }
    unlabelled: list[str] = []
    unnamed: list[str] = []
    for name, _, entry in offered_commands:
        labelled = shared | own.get(name, set())
        offered = offered_options(entry)
        unlabelled += [f"{name}: {option}" for option in sorted(offered - labelled)]
        # The names go by the catalog's groups (the form looks them up by index); a
        # choice is shown when two or more of them are offered
        groups = entry.get("one_of") or []
        shown = [group for group in groups if set(group) <= offered]
        if len(shown) >= 2 and len(named.get(name, [])) != len(groups):
            unnamed.append(name)

    assert unlabelled == []
    assert unnamed == []


STATION_COMMANDS = (
    "hydrometrics rating-curve",
    "stats baseflow",
    "stats characteristic",
    "stats low-flow-sequences",
    "stats regime",
    "stats runoff-volume",
    "statystyk series duration-curve",
    "statystyk series frequency",
    "statystyk series harmonics",
    "statystyk series homogeneity",
    "statystyk series joint-frequency",
    "statystyk series mean-vector",
    "statystyk series rose",
    "statystyk series seasonality",
    "statystyk series threshold-events",
    "statystyk series trend",
    "statystyk aggregate daily",
    "statystyk aggregate monthly",
)
"""The commands of the station analyses (plan 2026-11-13) in „Wszystkie polecenia”, by
the page's names, and Statystyk's analyses, which the page offers beside them since
Statystyk took over Hydrolog's general statistics (Nogat ECO-108)."""


def shown_fields(result: dict[str, Any]) -> set[str]:
    """The names the result view (``forms/result-view.js``) labels: scalars, objects of
    scalars and their fields, numeric arrays (lists of years are not shown)."""

    def scalar(value: Any) -> bool:
        if isinstance(value, bool):
            return True
        if isinstance(value, int | float):
            return math.isfinite(value)
        return isinstance(value, str) and len(value) <= 80

    def numbers(value: Any) -> bool:
        return (
            isinstance(value, list)
            and bool(value)
            and all(isinstance(item, int | float) for item in value)
            and not any(isinstance(item, bool) for item in value)
        )

    names: set[str] = set()
    for key, value in result.items():
        if key in ("schema", "files", "targets") or value is None:
            continue
        if scalar(value) or numbers(value):
            names.add(key)
        elif isinstance(value, dict):
            inner = {
                name for name, item in value.items() if scalar(item) or numbers(item)
            }
            names |= inner | ({key} if inner else set())
    return {name for name in names if not re.search(r"(^|_)years$", name)}


@pytest.mark.parametrize("command", STATION_COMMANDS)
def test_every_result_field_of_a_station_command_has_a_polish_label(
    command: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every scalar, object and series the result view shows of a station command's
    example results has a Polish label (``resultFields``, the command's own
    ``commandResultFields`` or ``commandOptions``, or an option's), so no tile or row
    shows a bare field name (``labels/options.js``). Of Statystyk's examples run those
    whose files Hydrolog's ``tests/fixtures`` holds too, and those given inline."""
    from szkarpawa.catalog.document import catalog_document

    from hydrolog.tool import TOOL

    program, _, rest = command.partition(" ")
    tool, called = (STATYSTYK, rest) if program == "statystyk" else (TOOL, command)

    source = OPTION_LABELS.read_text(encoding="utf-8")
    shared = {
        name
        for block in ("options", "resultFields")
        for name in re.findall(
            r"^  ([a-z][a-z0-9_]*):", js_object(source, block), re.MULTILINE
        )
    }
    own = set()
    for block in ("commandOptions", "commandResultFields"):
        for name, body in re.findall(
            r'^  "([^"]+)": \{(.*?)\},$',
            js_object(source, block),
            flags=re.DOTALL | re.MULTILINE,
        ):
            if name == command:
                own |= set(re.findall(r"\b([a-z][a-z0-9_]*):", body))
    (entry,) = [
        item
        for item in catalog_document(tool, tool.commands())["commands"]
        if item["name"] == called
    ]
    declared = entry["options"]
    files = {item["name"] for item in declared if item.get("path_role") == "input"}
    monkeypatch.chdir(WEB.parents[3])  # examples name their inputs from the repository
    fields: set[str] = set()
    for example in entry["examples"]:
        options = tool.parse_command(example["call"]).options
        if not all(Path(options[option]).is_file() for option in files & set(options)):
            continue  # a file of Statystyk's own tests/fixtures
        fields |= shown_fields(tool.run_command(called, options).to_dict()["result"])

    assert fields, command
    assert sorted(fields - shared - own) == []
