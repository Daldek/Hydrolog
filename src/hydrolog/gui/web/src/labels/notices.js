/**
 * Notices of results in Polish: one text per stable code of the NOTICES
 * registries of Hydrolog and of Statystyk, whose analyses the page runs (Nogat ECO-108),
 * filled from the notice's `details`. A text with values has a plain form for a
 * notice without them (`route network` gives its nodes' notices only `node_id`), may
 * have partial forms for a notice that lacks some of them (a range with one end, whose
 * other end is null: the first form whose values are all there is used), may name the
 * codes a detail holds (`names`: detail -> code -> Polish name), may word a list
 * detail item by item (`each`: detail -> the text of one item, filled with the items at
 * its place in the lists of details of that length), and may be worded by its reason
 * (`reasons`: the code of `details.reason` -> the forms of that reason, over the code's
 * own, which word a reason the GUI does not know). A null detail counts as absent. A
 * contract test fails for a code without a text here; a code the GUI does not know shows
 * the English message marked „(EN)”.
 */

import { auto } from "../format.js";
import { common, t } from "./common.js";
import { statistics } from "./statistics.js";

/**
 * The distributions and fit methods of flood frequency named as Statystyka names them:
 * „Rozkład log-normalny dopasowany metodą L-momentów”.
 */
const FREQUENCY_NAMES = {
  distribution: Object.fromEntries(Object.entries(statistics.distributions).map(([code, item]) => [code, item.name])),
  fit_method: Object.fromEntries(Object.entries(statistics.fitMethods).map(([code, item]) => [code, item.by])),
};

