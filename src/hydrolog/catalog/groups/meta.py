"""Group ``commands``: the catalog describing itself.

``commands list`` gives the names and summaries of all commands, ``commands schema``
the ``hydrolog-commands/1`` description of one command or a page of the whole
catalog, and ``commands guide`` the guide for AI agents generated from the catalog
(:mod:`hydrolog.agent_guide`; with ``output`` it also writes the file, which is how
the repository ``AGENTS.md`` and ``llms.txt`` are made). ``commands batch`` runs
catalog calls, of a JSON Lines file or given inline, in one process (plan 2026-11-13,
D10).
"""

from __future__ import annotations

from hydrolog.catalog.groups._output import CHECK, FORCE
from hydrolog.catalog.spec import Command, Option

_LIMIT = "Number of commands on one page."
_CURSOR = (
    "The `page.next_cursor` of the previous page, unchanged; omitted for the first "
    "page."
)
_BATCH_FILE = "tests/fixtures/station_batch.jsonl"

COMMANDS: tuple[Command, ...] = (
    Command(
        name="commands batch",
        operation_id="hydrolog_commands_batch",
        long=True,
        rest_key=True,
        summary=("Run catalog calls (a JSON Lines file or inline) in one process."),
        summary_pl=(
            "Uruchom wywołania katalogu (plik JSON Lines albo podane wprost) w jednym "
            "procesie."
        ),
        description=(
            'Runs each call, {"command": ..., "options": {...}}, of `input_file` or '
            "`calls` in one process; result i is the envelope of call i or its error "
            "document, as `--json` prints them: line i of `output`, or item i of "
            "`results` without `output`. A failed call does not stop the rest."
        ),
        description_pl=(
            'Uruchamia każde wywołanie, {"command": ..., "options": {...}}, z '
            "`input_file` albo `calls` w jednym procesie; wynik i to koperta "
            "wywołania i albo dokument jego błędu, tak jak drukuje je `--json`: "
            "wiersz i `output` albo, bez `output`, element i `results`. Nieudane "
            "wywołanie nie zatrzymuje pozostałych."
        ),
        function="hydrolog.operations.commands_batch",
        options=(
            Option(
                name="input_file",
                type="path",
                description=(
                    'The calls: a UTF-8 JSON Lines file, one {"command": "<name or '
                    'operation_id>", "options": {...}} per line, no blank lines. '
                    "Relative paths in the options are taken from its directory."
                ),
                description_pl=(
                    'Wywołania: plik JSON Lines w UTF-8, jedno {"command": "<nazwa '
                    'albo operation_id>", "options": {...}} w wierszu, bez pustych '
                    "wierszy. Ścieżki względne w opcjach liczą się od jego katalogu."
                ),
                path_role="input",
            ),
            Option(
                name="calls",
                type="object_list",
                description=(
                    "The calls inline instead of `input_file`: a list of what its "
                    'lines hold, {"command": "<name or operation_id>", "options": '
                    "{...}}. Relative paths in the options are taken from the "
                    "working directory."
                ),
                description_pl=(
                    "Wywołania podane wprost zamiast `input_file`: lista tego, co "
                    'zawierają jego wiersze, {"command": "<nazwa albo operation_id>", '
                    '"options": {...}}. Ścieżki względne w opcjach liczą się od '
                    "katalogu roboczego."
                ),
            ),
            Option(
                name="output",
                type="path",
                description=(
                    "JSON Lines file of the results, line i for call i, written when "
                    "the last call is done; missing directories are created. An "
                    "existing file is replaced only with `force`. Without it nothing "
                    "is written and the result carries `results`."
                ),
                description_pl=(
                    "Plik JSON Lines z wynikami, wiersz i dla wywołania i, zapisywany "
                    "po ostatnim wywołaniu; brakujące katalogi są tworzone. Istniejący "
                    "plik jest zastępowany tylko z `force`. Bez niego nic nie jest "
                    "zapisywane, a wynik zawiera `results`."
                ),
                path_role="output",
            ),
            FORCE,
            CHECK,
        ),
        one_of=(("input_file",), ("calls",)),
        examples=(
            {"input_file": _BATCH_FILE, "output": "results.jsonl"},
            {
                "calls": [
                    {
                        "command": "tc kirpich",
                        "options": {"length_km": 1.0, "slope_m_per_m": 0.05},
                    },
                    {
                        "command": "hydrolog_scs_effective",
                        "options": {"precipitation_mm": 50.0, "cn": 75},
                    },
                ]
            },
        ),
        result_schema="hydrolog-commands-batch/1",
        cardinality="bounded",
        rules=(
            "Read `status`: `partial` or `failed` lists the failed calls in `items`.",
            "Paths of a line are relative to `input_file`; the path policy applies.",
            "A call that writes a file or goes online is refused (`not_in_batch`).",
            "Run with `check` before writing a file.",
        ),
        rules_pl=(
            "Czytaj `status`: `partial` albo `failed` wskazuje nieudane wywołania w "
            "`items`.",
            "Ścieżki wiersza są względne do `input_file`; obowiązuje polityka ścieżek.",
            "Wywołanie, które zapisuje plik albo korzysta z sieci, jest odrzucane "
            "(`not_in_batch`).",
            "Przed zapisem pliku uruchom z `check`.",
        ),
        errors=(
            "validation_error",
            "not_found",
            "data_error",
            "forbidden",
            "io_error",
            "conflict",
        ),
        example_results=(
            {"n_calls": 4, "n_ok": 4, "n_failed": 0, "failed": []},
            {
                "n_calls": 2,
                "n_ok": 2,
                "n_failed": 0,
                "failed": [],
                "results": [
                    {"status": "ok", "result": {"tc_min": 12.5979}},
                    {"status": "ok", "result": {"total_effective_mm": 9.28713}},
                ],
            },
        ),
    ),
    Command(
        name="commands list",
        operation_id="hydrolog_commands_list",
        summary="List the catalog commands: name, operation id and summary.",
        summary_pl="Wylistuj komendy katalogu: nazwa, operation_id i opis.",
        description=(
            "Lists every Hydrolog command with name, `operation_id`, summary, MCP "
            "families and whether it is read-only. Use it first to find a command; "
            "use `commands schema` for the options of one command and "
            "`commands guide` for the whole guide."
        ),
        description_pl=(
            "Wylicza komendy Hydrologa: nazwę, `operation_id`, opis, rodziny narzędzi "
            "MCP i informację, czy komenda tylko czyta. Użyj jej najpierw, by znaleźć "
            "komendę; opcje jednej komendy daje `commands schema`, cały przewodnik "
            "`commands guide`."
        ),
        function="hydrolog.operations.commands_list",
        options=(
            Option(
                name="limit",
                type="integer",
                description=_LIMIT,
                description_pl="Liczba komend na jednej stronie.",
                default=100,
                minimum=1,
                maximum=500,
            ),
            Option(
                name="cursor",
                type="string",
                description=_CURSOR,
                description_pl=(
                    "`page.next_cursor` poprzedniej strony, bez zmian; pominięty dla "
                    "pierwszej strony."
                ),
            ),
        ),
        examples=({}, {"limit": 5}),
        result_schema="hydrolog-command-list/1",
        cardinality="bounded",
        rules=(
            "Call it first to pick a command.",
            "Then call `commands schema` with `command` for its options.",
            "Follow `page.next_cursor` while `page.truncated` is true.",
        ),
        rules_pl=(
            "Wywołaj ją najpierw, by wybrać komendę.",
            "Potem wywołaj `commands schema` z `command`, by poznać opcje.",
            "Idź za `page.next_cursor`, dopóki `page.truncated` jest prawdą.",
        ),
        errors=("validation_error",),
        core=True,
        example_results=({"tool": "hydrolog"}, {"tool": "hydrolog"}),
    ),
    Command(
        name="commands schema",
        operation_id="hydrolog_commands_schema",
        summary="Return options, result and rules of one command or a catalog page.",
        summary_pl="Zwróć opcje, wynik i zasady jednej komendy albo strony katalogu.",
        description=(
            "Returns the `hydrolog-commands/1` document: options with types, units, "
            "bounds and enum meanings, result schema, effects, rules, examples and "
            "errors. Give `command` for one command, with the typical ranges it "
            "checks and their sources (`typical_ranges`); without it the catalog is "
            "paged (`limit`, `cursor`). Not for choosing a command: use `commands "
            "list`."
        ),
        description_pl=(
            "Zwraca dokument `hydrolog-commands/1`: opcje z typami, jednostkami, "
            "zakresami i znaczeniami wartości, schemat wyniku, skutki, zasady, "
            "przykłady i błędy. Z `command` dotyczy jednej komendy i podaje "
            "sprawdzane przez nią zakresy typowe ze źródłami (`typical_ranges`); bez "
            "niego katalog jest podzielony na strony (`limit`, `cursor`). Do wyboru "
            "komendy służy `commands list`."
        ),
        function="hydrolog.operations.commands_schema",
        options=(
            Option(
                name="command",
                type="string",
                description=(
                    "Command name (`tc kirpich`) or its operation_id "
                    "(`hydrolog_tc_kirpich`); omitted: a page of the whole catalog."
                ),
                description_pl=(
                    "Nazwa komendy (`tc kirpich`) albo jej operation_id "
                    "(`hydrolog_tc_kirpich`); pominięta: strona całego katalogu."
                ),
            ),
            Option(
                name="limit",
                type="integer",
                description=_LIMIT,
                description_pl="Liczba komend na jednej stronie.",
                default=5,
                minimum=1,
                maximum=50,
            ),
            Option(
                name="cursor",
                type="string",
                description=_CURSOR,
                description_pl=(
                    "`page.next_cursor` poprzedniej strony, bez zmian; pominięty dla "
                    "pierwszej strony."
                ),
            ),
        ),
        examples=({"command": "commands list"}, {"command": "tc kirpich"}),
        result_schema="hydrolog-commands/1",
        cardinality="bounded",
        rules=(
            "Give `command` to get one command instead of a page of the catalog.",
            "Take option names, units, bounds and enum meanings from `options`.",
        ),
        rules_pl=(
            "Podaj `command`, by dostać jedną komendę zamiast strony katalogu.",
            "Nazwy opcji, jednostki, zakresy i znaczenia wartości czytaj z `options`.",
        ),
        errors=("validation_error", "not_found"),
        core=True,
        example_results=({"tool": "hydrolog"}, {"tool": "hydrolog"}),
    ),
    Command(
        name="commands guide",
        operation_id="hydrolog_commands_guide",
        summary="Render the agent guide (AGENTS.md, llms.txt, block) from the catalog.",
        summary_pl=(
            "Wygeneruj z katalogu przewodnik (AGENTS.md, llms.txt, blok) dla agentów."
        ),
        description=(
            "Renders the English agent guide from the catalog: `agents` is AGENTS.md, "
            "`llms` llms.txt, `agents-md-block` the compact block that `inject` puts "
            "into a consumer's AGENTS.md. `output` or `inject` write a file; not for "
            "the options of one command: use `commands schema`."
        ),
        description_pl=(
            "Generuje z katalogu angielski przewodnik dla agentów: `agents` to "
            "AGENTS.md, `llms` to llms.txt, `agents-md-block` to zwarty blok, który "
            "`inject` wstawia do AGENTS.md projektu korzystającego. `output` lub "
            "`inject` zapisują plik; opcje jednej komendy daje `commands schema`."
        ),
        function="hydrolog.operations.commands_guide",
        options=(
            Option(
                name="format",
                type="choice",
                description="Kind of guide.",
                description_pl="Rodzaj przewodnika.",
                choices=("agents", "llms", "agents-md-block"),
                meanings={
                    "agents": "Full AGENTS.md: rules, interfaces, index, flows.",
                    "llms": "Concise llms.txt: a link list in the llms.txt format.",
                    "agents-md-block": (
                        "Compact block between BEGIN/END markers for a consumer's "
                        "AGENTS.md."
                    ),
                },
                meanings_pl={
                    "agents": "Pełny AGENTS.md: zasady, interfejsy, indeks, przepływy.",
                    "llms": "Zwięzły llms.txt: lista odnośników w formacie llms.txt.",
                    "agents-md-block": (
                        "Zwarty blok między znacznikami BEGIN/END do AGENTS.md "
                        "projektu korzystającego."
                    ),
                },
                default="agents",
            ),
            Option(
                name="output",
                type="path",
                description=(
                    "File to write the guide to; missing directories are created. An "
                    "existing file is replaced only with `force`."
                ),
                description_pl=(
                    "Plik, do którego zapisać przewodnik; brakujące katalogi są "
                    "tworzone. Istniejący plik jest zastępowany tylko z `force`."
                ),
                path_role="output",
            ),
            Option(
                name="inject",
                type="path",
                description=(
                    "AGENTS.md of a consumer repository: its block between "
                    "`<!-- BEGIN hydrolog -->` and `<!-- END hydrolog -->` is "
                    "replaced, or appended when missing. Only with "
                    "`format=agents-md-block`; repeating the call changes nothing."
                ),
                description_pl=(
                    "AGENTS.md projektu korzystającego: jego blok między "
                    "`<!-- BEGIN hydrolog -->` a `<!-- END hydrolog -->` jest "
                    "zastępowany albo dopisywany. Tylko z `format=agents-md-block`; "
                    "powtórzenie wywołania niczego nie zmienia."
                ),
                path_role="output",
            ),
            FORCE,
            CHECK,
        ),
        examples=({"format": "llms"}, {"format": "agents-md-block"}),
        result_schema="hydrolog-guide/1",
        cardinality="bounded",
        rules=(
            "Fetch the guide once per session; `agents` is large.",
            "Use `format=llms` for a short overview.",
            "Run with `check` before writing a file.",
        ),
        rules_pl=(
            "Pobierz przewodnik raz na sesję; `agents` jest duży.",
            "Dla krótkiego przeglądu użyj `format=llms`.",
            "Przed zapisem pliku uruchom z `check`.",
        ),
        errors=(
            "validation_error",
            "forbidden",
            "io_error",
            "conflict",
        ),
        example_results=({"format": "llms"}, {"format": "agents-md-block"}),
    ),
)
