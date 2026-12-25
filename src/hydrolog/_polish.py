"""The Polish texts of Hydrolog's own errors, by ``details.reason`` (Nogat AGI-9.2).

The command line shows them to a person; the error document stays in English. Of the
wordings of a reason the first whose fields the ``details`` all have is taken. The
reasons of the options, the files and the tables are Szkarpawa's.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

__all__ = ["ERROR_TEXTS_PL"]

_DAILY: Final = "Przekaż wartości dobowe stacji"
_CURVE: Final = "Krzywa wysokość–czas trwania"

ERROR_TEXTS_PL: Final[Mapping[str, Sequence[tuple[str, str]]]] = {
    # --- values and formulas ----------------------------------------------------------
    "outside_physical_range": (
        (
            "Opcja {flag}: ujemne przepływy ({count}), pierwszy {value} z dnia "
            "{first_date}",
            "Zostaw pustą komórkę tam, gdzie nie ma wartości",
        ),
        (
            "Opcja {flag}: ujemne przepływy ({count}), pierwszy {value} w wierszu "
            "{first_row}",
            "Zostaw pustą komórkę tam, gdzie nie ma wartości",
        ),
        (
            "Niespełniony warunek fizyczny wzoru {formula}: {text}",
            "Sprawdź wartości i ich jednostki",
        ),
        (
            "{variable} = {value} {unit}: wartość poza zakresem fizycznym",
            "Sprawdź wartość i jej jednostkę",
        ),
        (
            "Opcja {flag}: wartość {value} poza zakresem fizycznym",
            "Sprawdź wartość i jej jednostkę",
        ),
    ),
    "precondition_failed": (
        (
            "W {zero_minima} z {minima} lat minimum roczne wynosi 0: rzeka wysycha, a "
            "rozkładu ciągłego nie da się dopasować do powtarzających się zer",
            "",
        ),
        ("Niespełniony warunek stosowania wzoru {formula}: {text}", ""),
    ),
    "calculation_error": (
        (
            "Za mało wartości: {count}, a potrzeba co najmniej {minimum}",
            "Podaj dłuższy szereg",
        ),
    ),
    "arithmetic": (
        (
            "Z tych parametrów nie da się policzyć wskaźników",
            "Sprawdź jednostki: długości w km, powierzchnia w km2, wysokości w m",
        ),
    ),
    "invalid_value": (
        ("Pole {field}: nieprawidłowa wartość {value}", ""),
        ("Pole {field}: nieprawidłowa wartość", ""),
    ),
    "one_of": (
        (
            "Opcja {flag}, element {index} (licząc od 0): potrzeba dokładnie jednego "
            "z pól area i fraction",
            "Podaj w każdym elemencie area albo fraction",
        ),
    ),
    "missing_field": (
        ("Metoda {method} wymaga pól zlewni: {missing}", "Dodaj je do zlewni"),
        ("Węzeł {node_id} nie ma pola {field}", ""),
        ("Wiersz {row}: brakuje pól: {missing}", ""),
        (
            "Opcja {flag}, element {index} (licząc od 0): brakuje pola {field}",
            "Dodaj je do tego elementu",
        ),
        ("Brakuje pola {field}", ""),
        ("Brakuje pól: {missing}", ""),
        ("Brakuje pól: {fields}", ""),
    ),
    "missing_value": (
        (
            "Plik {path}, wiersz {row}: brakuje wartości",
            "Uzupełnij ją albo usuń wiersz",
        ),
        ("Opcja {flag}, element {index} (licząc od 0): brakuje wartości", ""),
    ),
    "negative_value": (
        ("Plik {path}, wiersz {row}: wartość jest ujemna", ""),
        ("Opcja {flag}, element {index} (licząc od 0): wartość jest ujemna", ""),
    ),
    "negative": (
        ("Plik {path}, wiersz {row}, kolumna {column}: wartość jest ujemna", ""),
        ("Opcja {flag}, element {index} (licząc od 0): wartość jest ujemna", ""),
    ),
    "unit_mismatch": (
        (
            "Kolumna {column} pliku {path} jest w jednostce {unit}, a komenda "
            "potrzebuje {expected}",
            "Podaj wartości w {expected} albo w jednostce, którą da się na nią "
            "przeliczyć",
        ),
        (
            "Opcja {flag}: wartości są w jednostce {unit}, a komenda potrzebuje "
            "{expected}",
            "",
        ),
        ("Kolumny pliku {path} mają różne jednostki: {units}", ""),
    ),
    "thousands_separator": (
        (
            "Plik {path}, kolumna {column}: liczby mają i kropki, i przecinki, więc "
            "{value} w wierszu {row} może mieć separator tysięcy",
            "Zapisz liczby bez separatora tysięcy",
        ),
    ),
    "texture_sum": (
        (
            "Ił, piasek i pył dają razem {sum}, a powinny około 100 (procent) albo "
            "1000 (g/kg)",
            "Podaj wszystkie trzy zawartości w jednej jednostce",
        ),
    ),
    "fraction_sum": (("Udziały mają dać razem 1, a dają {sum}", ""),),
    "unknown_key": (("Opcja {flag}, element {index}: nieznane klucze: {keys}", ""),),
    "zero_total": (
        ("Łączna powierzchnia części musi być większa od 0", "Podaj choć jedną część"),
    ),
    # --- rainfall ---------------------------------------------------------------------
    "not_multiple": (
        (
            "Czas trwania opadu musi być wielokrotnością kroku {timestep_min} min",
            "Zmień --duration-min albo --timestep-min",
        ),
    ),
    "total_mismatch": (
        (
            "Suma opadu Euler II to wysokość krzywej dla {duration_min} min: "
            "{depth_mm} mm",
            "Podaj tę wartość albo pomiń --total-mm",
        ),
    ),
    "decreasing": (
        (
            _CURVE + " maleje: wysokości {depths_mm} mm dla {durations_min} min",
            "Popraw wysokości krzywej",
        ),
        ("Plik {path}, wiersz {row}, kolumna {column}: wartość maleje", ""),
        ("Opcja {flag}, element {index} (licząc od 0): wartość maleje", ""),
    ),
    "invalid_duration": (
        (_CURVE + ": {value} to nie jest liczba minut większa od 0", ""),
    ),
    "duplicate_duration": (
        (_CURVE + ": czas {duration_min} min podano dwa razy", ""),
        (_CURVE + ", wiersz {row}: czas {value} min podano dwa razy", ""),
    ),
    "not_covered": (
        (
            _CURVE + " ma krańce {durations_min} min, a opad potrzebuje wysokości dla "
            "{duration_min} min",
            "Podaj krzywą od kroku czasowego do czasu trwania opadu",
        ),
    ),
    "duplicate_station": (("Wiersz {row}: posterunek {value} jest już w tabeli", ""),),
    "duration_mismatch": (
        ("Szereg opadu trwa {expected} min, a podano {value} min", ""),
    ),
    # --- series and their years -------------------------------------------------------
    "annual_series": (
        (
            "Plik {path} ma wartości roczne, a komenda potrzebuje dobowych z datami",
            _DAILY,
        ),
    ),
    "handoff_payload": (("Przekazanie {path} nie niesie szeregu, lecz {value}", ""),),
    "bad_year": (
        (
            "Plik {path}, wiersz {row}, kolumna {column}: {value} to nie jest rok",
            "Rok to liczba całkowita",
        ),
        (
            "Opcja {flag}, wiersz {row}, kolumna {column}: {value} to nie jest rok",
            "Rok to liczba całkowita",
        ),
    ),
    "bad_period": (
        (
            "Wiersz {row}, kolumna {column}: {value} to nie jest winter, summer ani "
            "annual",
            "",
        ),
    ),
    "duplicate_period": (("Wiersz {row}: okres {value} jest już w tabeli", ""),),
    "no_whole_year": (
        (
            "Dane od {first_date} do {last_date} nie mają roku hydrologicznego "
            "(1 listopada – 31 października) z co najmniej {min_year_days} dniami z "
            "wartością, nieuciętego na końcach zapisu",
            "Podaj dłuższy szereg albo zmniejsz --min-year-days",
        ),
    ),
    "missing_months": (("Miesiące bez ani jednej wartości: {months}", ""),),
    "non_positive_mean": (("Średni przepływ nie jest większy od 0: {mean}", ""),),
    "no_gapless_span": (
        (
            "Najdłuższy okres bez luk ma {longest_days} dni, a potrzeba {minimum}",
            "Uzupełnij luki szeregu albo wybierz inne lata",
        ),
    ),
    "odd": (("Opcja {flag}: {value} to nie jest liczba nieparzysta", ""),),
    # --- hydrographs and routing ------------------------------------------------------
    "too_short": (
        ("Hydrogram potrzebuje co najmniej dwóch rzędnych, a ma {ordinates}", ""),
        ("Tabela pojemność–odpływ potrzebuje co najmniej dwóch wierszy", ""),
    ),
    "irregular_step": (
        (
            "Krok czasowy hydrogramu nie jest stały: średnio {expected_step_min} min",
            "Podaj hydrogram w stałym kroku",
        ),
    ),
    "not_increasing": (
        ("Plik {path}, wiersz {row}: czas nie rośnie", "Czasy mają ściśle rosnąć"),
        (
            "Opcja {flag}, element {index} (licząc od 0): czas nie rośnie",
            "Czasy mają ściśle rosnąć",
        ),
    ),
    "repeated_row": (
        ("Plik {path}, wiersz {row}: taki sam jak poprzedni", "Usuń go"),
        ("Tabela pojemność–odpływ ma dwa takie same wiersze pod rząd", "Usuń jeden"),
    ),
    "unstable_timestep": (
        (
            "Przy kroku {timestep_min} min liczba pododcinków {value} leży poza oknem "
            "od {minimum} do {maximum}",
            "Pomiń {flag}: komenda dobierze liczbę sama",
        ),
        (
            "Krok {timestep_min} min jest za długi dla tej tabeli: może mieć najwyżej "
            "{maximum_timestep_min} min",
            "Podaj hydrogram w krótszym kroku",
        ),
        (
            "Krok {timestep_min} min jest za długi dla tego odcinka",
            "Podaj hydrogram w krótszym kroku",
        ),
    ),
    "working_curve": (
        (
            "Tabela pojemność–odpływ ma dla przepływów od {minimum_outflow_m3_per_s} "
            "do {maximum_outflow_m3_per_s} m3/s odcinek bez pojemności",
            "Popraw pojemności tabeli",
        ),
    ),
    "table_exceeded": (
        (
            "Wezbranie przekracza tabelę po {time_min} min: jej ostatni wiersz to "
            "{maximum_storage_m3} m3 i {maximum_outflow_m3_per_s} m3/s",
            "Dodaj do tabeli wyższe stany",
        ),
    ),
    "table_emptied": (
        (
            "Zbiornik opróżnia się poniżej tabeli po {time_min} min: jej pierwszy "
            "wiersz to {minimum_storage_m3} m3 i {minimum_outflow_m3_per_s} m3/s",
            "Dodaj do tabeli niższe stany",
        ),
    ),
    "degenerate_section": (
        (
            "Przekrój nie ma powierzchni: potrzebna szerokość dna albo nachylenie "
            "skarp większe od 0",
            "",
        ),
    ),
    "timestep_mismatch": (
        (
            "Węzły {nodes} mają różne kroki czasowe: {timesteps_min} min",
            "Podaj wszystkie hydrogramy w jednym kroku",
        ),
        ("Szereg opadu ma krok {expected} min, a obliczenie {value} min", ""),
    ),
    "start_mismatch": (
        ("Hydrogramy węzłów {nodes} zaczynają się o różnych czasach: {starts_min}", ""),
    ),
    # --- networks ---------------------------------------------------------------------
    "shape": (
        ("Wiersz {row}: oczekiwano obiektu JSON", ""),
        ("Plik {path} ma inną budowę, niż komenda czyta", "Budowę opisuje --help"),
        ("Opcja {flag}: inna budowa, niż komenda czyta", "Budowę opisuje --help"),
    ),
    "unknown_schema": (("Schemat dokumentu to {value}, a potrzebny {expected}", ""),),
    "unknown_field": (
        ("Węzeł {node_id} nie przyjmuje pola {field}", "Dozwolone pola: {allowed}"),
        ("Nieznane pole {field}", "Dozwolone pola: {allowed}"),
        ("Nieznane pola: {fields}", ""),
    ),
    "unknown_method": (
        ("Węzeł {node_id}: nieznana metoda {value}", "Dozwolone metody: {allowed}"),
        ("Nieznana metoda {value}", "Dozwolone metody: {allowed}"),
    ),
    "unknown_type": (("Nieznany typ węzła {value}", "Dozwolone typy: {allowed}"),),
    "unknown_kind": (("Nieznany rodzaj opadu {value}", "Dozwolone: {allowed}"),),
    "unknown_model": (("Nieznany model odpływu {value}", "Dozwolone: {allowed}"),),
    "unknown_hyetograph_type": (
        ("Nieznany typ hietogramu {value}", "Dozwolone: {allowed}"),
    ),
    "former_name": (
        (
            "Pole {field} ma dziś nazwę {replacement}",
            "Zmień nazwę pola na {replacement}",
        ),
    ),
    "unknown_node": (("W sieci nie ma węzła {node_id}", ""),),
    "unknown_upstream": (
        ("Węzeł {node_id} wymienia powyżej węzeł {upstream_id}, którego nie ma", ""),
        ("Odcinek {segment_id} wymienia powyżej {upstream_id}, którego nie ma", ""),
        ("Wiersz {row}: odcinka {value} powyżej nie ma w sieci", ""),
    ),
    "upstream_count": (
        ("Węzeł {node_id} ({type}) ma złą liczbę węzłów powyżej: {found}", ""),
    ),
    "duplicate_upstream": (
        ("Węzeł {node_id} wymienia ten sam węzeł powyżej dwa razy", ""),
        ("Wiersz {row}: ten sam odcinek powyżej podano dwa razy", ""),
    ),
    "duplicate_node": (("Dwa węzły mają to samo id: {node_id}", ""),),
    "duplicate_segment": (("Wiersz {row}: odcinek {value} jest już w tabeli", ""),),
    "cycle": (
        ("Węzły tworzą pętlę: {nodes}", "Usuń połączenie, które ją zamyka"),
        ("Odcinki tworzą pętlę: {segments}", "Usuń połączenie, które ją zamyka"),
    ),
    "divides": (
        (
            "Odcinek {segment_id} wpływa do kilku odcinków ({downstream_ids}): sieć "
            "rozdzielona nie ma rzędów Strahlera ani wielkości Shreve'a",
            "Pomiń ramiona boczne",
        ),
    ),
    "several_downstream": (
        ("Węzeł {node_id} wpływa do kilku węzłów: {downstream}", ""),
    ),
    "disconnected_node": (("Węzeł {node_id} nie prowadzi do wylotu", ""),),
    "no_outlet": (("Sieć nie ma wylotu", "Dodaj węzeł typu outlet"),),
    "several_outlets": (("Sieć ma kilka wylotów: {nodes}", "Zostaw jeden"),),
    "outlet_has_downstream": (
        ("Wylot {node_id} wpływa do innego węzła: {downstream}", ""),
    ),
    "main_stem_not_a_path": (
        (
            "Węzły {node_id} i {other_id} nie leżą na jednej ścieżce do wylotu",
            "Podaj w --main-stem węzły jednej ścieżki",
        ),
    ),
    "inline_file": (
        (
            "Węzeł {node_id} wskazuje plik ({field}), a sieć podano w treści",
            "Podaj sieć jako --network-file, a plik połóż obok niej",
        ),
    ),
    "path_outside": (
        (
            "Plik {value} węzła {node_id} leży poza katalogiem pliku sieci",
            "Połóż go w tym katalogu albo niżej",
        ),
    ),
    "invalid_id": (("Id węzła {node_id} nie nadaje się na nazwę pliku", ""),),
    "reserved_name": (("Id węzła {node_id} jest nazwą zastrzeżoną w Windows", ""),),
    "reservoir_model": (
        ("Zbiornik {node_id} nie przyjmuje metody {model}, tylko level-pool", ""),
    ),
    "too_long": (("Opis ma {length} znaków, a może mieć {max_length}", ""),),
    "control_character": (("Opis zawiera znak sterujący {character}", ""),),
    # --- rasters ----------------------------------------------------------------------
    "no_true_area": (
        (
            "Układ współrzędnych rastra {path} nie daje rzeczywistych powierzchni",
            "Użyj rastra z układem, który umieszcza go na Ziemi",
        ),
    ),
}
"""Hydrolog's wordings; a reason that is not here is Szkarpawa's or shown in English."""