export const notices = {
  none: "Brak uwag (notices: 0).",
  node: "Węzeł {node_id}: {text}",
  codes: {
    // Runs of the GUI's server
    superseded: "Nowsze obliczenie tego samego kanału zastąpiło to obliczenie.",
    timeout: { text: "Obliczenie przerwano po {timeout_s} s: trwało za długo.", plain: "Obliczenie przerwano: trwało za długo." },
    job_cancelled: "Zadanie anulowano na prośbę klienta.",
    // Third-party warnings without a code of their own: the English text follows
    user_warning: "Ostrzeżenie biblioteki: {message}",
    runtime_warning: "Ostrzeżenie obliczeń numerycznych: {message}",
    // Routing models (the emitter's own English text; no values)
    tail_extended: "Wynik wydłużono, aby fala zdążyła odpłynąć z odcinka.",
    tail_truncated: "Wynik obcięto na końcu okresu obliczeń: fala nie odpłynęła w całości.",
    lag_interpolated: "Opóźnienie nie jest wielokrotnością kroku czasowego: odpływ interpolowano.",
    timestep_refined: "Krok czasowy zagęszczono, aby metoda Muskingum-Cunge była dokładna.",
    substeps_added: "Dodano kroki pośrednie, aby obliczenie było stabilne.",
    subreaches_adjusted: "Zmieniono liczbę pododcinków, aby obliczenie było stabilne.",
    accuracy_limit: "Przy tych parametrach dokładność metody jest ograniczona.",
    diffusion_dominated:
      "Metoda Muskingum-Cunge nie daje przy tym kroku nieujemnych wag dla żadnego podziału odcinka: odcinek trasowano jako " +
      "zbiorniki liniowe (ich liczba n i stała K są w parametrach odcinka); wynik jest przybliżony.",
    junction_tail_held: {
      text: "Hydrogramy dopływów {inflows} kończą się przepływem większym od zera przed najdłuższym dopływem węzła i utrzymano ich ostatnie rzędne: dodało to {added_volume_m3} m³ wody ({added_pct} % objętości dopływów).",
      plain: "Hydrogram dopływu węzła kończy się przepływem większym od zera i utrzymano jego ostatnią rzędną: dodało to wody.",
    },
    // Operations
    missing_values_removed: {
      text: "Usunięto {missing} z {total} wartości bez danych (pierwsza: {first_date}).",
      plain: "Usunięto z szeregu wartości bez danych.",
    },
    missing_pairs_removed: {
      text: "Usunięto {missing} z {total} par z brakującą wartością.",
      plain: "Usunięto pary z brakującą wartością.",
    },
    unit_assumed: {
      text: "Kolumna {column} nie podaje jednostki: jej wartości przyjęto w {unit}, jednostce polecenia.",
      partial: ["Szereg nie podaje jednostki: jego wartości przyjęto w {unit}, jednostce polecenia."],
      plain: "Szereg nie podaje jednostki: jego wartości przyjęto w jednostce polecenia.",
    },
    step_not_of_the_file: {
      text: "Według kolumny {column} wiersze pliku nie są co {timestep_min} min (mediana kroku {file_step_min} min), a opad przyjęto w krokach po {timestep_min} min.",
      plain: "Wiersze pliku mają inny krok niż podany krok czasowy albo przerwę, a opad przyjęto w podanym kroku.",
    },
    several_values_a_year: {
      text: "Plik ma {rows} wierszy z tylu lat: {years} (kolumna {column}), a każdą wartość przyjęto jako maksimum roczne.",
      plain: "Plik ma więcej wierszy niż lat, a każdą wartość przyjęto jako maksimum roczne.",
    },
    rows_not_in_time_order: {
      text: "Wiersz {row} pliku jest wcześniejszy od poprzedniego (kolumna {column}), a wartości wzięto w kolejności wierszy.",
      plain: "Wiersze pliku nie są w kolejności czasu, a wartości wzięto w kolejności wierszy.",
    },
    reference_level_not_computed: {
      text: "Krzywa okresów {periods} nie daje skończonego stanu wody przy przepływie odniesienia {reference_discharge_m3s} m³/s: ich stan przy przepływie odniesienia jest pusty.",
      plain: "Krzywa niektórych okresów nie daje skończonego stanu wody przy przepływie odniesienia: ich stan przy tym przepływie jest pusty.",
    },
    implausible_rating_curve: {
      text: "Krzywe przepływu mało wiarygodne, z wykładnikiem b spoza przedziału od 1 do 4 albo z H₀ niżej od najniższego stanu o więcej niż rozstęp stanów: {curves}; pary łączą zapewne dwie zależności stan–przepływ.",
      plain: "Niektóre krzywe przepływu są mało wiarygodne: wykładnik b spoza przedziału od 1 do 4 albo H₀ niżej od najniższego stanu o więcej niż rozstęp stanów.",
      names: { curves: { "all pairs": "wszystkich par" } },
      each: { curves: "{curves} (b = {b}; H₀ = {h0})" },
    },
    condition_defaulted: {
      text: "Nie podano stanu hydrologicznego dla {land_cover}: przyjęto „fair”.",
      plain: "Nie podano stanu hydrologicznego: przyjęto „fair”.",
    },
    condition_ignored: {
      text: "Pokrycie {land_cover} nie zależy od stanu hydrologicznego: pominięto „{condition}”.",
      plain: "Pominięto stan hydrologiczny: to pokrycie od niego nie zależy.",
    },
    tc_not_used: {
      text: "Model {uh_model} nie używa czasu koncentracji: tc = {tc_min} min pominięto.",
      plain: "Ten model hydrogramu jednostkowego nie używa czasu koncentracji.",
    },
    slopes_from_relief: {
      text: "Spadek {option}: podano {given_m_per_m} m/m, z rzeźby terenu wynika {computed_m_per_m} m/m.",
      plain: "Spadki porównano z rzeźbą terenu.",
    },
    mean_elevation_approximated: "Średnią wysokość zlewni przybliżono z wysokości najmniejszej i największej.",
    channel_length_defaulted: "Długość cieku głównego przyjęto równą długości zlewni.",
    stations_without_polygon: {
      text: "Pominięto posterunki bez wieloboku Thiessena: {stations}.",
      plain: "Pominięto posterunki bez wieloboku Thiessena.",
    },
    ia_coefficient_nonstandard: {
      text: "λ = {ia_coefficient} różni się od 0,2, wartości, dla której skalibrowano tablice CN.",
      plain: "Współczynnik λ różni się od 0,2, wartości, dla której skalibrowano tablice CN.",
    },
    empty_area: "Obszar nie zawiera komórek rastra HSG z danymi.",
    incomplete_years: {
      text: "Pominięto {skipped} z {total} lat z niepełnymi danymi: {years}.",
      plain: "Pominięto lata z niepełnymi danymi.",
    },
    single_value_month: {
      text: "Miesiące z jedną wartością, bez przedziału ufności: {months}.",
      plain: "Niektóre miesiące mają jedną wartość: bez przedziału ufności.",
    },
    short_months_left_out: {
      text: "Przedział ufności średniej miesięcy {months} pomija miesiące pojedynczych lat ({left_out}), w których brakuje co najmniej 11 dni albo 5 kolejnych (WMO-No. 1203); gdy zostaje mniej niż dwa lata, przedziału nie ma. Pozostałe statystyki liczą każdą wartość.",
      plain: "Przedział ufności średniej miesiąca pomija lata, w których temu miesiącowi brakuje zbyt wielu dni.",
    },
    single_year_month: {
      text: "Miesiące z wartościami tylko jednego roku, bez przedziału ufności średniej (liczonego ze średnich miesiąca w kolejnych latach): {months}.",
      plain: "Niektóre miesiące mają wartości tylko z jednego roku: bez przedziału ufności.",
    },
    large_result: {
      text: "Duży wynik: {size_chars} znaków (strona: {page_chars}).",
      plain: "Duży wynik.",
    },
    outside_applicability: {
      text: "{method}: {parameter} = {value} poza zakresem stosowania od {minimum} do {maximum}.",
      partial: [
        "{method}: {parameter} = {value}, mniej niż {minimum}: {constraint}.",
        "{method}: {parameter} = {value} poniżej zakresu stosowania, od {minimum}.",
        "{method}: {parameter} = {value} powyżej zakresu stosowania, do {maximum}.",
      ],
      plain: "Parametr metody poza zakresem stosowania.",
      names: {
        method: { rating_curve_fit: "Krzywa przepływu" },
        parameter: { gaugings: "liczba par stan–przepływ" },
        constraint: {
          enough_gaugings:
            "WMO-No. 1044 (tom II, rozdz. 1.5.1) zaleca do krzywej przepływu co najmniej 12–15 pomiarów przepływu z okresu analizy, więc krzywa jest mniej pewna",
        },
      },
    },
    outside_unverified_range: {
      text: "{method}: {parameter} = {value} poza typowym zakresem od {minimum} do {maximum}; zakres bez opublikowanego źródła, do weryfikacji.",
      partial: [
        "{method}: {parameter} = {value} poniżej typowego zakresu, od {minimum}; zakres bez opublikowanego źródła, do weryfikacji.",
        "{method}: {parameter} = {value} powyżej typowego zakresu, do {maximum}; zakres bez opublikowanego źródła, do weryfikacji.",
      ],
      plain: "Parametr metody poza typowym zakresem, który czeka na weryfikację.",
    },
    unreferenced_formula: {
      text: "{formula} (wersja {formula_version}): źródła nie podają przykładu z wynikiem tej metody i nie ma niezależnego sposobu jej sprawdzenia, więc wyniku nie zweryfikowano.",
      plain: "Źródła nie podają przykładu z wynikiem tej metody: wyniku nie zweryfikowano.",
      names: {
        formula: {
          rating_curve_plausibility: "Ocena wiarygodności krzywej przepływu (własna reguła Hydrologa)",
        },
      },
    },
    small_sample: {
      text: "Mała próba: {years} lat (zalecane co najmniej {minimum}).",
      plain: "Mała próba: wynik jest niepewny.",
    },
    short_record: {
      text: "Liczba lat w szeregu: {years}; KZGW (2017) wymaga co najmniej {minimum} lat danych do analizy częstości wezbrań.",
      plain: "Szereg jest krótszy, niż KZGW (2017) wymaga do analizy częstości wezbrań.",
    },
    ks_test_approximate: "Wartości krytyczne testu Kołmogorowa-Smirnowa są nieważne, gdy parametry szacuje się z tych samych danych; wybieraj rozkład wg AIC. A² powyżej wartości krytycznej swojego dopasowania (tylko L-momenty) świadczy przeciw rozkładowi; A² poniżej niej przemawia za nim tylko na poziomach istotności, na których wartość krytyczna nie jest zawyżona, a dla Pearsona III i Weibulla często nie ma takiego poziomu.",
    distribution_left_out: {
      text: "Rozkład {distribution} pominięty: metoda {fit_method} nie daje jego parametrów dla tej próby ({reason}).",
      plain: "Wybrana metoda nie daje parametrów jednego z rozkładów; pominięto go.",
      names: FREQUENCY_NAMES,
    },
    outside_support: {
      text: "Rozkład {distribution} dopasowany metodą {fit_method} nie obejmuje maksimów {values}: według niego nie mogłyby wystąpić. Jego AIC jest nieokreślone, rozkład jest na końcu rankingu, a niska statystyka K-S albo A² nie świadczy o zgodności.",
      plain: "Dopasowany rozkład nie obejmuje wszystkich maksimów: jego AIC jest nieokreślone, a niska statystyka K-S albo A² nie świadczy o zgodności.",
      names: FREQUENCY_NAMES,
    },
    ad_critical_values_inflated: {
      text: "Rozkład {distribution}: dopasowany ponownie do prób z niego wylosowanych nie obejmuje części ich wartości (udział takich prób: {share}), co zawyża wartości krytyczne A² na poziomach istotności {levels}. A² poniżej nich nie świadczy o zgodności; porównuj rozkłady wg AIC i z położeniem maksimów na wykresie.",
      plain: "Wartości krytyczne A² są zawyżone: A² poniżej nich nie świadczy o zgodności rozkładu.",
      names: FREQUENCY_NAMES,
    },
    narrow_intervals: {
      text: "Rozkład {distribution} dopasowany metodą największej wiarygodności: przy {years} wartościach (mniej niż {minimum}) przedziały ufności są za wąskie, najbardziej dla długich okresów powtarzalności. W symulacjach przedział 95 % obejmował prawdziwy kwantyl w 82–93 % prób po 30 wartości i w 68–93 % prób po 15; przedziały L-momentów w 88–94 % przy 30 wartościach.",
      plain: "Przedziały ufności metody największej wiarygodności są za wąskie dla tak krótkiego szeregu.",
      names: FREQUENCY_NAMES,
    },
    negative_quantiles: {
      text: "Dopasowany rozkład Fishera–Tippetta osiąga przepływ 0 raz na {zero_return_period} lat: kwantyle okresów {return_periods} lat byłyby ujemne i pominięto je.",
      plain: "Część kwantyli niżówek byłaby ujemnym przepływem: pominięto je.",
    },
    // ECO-091: an interval of an estimate, or a bound of it, not computed (null), by its reason
    interval_not_computed: {
      text: "Przedziału ufności przy poziomie ufności {confidence_levels} nie wyznaczono.",
      plain: "Przedziału ufności nie wyznaczono.",
      names: { ...FREQUENCY_NAMES, distribution: { ...FREQUENCY_NAMES.distribution, fisher_tippett: "Fishera–Tippetta" } },
      reasons: {
        fit_method: {
          text: "Rozkład {distribution} dopasowany metodą {fit_method}: dla metody momentów i najmniejszych kwadratów przedział ufności nie jest wyznaczany.",
          plain: "Dla metody momentów i najmniejszych kwadratów przedział ufności nie jest wyznaczany.",
        },
        bootstrap_failures: {
          text: "Rozkład {distribution} dopasowany metodą {fit_method}: przedziału ufności nie wyznaczono, bo za mało prób bootstrapu parametrycznego dało się dopasować ponownie.",
          plain: "Przedziału ufności nie wyznaczono: za mało prób bootstrapu parametrycznego dało się dopasować ponownie.",
        },
        nonregular_fit: {
          text: "Rozkład {distribution} dopasowany metodą {fit_method}: przedziału ufności nie wyznaczono, bo wiarygodność nie jest regularna w oszacowaniu (kształt GEV ξ ≤ −0,5 albo macierz informacji, która nie jest dodatnio określona) i metoda delta go nie daje.",
          plain: "Przedziału ufności nie wyznaczono: wiarygodność nie jest regularna w oszacowaniu, więc metoda delta go nie daje.",
        },
        too_few_complete_years: {
          text: "Mediana roczna krzywej czasu trwania: pełnych lat hydrologicznych jest {complete_years}, a jej przedział ufności przy poziomie ufności {confidence_levels} wymaga {required_years}: nie wyznaczono go.",
          plain: "Za mało pełnych lat hydrologicznych na przedział ufności mediany rocznej krzywej czasu trwania: nie wyznaczono go.",
        },
        below_physical_range: {
          text: "Rozkład {distribution} dopasowany metodą {fit_method}: granice przedziału ufności okresów {return_periods} lat przy poziomie ufności {confidence_levels} byłyby ujemne, a przepływ ani opad nie bywa ujemny, więc je pominięto.",
          plain: "Część granic przedziału ufności byłaby ujemnym przepływem albo opadem: pominięto je.",
        },
      },
    },
    homogeneity_rejected: {
      text: "Testy odrzucające jednorodność ciągu przy α = {alpha}: {tests}.",
      plain: "Test odrzuca jednorodność ciągu.",
      names: { tests: { mann_whitney: "Mann-Whitney", kolmogorov_smirnov: "Kołmogorow-Smirnow", pettitt: "Pettitt" } },
    },
    pettitt_cannot_reject: {
      text: "Szereg jest za krótki na test Pettitta: przy {values} wartościach i α = {alpha} test nie wykryje żadnej zmiany, nawet bardzo dużej (najmniejsza możliwa wartość p to {smallest_p_value}). To, że nie odrzucił jednorodności, o niczym tu nie świadczy.",
      plain: "Szereg jest za krótki na test Pettitta: test nie wykryje w nim żadnej zmiany, nawet bardzo dużej.",
    },
    serial_correlation: {
      text: "Kolejne wartości szeregu zależą od siebie (autokorelacja z krokiem 1 wynosi {lag_one_correlation}, a dla wartości niezależnych najwyżej {upper_limit}) albo szereg ma zmianę innego rodzaju niż ta, której szuka test. Test zakłada wartości niezależne; przy zależnych zbyt często wykrywa trend albo zmianę, których nie ma. Weź wartości roczne zamiast dobowych i miesięcznych albo nie opieraj decyzji na samym wyniku testu.",
      plain: "Kolejne wartości szeregu zależą od siebie: test zbyt często wykrywa wtedy trend albo zmianę, których nie ma.",
    },
    directions_in_tens: {
      text: "Wszystkie kierunki są podane co 10°, a przy {sectors} sektorach na jeden sektor przypada od {fewest} do {most} takich kierunków. Sektory, na które przypada ich więcej, mają zawyżone udziały; dotyczy to też kierunku przeważającego. Podziel różę na 12, 18 albo 36 sektorów: wtedy każdy obejmuje tyle samo kierunków.",
      plain: "Wszystkie kierunki są podane co 10° i rozkładają się na sektory nierówno; 12, 18 albo 36 sektorów usuwa to zniekształcenie.",
    },
    short_reference_period: {
      text: "Okres odniesienia {first_year}–{last_year} ma {years} lat z danymi; zalecane jest co najmniej {minimum} lat.",
      plain: "Okres odniesienia jest krótszy niż zalecane 30 lat.",
    },
    zero_flow_threshold: {
      text: "Próg z szeregu ({threshold_method}) to przepływ 0 m³/s: żaden dzień nie ma mniejszego przepływu, więc nie ma ciągów niżówkowych; rzeka wysycha.",
      plain: "Próg z szeregu to przepływ 0 m³/s: żaden dzień nie ma mniejszego przepływu, więc nie ma ciągów niżówkowych.",
      names: {
        threshold_method: { mean_annual_minimum: "SNQ, średni z minimów rocznych", exceedance: "przepływ przekraczany przez p % dni" },
      },
    },
    record_cuts_years: {
      text: "Dane są od {first_date} do {last_date}: lata hydrologiczne {years} (1 listopada – 31 października) są ucięte i nie mają wartości rocznych. Średnie, mediany i dopasowania z wielolecia je pomijają; jeśli wynik podaje WWQ i NNQ, są one ze wszystkich dni.",
      plain: "Lata hydrologiczne ucięte na końcach zapisu nie weszły do średnich z wielolecia.",
    },
    extremes_of_partial_years: {
      text: "{extremes} okresu przypada w latach hydrologicznych {years}, z których dane obejmują tylko część. To wartości zmierzone, więc zostają, ale średnie, mediany i dopasowania z wielolecia ich nie obejmują.",
      plain: "Skrajna wartość okresu przypada w roku, z którego jest tylko część danych.",
    },
    years_with_missing_days: {
      text: "{count} z {total} lat hydrologicznych ma dni bez danych; ich wartości skrajne weszły do obliczeń i mogą być łagodniejsze od rzeczywistych: {years}.",
      plain: "Niektóre lata mają dni bez danych; ich wartości skrajne mogą być łagodniejsze od rzeczywistych.",
    },
    extreme_left_out: {
      text: "W pominiętych latach hydrologicznych ({years}) jest wartość {statistic} niż w każdym roku użytym: {values} ({dates}; dni z danymi w roku: {days_with_data}). Wartości roczne i dopasowane do nich rozkłady jej nie obejmują. Rok pominięty z braku dni wejdzie do obliczeń przy mniejszej wymaganej liczbie dni z danymi.",
      partial: ["W pominiętych latach hydrologicznych ({years}) jest wartość {statistic} niż w każdym roku użytym: {values} ({dates}). Wartości roczne i dopasowane do nich rozkłady jej nie obejmują."],
      plain: "W pominiętym roku hydrologicznym jest wartość bardziej skrajna niż w każdym roku użytym.",
      names: { statistic: { max: "większa", min: "mniejsza" } },
    },
    short_years_left_out: {
      text: "{count} lat hydrologicznych okresu ma mniej niż {minimum} dni z danymi do obliczeń i nie ma własnych wartości: {years}.",
      plain: "Niektóre lata mają za mało dni z danymi, by mieć własne wartości.",
    },
    years_with_one_half_left_out: {
      text: "{count} lat hydrologicznych okresu ma {statistic} tylko z jednego półrocza (zimowego, XI–IV, albo letniego, V–X), więc nie ma wartości rocznej i ich pominięto: {years}.",
      plain: "Pominięto lata, które mają dane tylko z jednego półrocza.",
      names: { statistic: { max: "maksimum", min: "minimum" } },
    },
    years_without_fit: {
      text: "{count} lat hydrologicznych okresu ma dość dni z danymi, ale nie ma własnego dopasowania {harmonics} harmonik: ich wartości są wszystkie równe albo mają lukę co najmniej {max_gap_days} dni: {years}.",
      plain: "Niektóre lata mają stałe wartości albo zbyt długą lukę w danych, by dopasować do nich harmoniki.",
    },
    undated_extremes: {
      text: "{count} ekstremów rocznych nie ma daty w pliku półroczy i pominięto je: {years}.",
      plain: "Ekstrema roczne bez daty pominięto.",
    },
    unknown_hyetograph_type: {
      text: "Nieznany typ hietogramu {hyetograph_type}; dozwolone: {allowed}.",
      plain: "Nieznany typ hietogramu.",
    },
    uh_model_mismatch: {
      text: "Model hydrogramu jednostkowego {uh_model} różni się od użytego w wyniku: {result_uh_model}.",
      plain: "Model hydrogramu jednostkowego różni się od użytego w wyniku.",
    },
    uh_substeps: {
      text: "Krok czasowy {timestep_min} min jest dłuższy niż {maximum_min} min, typowy zakres hydrogramu jednostkowego SCS: hydrogram policzono na {substeps} krokach pośrednich po {substep_min} min, z opadem każdego kroku rozłożonym na nie równo, i odczytano w chwilach kroków, więc zachowuje objętość 1 mm.",
      plain: "Krok czasowy jest dłuższy niż typowy zakres hydrogramu jednostkowego SCS: hydrogram policzono na krokach pośrednich, więc zachowuje objętość 1 mm.",
    },
    uh_duration_raised: {
      text: "Opad jednostkowy o czasie trwania {duration_min} min jest krótszy od kroku czasowego: hydrogram jednostkowy dotyczy opadu trwającego jeden krok, {timestep_min} min.",
      plain: "Opad jednostkowy jest krótszy od kroku czasowego: hydrogram jednostkowy dotyczy opadu trwającego jeden krok.",
    },
    uh_volume_incomplete: {
      text: "Rzędne hydrogramu jednostkowego, do {end_min} min, zawierają {volume_mm} mm z 1 mm opadu jednostkowego (utracono {lost_volume_mm} mm): brakuje odpływu po ostatniej rzędnej, a czas trwania opadu, który nie jest wielokrotnością kroku, jest tylko próbkowany. Dłuższy hydrogram obejmie więcej.",
      plain: "Rzędne hydrogramu jednostkowego nie zawierają całego 1 mm opadu jednostkowego.",
    },
    iuh_peak_undefined: {
      text: "Hydrogram jednostkowy chwilowy Nasha dla n = {n} zbiorników (K = {k_min} min) maleje od chwili opadu: dla n ≤ 1 nie ma szczytu po niej, więc czas do szczytu i rzędna szczytowa są nieokreślone (brak wartości).",
      plain: "Hydrogram jednostkowy chwilowy Nasha dla n ≤ 1 nie ma szczytu: czas do szczytu i rzędna szczytowa są nieokreślone.",
    },
    positions_ignored: {
      text: "{reason}; schemat ułożono automatycznie, bez podanych położeń węzłów.",
      plain: "Podanych położeń węzłów nie użyto: schemat ułożono automatycznie.",
      names: {
        reason: {
          partial: "nie ma położenia, choć inne węzły je mają",
          shared_cell: "zajmuje tę samą komórkę siatki co inny węzeł",
        },
      },
    },
    deprecated: {
      text: "{name} to nazwa przestarzała: użyj {replacement}; Hydrolog {removed_in} jej nie przyjmie.",
      plain: "Użyto przestarzałej nazwy, którą następna wersja Hydrologa usunie.",
    },
    settings_file_ignored: "Program pominął swój plik ustawień i liczył z ustawieniami domyślnymi: pliku nie da się odczytać. Zawiadom osobę, która prowadzi tę stronę.",
    assumed_utc: {
      text: "Czasy bez strefy w „{column}” ({count}) odczytano jako UTC.",
      plain: "Czasy bez strefy odczytano jako UTC.",
    },
    unknown_field: {
      text: "Pominięto pola dokumentu, których Hydrolog nie zna: {fields}. Sprawdź, czy nie ma w nich literówki.",
      plain: "Pominięto pola dokumentu, których Hydrolog nie zna.",
    },
    unit_not_read: {
      text: "Kolumna „{column}” podaje jednostkę „{declared}”, której Hydrolog nie zna: jej wartości przyjęto w {unit}.",
      plain: "Jednostki kolumny Hydrolog nie zna: jej wartości przyjęto bez przeliczenia.",
    },
    exposed_without_auth: {
      text: "Serwer słucha na {host} bez logowania: udostępniaj {url} tylko za bramką z uwierzytelnianiem.",
      plain: "Serwer słucha poza komputerem bez logowania: udostępniaj go tylko za bramką z uwierzytelnianiem.",
    },
  },
};

/**
 * Whether a notice puts a value outside a two-sided typical range of Hydrolog: the code
 * `outside_applicability`, or `outside_unverified_range` for a range to be verified
 * (`verified` false in the served `typical_ranges`).
 *
 * @param {{code?: string}|null} notice a notice of hydrolog-result/1
 * @returns {boolean} true for either code
 */
export function isRangeNotice(notice) {
  return Boolean(notice) && (notice.code === "outside_applicability" || notice.code === "outside_unverified_range");
}

/**
 * A detail value in a notice: numbers in Polish with four significant digits and no
 * trailing zeros („0,082”, not „0,08200”), lists joined.
 *
 * @param {unknown} value the value
 * @returns {string} the text
 */
export function noticeValue(value) {
  if (typeof value === "number") return auto(value).replace(/(,\d*?)0+$/, "$1").replace(/,$/, "");
  if (Array.isArray(value)) return value.map(noticeValue).join(", ");
  return String(value);
}

/**
 * A detail value with its codes named: each code `names` holds, the value or an item of a
 * list, becomes its Polish name.
 *
 * @param {Object<string, string>|undefined} names the names of the detail's codes
 * @param {unknown} value the value
 * @returns {unknown} the value with its codes named
 */
function named(names, value) {
  if (!names) return value;
  const name = (item) => (typeof item === "string" && Object.hasOwn(names, item) ? names[item] : item);
  return Array.isArray(value) ? value.map(name) : name(value);
}

/**
 * Word a notice of a result in Polish.
 *
 * @param {{level?: string, code?: string, message?: string, details?: object}} notice a
 *   notice of hydrolog-result/1
 * @returns {{text: string, english: boolean}} the sentence and whether it carries the
 *   English message
 */
export function describeNotice(notice) {
  const code = notice && notice.code;
  const own = code && Object.hasOwn(notices.codes, code) ? notices.codes[code] : null;
  const message = (notice && notice.message) || "";
  if (!own) return { text: `${message} ${common.english}`.trim(), english: true };
  const details = (notice && notice.details) || {};
  // A notice worded by its reason takes that reason's forms; an unknown reason, the code's own
  const reasons = (typeof own === "object" && own.reasons) || {};
  const entry = typeof details.reason === "string" && Object.hasOwn(reasons, details.reason) ? { ...own, ...reasons[details.reason] } : own;
  const values = { message };
  const names = (typeof entry === "object" && entry.names) || {};
  for (const [key, value] of Object.entries(details)) {
    if (value !== null && value !== undefined) values[key] = noticeValue(named(names[key], value));
  }
  const each = (typeof entry === "object" && entry.each) || {};
  for (const [key, item] of Object.entries(each)) {
    const items = details[key];
    if (!Array.isArray(items)) continue;
    const lists = Object.entries(details).filter(([, value]) => Array.isArray(value) && value.length === items.length);
    const at = (index) => Object.fromEntries(lists.map(([name, value]) => [name, noticeValue(named(names[name], value[index]))]));
    values[key] = items.map((_, index) => t(item, at(index))).join(", ");
  }
  const forms = typeof entry === "string" ? [entry] : [entry.text, ...(entry.partial || [])];
  const complete = (form) => [...form.matchAll(/\{(\w+)\}/g)].every((match) => Object.hasOwn(values, match[1]));
  const template = forms.find(complete) || (typeof entry === "object" && entry.plain) || forms[0];
  const english = template.includes("{message}");
  let text = t(template, values);
  if (english) text = `${text} ${common.english}`;
  if (Object.hasOwn(details, "node_id")) text = t(notices.node, { node_id: noticeValue(details.node_id), text });
  return { text, english };
}
