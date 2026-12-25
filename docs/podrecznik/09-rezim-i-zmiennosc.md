# 9. Reżim odpływu i jego zmienność

Reżim rzeczny (*river regime*) to powtarzający się z roku na rok rytm zasilania i odpływu rzeki: kiedy rzeka niesie
najwięcej wody, kiedy najmniej i jak wyraźne są te pory. W Polsce rytm ten kształtują przede wszystkim roztopy
(zasilanie śnieżne, niwalne) i deszcze (zasilanie deszczowe, pluwialne). Rozdział opisuje miary, którymi Hydrolog
charakteryzuje reżim: współczynniki Pardégo, typ reżimu według Dynowskiej i wskaźnik sezonowości Walsha i Lawlera, oraz
statystykę kołową terminów wezbrań i niżówek i analizę harmoniczną cyklu rocznego, które liczy
[Statystyk](https://github.com/Daldek/Statystyk). Podrozdziały 9.7 i 9.8 dotyczą stanów wody: krzywej natężenia przepływu, która zamienia stany na
przepływy, i stref stanów wody Rybczyńskiego. Ostatni, 9.9, przelicza przepływy dobowe na objętości odpływu miesięcy i
lat hydrologicznych.

Wszystkie te miary opisują przeciętny rok wielolecia albo zbiór wartości z wielu lat. Same nie rozstrzygają, czy
reżim się zmienia; do tego służą testy trendu i jednorodności z rozdziału 10.

## Dane przykładów

Przykłady korzystają z dwóch szeregów otwartych danych ČHMÚ:

- **Vidnavka – Vidnava** (0-203-1-309000): dobowe przepływy z lat hydrologicznych 1956–2025 i stany wody z lat 1991–1994
  i 2005–2025, wyeksportowane z Obserwatora do pliku `docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv`.
  To ten sam wodowskaz, na którym liczy rozdział 8: prawy dopływ Nysy Kłodzkiej, przy granicy z Polską.
- **Šumperk** (0-203-0-11705, 328 m n.p.m.): średnie dobowe temperatury powietrza z lat hydrologicznych 1991–2020, plik
  `docs/podrecznik/dane/sumperk_Tmean_dobowe_1991_2020.csv`.

Pochodzenie, polecenia eksportu i atrybucję plików podaje [`docs/podrecznik/dane/README.md`](dane/README.md). Polecenia
uruchamiamy z katalogu głównego repozytorium Hydrologa. Każde wypisuje podsumowanie wyniku; z opcją `--json` wypisuje
cały wynik jako dokument JSON.

Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, licencja CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Dane ČHMÚ zostały przetworzone.

## 9.1. Rok hydrologiczny

Statystyki przepływów w Polsce liczy się w latach hydrologicznych (*hydrological year*). Rok hydrologiczny IMGW-PIB
zaczyna się jesienią, gdy zasoby wody w zlewni (śnieg, wilgotność gleby, wody gruntowe) są najmniejsze i najbardziej
podobne z roku na rok. Dzięki temu opady zimy i wywołany nimi odpływ roztopowy należą do tego samego roku
(IMGW-PIB, opis danych hydrologicznych). Definicję, której używa Hydrolog, podaje ramka.

<!-- spec:hydrological_year -->

<a id="spec-hydrological_year"></a>

> **Rok hydrologiczny daty** · Statystyk, wzór grupy B [`hydrological_year`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Rok hydrologiczny daty: jej rok kalendarzowy, a dla listopada i grudnia rok następny. (źr. 1)
>
> **Konwencja:** Rok IMGW-PIB trwa od 1 listopada do 31 października i nosi nazwę roku kalendarzowego, w którym się kończy (2016 = 1.11.2015–31.10.2016); w ČHMÚ tak samo (Hydrologická ročenka České republiky 2010, wstęp).
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `first_month` | Pierwszy miesiąc roku hydrologicznego | 11 | mies. | (źr. 1) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, public hydrological data: hydrologia_info_ogolne.txt (file of 2020-06-23), 'rok hydrologiczny 2016 to okres od 1.11.2015 r. do 31.10.2016 r.'; 'półrocze zimowe odpowiada okresowi 1.11.2015-30.04.2016, natomiast półrocze letnie - okresowi 1.05.2016-31.10.2016' <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/hydrologia_info_ogolne.txt>
>
> Funkcja `statystyk._hydrological_year.hydrological_year`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:hydrological_year -->

W wynikach poleceń `stats` miesiące następują w kolejności roku hydrologicznego (pole `months`), a opcja
`--years` (np. `1991-2020`) wskazuje lata hydrologiczne, nazwane tak jak u IMGW-PIB.

Kalendarz roku hydrologicznego opisują jeszcze trzy proste reguły. Rok zaczyna się 1 listopada roku
kalendarzowego poprzedzającego jego nazwę:

<!-- spec:hydrological_year_start -->

<a id="spec-hydrological_year_start"></a>

> **Początek roku hydrologicznego** · Statystyk, wzór grupy B [`hydrological_year_start`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Pierwszy dzień roku hydrologicznego: 1 listopada roku kalendarzowego poprzedzającego rok jego nazwy. (źr. 1)
>
> **Konwencja:** Rok nosi nazwę roku kalendarzowego, w którym się kończy.
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `first_month` | Pierwszy miesiąc roku hydrologicznego | 11 | mies. | (źr. 1) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, public hydrological data: hydrologia_info_ogolne.txt (file of 2020-06-23), 'rok hydrologiczny 2016 to okres od 1.11.2015 r. do 31.10.2016 r.'; 'półrocze zimowe odpowiada okresowi 1.11.2015-30.04.2016, natomiast półrocze letnie - okresowi 1.05.2016-31.10.2016' <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/hydrologia_info_ogolne.txt>
>
> Funkcja `statystyk._hydrological_year.hydrological_year_start`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:hydrological_year_start -->

Rok liczy 366 dni, gdy obejmuje 29 lutego, czyli gdy jego nazwa jest rokiem przestępnym (rok
hydrologiczny 2016 ma 366 dni, choć zaczyna się w 2015 r.):

<!-- spec:days_in_hydrological_year -->

<a id="spec-days_in_hydrological_year"></a>

> **Liczba dni roku hydrologicznego** · Statystyk, wzór grupy B [`days_in_hydrological_year`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Liczba dni kalendarzowych roku hydrologicznego: 366, gdy jego nazwa jest rokiem przestępnym, w przeciwnym razie 365. (źr. 1)
>
> **Konwencja:** Rok obejmuje 29 lutego roku kalendarzowego, od którego bierze nazwę; lata przestępne kalendarza gregoriańskiego to wielokrotności 4, które nie są wielokrotnościami 100, chyba że są wielokrotnościami 400 (2000 przestępny, 2100 zwykły).
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, public hydrological data: hydrologia_info_ogolne.txt (file of 2020-06-23), 'rok hydrologiczny 2016 to okres od 1.11.2015 r. do 31.10.2016 r.'; 'półrocze zimowe odpowiada okresowi 1.11.2015-30.04.2016, natomiast półrocze letnie - okresowi 1.05.2016-31.10.2016' <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/hydrologia_info_ogolne.txt>
>
> Funkcja `statystyk._hydrological_year.days_in_hydrological_year`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:days_in_hydrological_year -->

Dni roku numeruje się od 1 listopada. Od 1 marca ta sama data ma w roku przestępnym numer o jeden
większy niż w roku zwykłym, więc numer dnia nie wskazuje daty i porównując lata, trzeba o tym
pamiętać (p. 9.9):

<!-- spec:hydrological_day_of_year -->

<a id="spec-hydrological_day_of_year"></a>

> **Numer dnia w roku hydrologicznym** · Hydrolog, wzór grupy B [`hydrological_day_of_year`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Numer dnia daty w jej roku hydrologicznym: liczba dni od 1 listopada plus jeden. (źr. 1)
>
> **Konwencja:** 1 listopada to dzień 1, a 29 lutego dzień 121; od 1 marca dni roku przestępnego mają numer o jeden większy niż w roku zwykłym (1 marca to dzień 122 albo 121, 31 października dzień 366 albo 365): numer dnia nie wskazuje daty kalendarzowej.
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `first_month` | Pierwszy miesiąc roku hydrologicznego | 11 | mies. | (źr. 1) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, public hydrological data: hydrologia_info_ogolne.txt (file of 2020-06-23), 'rok hydrologiczny 2016 to okres od 1.11.2015 r. do 31.10.2016 r.'; 'półrocze zimowe odpowiada okresowi 1.11.2015-30.04.2016, natomiast półrocze letnie - okresowi 1.05.2016-31.10.2016' <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/hydrologia_info_ogolne.txt>
>
> Funkcja `hydrolog.statistics._hydrological_year.hydrological_day_of_year`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:hydrological_day_of_year -->

Szereg dobowy Hydrolog układa na pełnym kalendarzu od pierwszej do ostatniej daty. Dzień, którego
brak w pliku albo który nie ma wartości, pozostaje pusty i niczego się za niego nie uzupełnia
([ADR-0029](../decisions/0029-station-analyses-for-obserwator.md)); obliczenia, które wymagają pełnego roku, takie jak objętości odpływu w p. 9.9, uznają rok
z takim dniem za niepełny:

<!-- spec:daily_calendar -->

<a id="spec-daily_calendar"></a>

> **Szereg na pełnym kalendarzu dobowym** · Hydrolog, wzór grupy B [`daily_calendar`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Każdy dzień od pierwszej do ostatniej daty szeregu, z jego wartością. (źr. 1)
>
> **Konwencja:** Dzień, którego daty brak w szeregu albo którego wartość to NaN, nie ma wartości (NaN); żadna wartość nie jest uzupełniana.
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0029: station analyses for Obserwator, docs/decisions/0029-station-analyses-for-obserwator.md: a day whose date is absent or whose value is empty has no value
>
> Funkcja `hydrolog.statistics._hydrological_year.on_daily_calendar`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:daily_calendar -->

**Typowe błędy.** Liczenie średnich miesięcznych i ekstremów w latach kalendarzowych i porównywanie ich z rocznikami
IMGW-PIB: wezbranie roztopowe z przełomu roku trafia wtedy do innego roku niż w roczniku. Przypisanie jesiennych
miesięcy do roku kalendarzowego zamiast do następnego roku hydrologicznego.

## 9.2. Współczynniki Pardégo

**Idea.** Średni przepływ miesiąca zależy przede wszystkim od wielkości zlewni, więc liczby z różnych rzek trudno
porównać. Współczynnik Pardégo (*Pardé coefficient*) dzieli średni przepływ miesiąca w wieloleciu przez średni przepływ
z wielolecia (Pardé 1933; BAWiki; Wrzesiński 2017). Otrzymana liczba nie ma wymiaru i pokazuje kształt rocznego rytmu
odpływu niezależnie od wielkości rzeki: wartość większa od jedności oznacza miesiąc zasobniejszy w wodę od
przeciętnego, mniejsza – uboższy. Polskie prace podają te współczynniki w procentach średniego przepływu rocznego
(Wrzesiński 2017; Perz 2019).

<!-- spec:parde_coefficients -->

<a id="spec-parde_coefficients"></a>

> **Współczynniki Pardégo: średni przepływ każdego miesiąca do średniego przepływu rocznego** · Hydrolog, specyfikacja [`parde_coefficients`](../FORMULAS.md#parde_coefficients) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> K_m = \frac{\bar{Q}_m}{\bar{Q}},\quad \bar{Q}_m = \frac{1}{n_m}\sum_{d \in m} Q_d,\quad \bar{Q} = \frac{1}{N}\sum_{d} Q_d
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $Q_d$ | `values` (ciąg) | Średni przepływ dobowy, w m³/s lub dowolnej jednostce; NaN oznacza dzień bez wartości | m³/s | [0; ∞) | nie podano w źródłach | [1,24; 522] (źr. 4) |
> | $m_d$ | `month` (ciąg) | Miesiąc kalendarzowy każdego dnia, styczeń = 1 | – | [1; 12] | nie podano w źródłach | [1; 12] (źr. 5) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $\bar{Q}_m$ | `monthly_mean` (ciąg) | Średni przepływ każdego miesiąca, od listopada do października | m³/s | [0; ∞) |
> | $\bar{Q}$ | `annual_mean` | Średni przepływ ze wszystkich dni z wartością | m³/s | (0; ∞) |
> | $K_m$ | `parde` (ciąg) | Współczynnik Pardégo każdego miesiąca, od listopada do października | – | [0; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jeden miesiąc na każdy dzień | `same_length` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | każdy miesiąc jest liczbą całkowitą, miesiącem kalendarzowym od 1 do 12 | `whole_months` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | każdy miesiąc kalendarzowy ma dzień z wartością: istnieje dwanaście średnich | `every_month_has_a_value` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | 0 < Qbar < inf: któryś dzień ma dodatni przepływ, a float64 mieści średnią i jej sumę | `positive_mean` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Konwencje**
>
> - Qbar_m to średnia z dni z wartością miesiąca kalendarzowego m w całym okresie (dni tego miesiąca ze wszystkich lat łącznie), Qbar to średnia ze wszystkich dni z wartością, tak jak średnie miesięczne i średnia roczna danego roku w IMGW-PIB: dwanaście współczynników ważonych liczbą dni ich miesięcy daje średnio jeden, a sumuje się do 12 tylko wtedy, gdy każdy miesiąc ma tyle samo dni (rok bez luk: około 11,96 przy silnym wezbraniu wiosennym); średnia z dwunastu średnich miesięcznych dawałaby sumę 12
> - dzień bez wartości (NaN) nie wchodzi do żadnej średniej; gdy luki skupiają się w niektórych miesiącach, Qbar przesuwa się ku miesiącom lepiej obserwowanym
> - miesiące wejściowe są kalendarzowe (styczeń = 1), wyniki są uporządkowane od listopada do października, według miesięcy roku hydrologicznego
> - przepływ w m³/s lub dowolnej jednostce (współczynniki są bezwymiarowe); tabele Wrzesińskiego podają je w % średniego przepływu rocznego
>
> **Założenia**
>
> - dni okresu reprezentują jego miesiące: okres kilku lat opisuje te lata, nie klimat (reżim rzek Polski określa się na podstawie 30–40 lat, Wrzesiński 2017)
>
> **Zgodność z obserwacjami według źródeł:** brak: współczynniki Pardégo opisują średni cykl roczny przepływu; ich źródła nie porównują ich z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Bundesanstalt für Wasserbau, BAWiki glossary: Parde coefficient, the quotient of the long-term mean monthly discharge and the long-term mean annual runoff <http://wiki.baw.de/en/index.php/Parde_coefficient>
> 2. Wrzesiński, D. (2017). Typologia reżimu odpływu rzek w Polsce w podejściu nadzorowanym i nienadzorowanym. Badania Fizjograficzne, Seria A, R. VIII (A68), 253-264. doi:10.14746/bfg.2017.8.19, p. 254: Dynowska's (1997) types read from the monthly flow coefficients W (miesięczne współczynniki przepływu); Table 1, p. 260, in % of the mean annual flow <https://repozytorium.amu.edu.pl/server/api/core/bitstreams/2a303457-aae6-4476-a766-985a3a4ac0b6/content>
> 3. Pardé, M. (1933). Fleuves et rivières. Armand Colin, Paris, the monthly coefficient of discharge; not opened — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. IMGW-PIB, public hydrological data: the monthly characteristics of station 150160180 Kłodzko on the Nysa Kłodzka, hydrological years 1971-2015 but 1997 (tests/fixtures/imgw_klodzko/imgw_150160180_mies_1971_2015.csv), the smallest monthly minimum 1.24 m3/s and the largest monthly maximum 522 m3/s of discharge, which bound its daily means <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
> 5. IMGW-PIB, MIES_publiczne_format.txt, the format of the public monthly files, the calendar month of a row, 1 to 12 <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
>
> Funkcja `hydrolog.statistics.regime.parde_coefficients`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:parde_coefficients -->

**Jak Hydrolog liczy średnie.** Średni przepływ miesiąca to średnia wszystkich dni tego miesiąca kalendarzowego we
wszystkich latach okresu. Średni przepływ z wielolecia to średnia wszystkich dni okresu, tak jak średni przepływ roku
u IMGW-PIB, a nie średnia dwunastu średnich miesięcznych. Dlatego suma dwunastu współczynników nie jest dokładnie
równa liczbie miesięcy: miesiące mają różną liczbę dni. Dzień bez wartości nie wchodzi do żadnej średniej, a gdy braki
skupiają się w kilku miesiącach, średnia z wielolecia przesuwa się ku miesiącom lepiej obserwowanym. Rok ucięty na
początku albo końcu zapisu i rok z mniej niż 300 dniami z wartością (`--min-year-days`) są pomijane, bo ich
miesiące przesuwałyby średnią roczną bez pozostałych (uwagi `record_cuts_years` i `short_years_left_out`,
p. 8.1); użyte lata podaje pole `hydrological_years`. Sposób, w jaki
polecenie `stats regime` układa szereg dobowy na kalendarzu, opisuje ramka:

<!-- spec:flow_regime_of_a_daily_series -->

<a id="spec-flow_regime_of_a_daily_series"></a>

> **Reżim odpływu szeregu dobowego** · Hydrolog, wzór grupy B [`flow_regime_of_a_daily_series`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Miesiąc kalendarzowy każdej daty; współczynniki Pardégo, udział wiosenny i typ reżimu szeregu według Dynowskiej (specyfikacje `parde_coefficients`, `spring_share`, `dynowska_regime_type`), wskaźnik Walsha i Lawlera objętości miesięcznych (średnie razy liczba dni miesiąca, luty 28,25 dnia) oraz pierwszy i ostatni rok hydrologiczny z wartością i liczba takich lat (źr. 1)
>
> **Konwencja:** miesiące kalendarza gregoriańskiego; listy od listopada do października; dzień bez wartości (NaN) jest pomijany; rok hydrologiczny trwa od listopada do października i nosi numer roku, w którym się kończy (IMGW-PIB); średnie dotyczą okresu całych lat, w którym każdy miesiąc liczy się tak samo często, dlatego rok bez wartości rocznych (`days_of_usable_years`) jest pomijany
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $d_{II}$ | `february_days` | Liczba dni lutego w roku średnim | 113/4 | d | (źr. 2) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), point 1: the result of stats regime
> 2. Hydrolog, ADR-0031 (2026), restated in ADR-0063, February of the mean year of 1901-2099, in which every fourth year is a leap year: 28 + 1/4 days, so the twelve months make 365.25 days; the other months have their days of a common year
>
> Funkcja `hydrolog.statistics.regime.flow_regime`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:flow_regime_of_a_daily_series -->

**Udział wiosenny.** Obok współczynników Hydrolog podaje udział marca i kwietnia w objętości odpływu przeciętnego
roku. To wskaźnik opisowy przyjęty w Hydrologu ([ADR-0031](../decisions/0031-regime-seasonality-harmonics-sens-slope-and-baseflow.md)), nie wielkość z literatury. Przydaje się przy porównywaniu
rzek z wyraźnym wezbraniem roztopowym.

<!-- spec:spring_share -->

<a id="spec-spring_share"></a>

> **Udział marca i kwietnia w rocznej objętości średnich przepływów miesięcznych** · Hydrolog, specyfikacja [`spring_share`](../FORMULAS.md#spring_share) · wersja wzoru 1 · status: **sprawdzony tylko wyroczniami** (`oracle only`)
>
> $$
> s = \frac{V_{III} + V_{IV}}{\sum_{m} V_m},\quad V_m = \bar{Q}_m\,d_m
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $\bar{Q}_m$ | `monthly_mean` (ciąg) | Średni przepływ każdego miesiąca, od listopada do października | m³/s | [0; ∞) | nie podano w źródłach | [2,67; 58,9] (źr. 2) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $s$ | `spring_share` | Udział marca i kwietnia w objętości rocznej, od 0 do 1 | – | [0; 1] |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | 0 < sum(V_m) < inf: któryś miesiąc ma dodatnią średnią, a float64 mieści objętości | `positive_volume` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $d_{II}$ | `february_days` | Liczba dni lutego w roku średnim | 113/4 | d | (źr. 3) |
>
> **Konwencje**
>
> - objętości to wieloletnie średnie miesięczne pomnożone przez liczbę dni miesiąca, luty 28,25 dnia (rok średni 365,25 dnia), a nie przez dni lat okresu
> - dane wejściowe są uporządkowane od listopada do października, jak wyniki `parde_coefficients`; marzec i kwiecień są piątym i szóstym miesiącem
> - objętości w m³/s razy dni, jednostce, która w udziale się skraca
>
> **Zgodność z obserwacjami według źródeł:** brak: opisowy wskaźnik reżimu przyjęty w Hydrologu (ADR-0031)
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 1: spring_share, the March-April share of the annual volume, the monthly means times the days of the month
> 2. IMGW-PIB, public hydrological data: the monthly characteristics of station 150160180 Kłodzko on the Nysa Kłodzka, hydrological years 1971-2015 but 1997 (tests/fixtures/imgw_klodzko/imgw_150160180_mies_1971_2015.csv), the monthly means of discharge, 2.67 to 58.9 m3/s <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
> 3. Hydrolog, ADR-0031 (2026), restated in ADR-0063, February of the mean year of 1901-2099, in which every fourth year is a leap year: 28 + 1/4 days, so the twelve months make 365.25 days; the other months have their days of a common year
>
> Funkcja `hydrolog.statistics.regime.spring_share`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:spring_share -->

**Zakres stosowania.** Współczynniki opisują przeciętny rok wielolecia, więc mają sens dla okresu na tyle długiego,
by uśrednić lata mokre i suche; polskie opracowania liczą je z kilkudziesięciu lat (Wrzesiński 2017). Kilka lat
opisuje tylko te lata, a nie reżim rzeki. Polecenie `stats regime` wymaga wartości w każdym miesiącu kalendarzowym,
a dla okresu krótszego od zalecanego zgłasza uwagę `short_reference_period`.

**Typowe zastosowania.** Porównanie rzek i regionów (mapy typów reżimu), klasyfikacja typu reżimu (p. 9.3), ocena
zmian rytmu odpływu między okresami, wskazanie miesięcy krytycznych dla poboru wody, żeglugi czy energetyki wodnej.

**Typowe błędy.** Porównywanie współczynników z różnych okresów bez podania okresów. Mieszanie procentów i ułamków.
Porównywanie z publikacjami współczynników liczonych od średniej dwunastu miesięcy, a nie od średniej wszystkich dni.
Okres z długą przerwą w danych bez sprawdzenia, które miesiące ta przerwa objęła.

### Przykład: reżim Vidnavki w Vidnavie w czterech okresach

```bash
hydrolog stats regime --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --years 1956-1985
hydrolog stats regime --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --years 1971-2015
hydrolog stats regime --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --years 1991-2020
hydrolog stats regime --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --years 1956-2025
```

Współczynniki Pardégo (pole `parde`), średni przepływ z wielolecia (`annual_mean`), udział marca i kwietnia
(`spring_share`) i wskaźnik sezonowości (`seasonality_index`, p. 9.4):

| Okres | XI | XII | I | II | III | IV | V | VI | VII | VIII | IX | X | $\bar Q$ [m³/s] | udział III–IV | SI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1956–1985 | 0,668 | 0,765 | 0,691 | 0,692 | 1,024 | 1,527 | 1,436 | 1,238 | 1,340 | 1,250 | 0,736 | 0,612 | 1,880 | 0,212 | 0,311 |
| 1971–2015 | 0,661 | 0,707 | 0,692 | 0,728 | 1,176 | 1,530 | 1,315 | 1,264 | 1,400 | 1,040 | 0,834 | 0,639 | 1,736 | 0,225 | 0,296 |
| 1991–2020 | 0,634 | 0,604 | 0,649 | 0,761 | 1,251 | 1,588 | 1,367 | 1,318 | 1,441 | 0,724 | 0,897 | 0,760 | 1,650 | 0,237 | 0,333 |
| 1956–2025 | 0,659 | 0,703 | 0,681 | 0,749 | 1,108 | 1,545 | 1,370 | 1,270 | 1,308 | 1,009 | 0,908 | 0,680 | 1,719 | 0,221 | 0,276 |

**Jak czytać wynik.** W każdym okresie rok ma dwa maksima: kwietniowe, z roztopów, i lipcowe, z deszczów, a najuboższe
są miesiące od października do lutego. Zmieniły się szczegóły: w latach 1991–2020 marzec jest zasobniejszy niż w latach
1956–1985 (1,251 wobec 1,024), a sierpień znacznie uboższy (0,724 wobec 1,250). Średni przepływ z wielolecia zmalał o
12 % (z 1,880 do 1,650 m³/s); współczynniki tego nie pokazują, bo dzieli się przez niego. Czy jest to trwała zmiana, czy
wynik kilku nietypowych lat, rozstrzygają testy z rozdziału 10. Przyczyn trzeba szukać w danych klimatycznych i w
historii zlewni; współczynniki ich nie wskazują.

## 9.3. Typy reżimu według Dynowskiej

**Idea i historia.** Dynowska (1997) podzieliła rzeki Polski na pięć typów reżimu według udziału zasilania śnieżnego
i deszczowego: trzy typy niwalne (słabo, średnio i silnie wykształcony), typ niwalno-pluwialny i typ
pluwialno-niwalny. Typy niwalne różnią się wielkością wezbrania roztopowego, czyli współczynnikiem Pardégo miesiąca
wiosennego. Typ niwalno-pluwialny ma ponadto wyraźny wzrost przepływu latem, a typ pluwialno-niwalny – miesiąc letni
co najmniej prawie tak zasobny jak wiosenny. Arkusza Atlasu Rzeczypospolitej Polskiej z tą klasyfikacją nie ma w
otwartym dostępie; jej kryteria przytaczają Wrzesiński (2017, s. 255; 2018, s. 250) i Perz (2019, s. 79). Nie należy
jej mylić ze starszą typologią Dynowskiej (1971), która wyróżnia trzy typy główne (reżim wyrównany, umiarkowany i
niewyrównany) i 13 podtypów według zmienności przepływu, rodzaju zasilania i pory wezbrań (Wrzesiński 2017,
s. 253–254).

<!-- spec:dynowska_regime_type -->

<a id="spec-dynowska_regime_type"></a>

> **Typ reżimu odpływu rzeki polskiej według Dynowskiej ze współczynników Pardégo** · Hydrolog, specyfikacja [`dynowska_regime_type`](../FORMULAS.md#dynowska_regime_type) · wersja wzoru 2 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> S = \max(K_{III}, K_{IV}),\ L = \max(K_{VI}, K_{VII}, K_{VIII});\ \text{typ} = \begin{cases} 5 & L \ge \max(1{,}00,\ 0{,}95\,S) \\ 4 & L \ge 1{,}00 \\ 1 & S \le 1{,}30 \\ 2 & S \le 1{,}80 \\ 3 & \text{w pozostałych przypadkach} \end{cases}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $K_m$ | `parde` (ciąg) | Współczynniki Pardégo miesięcy od listopada do października | – | [0; ∞) | nie podano w źródłach | [0,224; 2,819] (źr. 6) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | – | `code` (liczba całkowita) | 1 niwalny słabo wykształcony; 2 niwalny średnio wykształcony; 3 niwalny silnie wykształcony; 4 niwalno-pluwialny; 5 pluwialno-niwalny | – | [1; 5] |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $S_1$ | `weakly_nival` | Górna granica współczynnika miesiąca wiosennego w reżimie niwalnym słabo wykształconym | 13/10 | – | (źr. 1) |
> | $S_2$ | `moderately_nival` | Górna granica współczynnika miesiąca wiosennego w reżimie niwalnym średnio wykształconym | 9/5 | – | (źr. 1) |
> | $L_1$ | `summer_rise` | Najmniejszy współczynnik miesiąca letniego w reżimie niwalno-pluwialnym | 1 | – | (źr. 1) |
> | $r$ | `nearly_equal` | Najmniejszy stosunek współczynnika miesiąca letniego do wiosennego uznawany za „prawie równy” | 19/20 | – | (źr. 5) |
>
> **Konwencje**
>
> - współczynniki to współczynniki Pardégo miesięcy od listopada do października, np. 1,30 dla 130 % średniego przepływu rocznego
> - miesiąc wiosenny to większy z marca i kwietnia (Perz 2019, s. 79), miesiąc letni to największy z miesięcy od czerwca do sierpnia (interpretacja Hydrologa); przy równych współczynnikach wybiera się wcześniejszy miesiąc
> - typy są badane w kolejności 5, 4, potem od 1 do 3: „wyższy lub prawie równy” oznacza co najmniej 0,95 współczynnika wiosennego (interpretacja Hydrologa, żadne źródło nie podaje liczby) i co najmniej 100 %, jak letni wzrost typu 4 (interpretacja Hydrologa, żadne źródło nie wymaga tego dla typu 5): bez miesiąca powyżej średniego przepływu nie ma letniego wezbrania; warunek rozstrzyga tylko przy wiośnie poniżej 1,053; podane w źródłach „na ogół 130-180 %” dla typów 4 i 5 nie jest sprawdzane
> - granice domknięte tak, jak je formułują źródła: „co najwyżej 130 %” to typ 1, „powyżej 180 %” typ 3, więc 180 % to typ 2, „co najmniej 100 %” typ 4; granice porównuje się jako liczby zmiennoprzecinkowe 1,3, 1,8 i 1,0, a miesiąc letni z liczbą zmiennoprzecinkową 0,95 razy wiosenny, dzięki czemu każdy przypadek równości z granicą, drukowany z trzema miejscami po przecinku, pozostaje w swojej klasie
>
> **Założenia**
>
> - współczynniki opisują długi okres, w źródłach od 30 do 40 lat; typ z kilku lat lub ze współczynników bliskich granicy jest niepewny: czerwiec w Kłodzku w latach 1971-2015 leży 0,05 % powyżej 100 % (przypadek Perza)
> - dwie klasyfikacje Wrzesińskiego tych samych 516 posterunków z lat 1971-2010 liczą 24 (2017) i 33 (2018) rzeki o reżimie pluwialno-niwalnym: interpretacja „prawie równego” nie jest ustalona także w źródłach
>
> **Zgodność z obserwacjami według źródeł:** brak: typologia; Wrzesiński (2017, 2018) sklasyfikował według niej 516 posterunków z lat 1971-2010, a Perz (2019) rzeki Kotliny Kłodzkiej, bez miary zgodności
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Wrzesiński, D. (2017). Typologia reżimu odpływu rzek w Polsce w podejściu nadzorowanym i nienadzorowanym. Badania Fizjograficzne, Seria A, R. VIII (A68), 253-264. doi:10.14746/bfg.2017.8.19, p. 255: Dynowska's (1997) five types: the spring month's mean flow at most 130 % of the mean annual flow (1), 130-180 % (2), above 180 % (3); as a rule 130-180 % with a summer rise of at least 100 % (4); the summer month's mean flow higher than or nearly equal to the spring month's (5) <https://repozytorium.amu.edu.pl/server/api/core/bitstreams/2a303457-aae6-4476-a766-985a3a4ac0b6/content>
> 2. Wrzesiński, D. (2018). Typologia reżimu odpływu rzek w Polsce w różnych fazach oscylacji północnoatlantyckiej. Badania Fizjograficzne, Seria A, 9 (A69), 249-261. doi:10.14746/bfg.2018.9.19, p. 250: the five types in the words of Wrzesiński (2017, p. 255); Table 1, pp. 253-254: the mean coefficients of each type, 516 gauges, 1971-2010 <https://pressto.amu.edu.pl/index.php/bfg/article/download/24472/22684/50308>
> 3. Perz, A. (2019). Cechy reżimu odpływu rzek Kotliny Kłodzkiej. Badania Fizjograficzne, Seria A, 10 (A70), 65-83. doi:10.14746/bfg.2019.10.6, p. 79: Dynowska's criteria, 130-180 % and at least 100 % of the mean annual flow, the spring month March or April (marzec-kwiecień) <https://pressto.amu.edu.pl/index.php/bfg/article/download/23873/22299/>
> 4. Dynowska, I. (1997). Reżim odpływu rzecznego. In: Atlas Rzeczypospolitej Polskiej. Główny Geodeta Kraju, Warszawa, the five types of the river regime; not opened: as Wrzesiński (2017, 2018) and Perz (2019) quote them — *źródło niedostępne publicznie (dostarczone przez autora)*
> 5. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 1: where the sources name no month and no number, the spring month is the larger of March and April, the summer month the largest of June to August and 'nearly equal' at least 0.95 of the spring coefficient (the mockup's REGIME_RULE)
> 6. Wrzesiński, D. (2017). Typologia reżimu odpływu rzek w Polsce w podejściu nadzorowanym i nienadzorowanym. Badania Fizjograficzne, Seria A, R. VIII (A68), 253-264. doi:10.14746/bfg.2017.8.19, Table 1, p. 260: the smallest coefficient 22.4 % (February, type 5) and the largest 281.9 % (March, type 3) of 516 gauges, 1971-2010 <https://repozytorium.amu.edu.pl/server/api/core/bitstreams/2a303457-aae6-4476-a766-985a3a4ac0b6/content>
>
> Funkcja `hydrolog.statistics.regime.dynowska_regime_type`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:dynowska_regime_type -->

**Co Hydrolog dopowiada do źródeł.** Źródła nie mówią jednoznacznie, który miesiąc jest „wiosenny”, a który „letni”,
nie podają liczby dla słów „prawie równy” i nie ustalają kolejności sprawdzania kryteriów. Hydrolog przyjmuje własne
odczytanie ([ADR-0031](../decisions/0031-regime-seasonality-harmonics-sens-slope-and-baseflow.md), [ADR-0063](../decisions/0063-the-station-statistics-by-specs.md)), opisane w ramce: miesiąc wiosenny to większy z marca i kwietnia, miesiąc letni –
największy z czerwca, lipca i sierpnia, a kryteria są sprawdzane od typu pluwialno-niwalnego, który wymaga też lata
co najmniej równego średniemu przepływowi rocznemu (1,00). Zastrzeżenia „na ogół”
w opisie typów niwalno-pluwialnego i pluwialno-niwalnego Hydrolog nie sprawdza. Pole `regime_type.criteria` wyniku
pokazuje, które miesiące i które współczynniki zdecydowały o typie. Gdyby arkusz Atlasu rozstrzygał te kwestie
inaczej, typ niektórych rzek się zmieni; to otwarta kwestia źródłowa.

**Interpretacja.** Typ jest skrótem współczynników. Podawaj go zawsze razem z nimi: gdy współczynnik leży blisko
progu klasyfikacji, typ zależy od zaokrągleń danych i od wyboru lat.

### Przykład: typ reżimu Vidnavki w Vidnavie

Te same cztery wywołania `stats regime` co w p. 9.2 (pole `regime_type`):

| Okres | Miesiąc wiosenny | Współczynnik | Miesiąc letni | Współczynnik | Typ |
|---|---|---|---|---|---|
| 1956–1985 | IV | 1,527 | VII | 1,340 | 4 – niwalno-pluwialny |
| 1971–2015 | IV | 1,530 | VII | 1,400 | 4 – niwalno-pluwialny |
| 1991–2020 | IV | 1,588 | VII | 1,441 | 4 – niwalno-pluwialny |
| 1956–2025 | IV | 1,545 | VII | 1,308 | 4 – niwalno-pluwialny |

Typ jest ten sam we wszystkich okresach i nie zależy od zaokrągleń: współczynnik lipca leży daleko powyżej progu
wzrostu letniego (1,00), a zarazem poniżej 0,95 współczynnika kwietnia, od którego zaczyna się typ pluwialno-niwalny.
W latach 1991–2020 stosunek obu wynosi 0,91, więc ta druga granica jest bliżej. Gdy któryś współczynnik leży przy progu,
typ potrafi się zmienić z okresu na okres, choć kształt rocznego rytmu zmienia się stopniowo; sama zmiana typu nie
dowodzi wtedy zmiany reżimu. Perz (2019, s. 79) zalicza do typu niwalno-pluwialnego także pobliską Nysę Kłodzką poniżej
Międzylesia.

## 9.4. Wskaźnik sezonowości Walsha i Lawlera

**Idea.** Wskaźnik sezonowości (*seasonality index*, SI) opisuje jedną liczbą, jak nierówno rozkłada się objętość
roczna na miesiące. Walsh i Lawler (1981) zaproponowali go dla opadów (rozdział 11; dla opadu liczy go Meteorolog); Hydrolog
stosuje ten sam wzór do miesięcznych objętości odpływu przeciętnego roku ([ADR-0031](../decisions/0031-regime-seasonality-harmonics-sens-slope-and-baseflow.md)). Wskaźnik jest najmniejszy, gdy
wszystkie miesiące są równe, a największy, gdy całość przypada na jeden miesiąc (zakres w ramce).

<!-- spec:seasonality_index -->

<a id="spec-seasonality_index"></a>

> **Wskaźnik sezonowości Walsha i Lawlera z dwunastu sum miesięcznych** · Hydrolog, specyfikacja [`seasonality_index`](../FORMULAS.md#seasonality_index) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> \mathrm{SI} = \frac{1}{R}\sum_{n=1}^{12}\left|x_n - \frac{R}{12}\right|,\quad R = \sum_{n=1}^{12} x_n
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x_n$ | `monthly_mm` (ciąg) | Dwanaście sum miesięcznych w dowolnej kolejności: opadu lub objętości odpływu w dowolnej jednostce (wskaźnik jest bezwymiarowy) | mm | [0; ∞) | nie podano w źródłach | [0,4; 295] (źr. 4) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $\mathrm{SI}$ | `si` | Wskaźnik: 0 dla równych miesięcy, 11/6 dla jednego miesiąca z opadem | – | [0; 1,8333333333333333] |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | suma dwunastu miesięcy jest dodatnia | `a_positive_total` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Konwencje**
>
> - obliczany jako suma \|x_n / R - 1/12\|, równa wartości wzoru bez R/12, które dla subnormalnego R ulega niedomiarowi
> - `flow_regime` podaje objętości miesięczne szeregu przepływów; suma równa 0 nie ma wskaźnika
>
> **Zgodność z obserwacjami według źródeł:** brak: wskaźnik sum miesięcznych
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Sumner, G., Homar, V. and Ramis, C. (2001). Precipitation seasonality in eastern and southern coastal Spain. International Journal of Climatology 21, 219-247, eq. 1, p. 225: SI = (1/R) sum \|x_n - R/12\|, R the annual total; 0 when every month has the same total, 1.83 when one month has all of it
> 2. Zambrano-Bigiarini, M. hydroTSM: time series management and analysis for hydrological modelling, R package (CRAN), si(): the seasonality index of Walsh and Lawler (1981), from 0 to 1.83 <https://cran.r-project.org/package=hydroTSM>
> 3. Walsh, R. P. D. and Lawler, D. M. (1981). Rainfall seasonality: description, spatial patterns and change through time. Weather 36(7), 201-208, the index; not opened here: as Sumner et al. (2001) and hydroTSM print it — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. Hydrolog's test fixture tests/fixtures/warszawa_okecie_1991_2020.csv.gz: the daily data of IMGW-PIB's synop station Warszawa-Okęcie (352200375), 1991-2020, the monthly sums of 1991-2020: 0.4 to 295.0 mm
>
> Funkcja `hydrolog.statistics.regime.seasonality_index`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:seasonality_index -->

**Jak czytać.** Klasy Walsha i Lawlera (`si_class`, rozdział 11) opisano dla opadów, dlatego dla odpływu Hydrolog
podaje tylko liczbę. Wskaźnik policzony z miesięcy przeciętnego roku jest mniejszy od średniej wskaźników
poszczególnych lat, bo uśrednianie wygładza różnice między latami (Sumner i in. 2001); `stats regime` podaje ten
pierwszy.

**Przykład.** Wskaźniki z tabeli w p. 9.2: 0,311 w latach 1956–1985, 0,333 w latach 1991–2020 i 0,276 w całym zapisie.
Najdłuższy okres ma wskaźnik najmniejszy, bo uśrednia miesiące obu trzydziestoleci, w których inne miesiące były
zasobne (sierpień i marzec). SI mówi, jak nierówny jest rozkład odpływu w roku, ale nie mówi, kiedy przypadają miesiące
zasobne; czytaj go razem ze współczynnikami Pardégo.

## 9.5. Sezonowość wezbrań i niżówek: statystyka kołowa

**Idea.** Kalendarz jest kołem: koniec grudnia sąsiaduje z początkiem stycznia. Zwykła średnia numerów dni zawodzi:
maksimum z 30 grudnia i maksimum z 2 stycznia dają „średni termin” na początku lipca. Statystyka kołowa (*circular
statistics*) zamienia każdą datę na kąt na okręgu roku i uśrednia wektory jednostkowe. Kierunek wektora średniego
wskazuje średni termin, a jego długość $r$ – koncentrację (skupienie) terminów: od zera, gdy terminy rozkładają się
równomiernie w roku, do jedności, gdy wszystkie przypadają na ten sam dzień (Bayliss i Jones 1993; Burn 1997; Robson
i Reed 1999; Hall i Blöschl 2018).

<!-- spec:circular_mean -->

<a id="spec-circular_mean"></a>

> **Średni kierunek i koncentracja terminów na okręgach ich lat (Bayliss i Jones)** · Statystyk, specyfikacja [`circular_mean`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#circular_mean) · wersja wzoru 1 · status: **sprawdzony tylko wyroczniami** (`oracle only`)
>
> $$
> \theta_i = \frac{2\pi t_i}{L_i},\quad \bar{x} = \frac{1}{n}\sum_i \cos\theta_i,\quad \bar{y} = \frac{1}{n}\sum_i \sin\theta_i,\quad f = \frac{\operatorname{atan2}(\bar{y}, \bar{x}) \bmod 2\pi}{2\pi},\quad r = \sqrt{\bar{x}^2 + \bar{y}^2}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $t_i$ | `elapsed_days` (ciąg) | Czas każdej daty od początku jej roku: dzień roku minus połowa, czyli środek dnia | d | [0; ∞) | nie podano w źródłach | [2,5; 336,5] (źr. 5) |
> | $L_i$ | `year_days` (ciąg) | Długość roku każdej daty, w jednostce terminów | d | (0; ∞) | nie podano w źródłach | [365; 366] (źr. 6) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $f$ | `mean_fraction` | Kierunek średniego wektora jako ułamek roku | – | [0; 1] |
> | $r$ | `concentration` | Długość średniego wektora: 1 dla jednego terminu, bliska 0, gdy terminy rozkładają się na cały rok | – | [0; 1] |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jedna długość roku na każdy termin | `same_length` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 2) |
> | 0 <= t_i < L_i: każdy termin leży w swoim roku | `within_its_year` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 2) |
>
> **Konwencje**
>
> - terminy i długości ich lat w jednej jednostce czasu, w dniach dla dat; kąt 2 pi t / L terminu t liczonego od początku jego roku o długości L
> - dla dat t to dzień roku minus połowa, czyli środek dnia, a L to 365 lub 366 (ADJUST u Baylissa i Jonesa, w FEH nr dnia - 0,5); Hall i Blöschl (2018) przyjmują sam dzień, D 2 pi / m_i
> - średni kierunek atan2(ybar, xbar) sprowadzony do [0, 2 pi): Bayliss i Jones oraz FEH dodają pi lub 2 pi do arctan(ybar / xbar) zależnie od znaków, co daje ten sam kąt; przy xbar = ybar = 0 kierunek jest nieokreślony (Hall i Blöschl), a wzór daje 0, tak jak scipy.stats.circmean
> - w pobliżu r = 0 kierunek jest źle uwarunkowany: przesuwa go zaokrąglenie; średnią należy odczytywać razem z r (Bayliss i Jones, rozdz. 3.3; FEH)
>
> **Założenia**
>
> - terminy są datami niezależnych zdarzeń, jednego ekstremum rocznego na rok; Hall i Blöschl zachowują stacje, w których test Rayleigha odrzuca równomierny rozkład dat, czego Statystyk nie oblicza
>
> **Zgodność z obserwacjami według źródeł:** brak: opis terminów wezbrań; Bayliss i Jones (1992) oraz FEH przedstawiają go na mapach dla rzek brytyjskich, Hall i Blöschl (2018) dla Europy
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Bayliss, A.C. and Jones, R.C. (1992). The peaks-over-threshold database at the Institute of Hydrology. Report to MAFF, Institute of Hydrology, Wallingford, March 1992 (published as IH Report No. 121, 1993), section 3.2, pp. 18-19: theta_i = day 2 pi / LENYR - ADJUST with ADJUST = (1/2)(2 pi / 365) for the middle of the day, LENYR 365 or 366; xbar, ybar the means of cos and sin; tan(thetabar) = ybar / xbar with pi or 2 pi added by their signs; MPD = thetabar 365 / (2 pi) + 0.5; section 3.3, p. 21: r = sqrt(xbar^2 + ybar^2), MPD less meaningful when r is close to zero <https://nora.nerc.ac.uk/id/eprint/14407/>
> 2. Robson, A. and Reed, D. (1999). Flood Estimation Handbook, Volume 3: Statistical procedures for flood frequency estimation. Institute of Hydrology, Wallingford, Additional Note 16.1, pp. 177-179: theta = (day no. - 0.5) 2 pi / LENYR, LENYR 365 or 366, the 0.5 for the middle of the day; XFLOOD and YFLOOD the means of cos theta and sin theta; thetabar by their quadrant, r their length; when r is small the direction is less meaningful <https://www.ceh.ac.uk/sites/default/files/2021-11/Flood-Estimation-Handbook-3-Statistical-Procedures-For-Flood-Frequency-Estimation_Alice-Robson_Duncan-Reed.pdf>
> 3. Hall, J. and Blöschl, G. (2018). Spatial patterns and characteristics of flood seasonality in Europe. Hydrology and Earth System Sciences 22, 3883-3901, eqs. 1-5: theta_i = D_i 2 pi / m_i (D_i = 1 on 1 January, m_i 365 or 366); the mean date by the quadrant rules times m / (2 pi), m the mean number of days per year, undefined for xbar = ybar = 0; R = sqrt(xbar^2 + ybar^2) <https://hess.copernicus.org/articles/22/3883/2018/hess-22-3883-2018.pdf>
> 4. Burn, D.H. (1997). Catchment similarity for regional flood frequency analysis using seasonality measures. Journal of Hydrology 202, 212-230, the seasonality measures of flood dates; not opened — *źródło niedostępne publicznie (dostarczone przez autora)*
> 5. IMGW-PIB, public hydrological data: the half-year characteristics of discharge at station 150160180 Kłodzko on the Nysa Kłodzka, hydrological years 1971-2015 but 1997, the dates of the 44 annual maxima, the larger of the half-year maxima: days 3 to 337 of their calendar years <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
> 6. Robson, A. and Reed, D. (1999). Flood Estimation Handbook, Volume 3: Statistical procedures for flood frequency estimation. Institute of Hydrology, Wallingford, Additional Note 16.1: LENYR, 365 or 366 days <https://www.ceh.ac.uk/sites/default/files/2021-11/Flood-Estimation-Handbook-3-Statistical-Procedures-For-Flood-Frequency-Estimation_Alice-Robson_Duncan-Reed.pdf>
>
> Funkcja `statystyk.seasonality.circular_mean`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:circular_mean -->

**Które daty.** Sezonowość liczy polecenie `statystyk series seasonality`. Z szeregu dobowego bierze maksimum (albo
minimum) każdego roku hydrologicznego, który się liczy, datowane pierwszym dniem, w którym wystąpiło (ramka
[`annual_extremes`](07-przeplywy-maksymalne.md#spec-annual_extremes)). Liczy się rok z wartością w co najmniej 300 dniach
(`--min-year-days`), nieucięty na końcach zapisu. Rok pominięty podają uwagi `short_years_left_out` i `record_cuts_years`,
a użyty rok z brakami `years_with_missing_days` (rozdział 7, p. 7.2). Z pliku półrocznego IMGW-PIB (`--half-year-file`)
polecenie bierze opublikowane ekstrema półroczy, które IMGW-PIB wyznacza ze wszystkich obserwacji, a nie z wartości
dobowych:

<!-- spec:extremes_of_half_years -->

<a id="spec-extremes_of_half_years"></a>

> **Ekstrema roczne z ekstremów półroczy** · Statystyk, wzór grupy B [`extremes_of_half_years`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Maksimum roczne według IMGW-PIB, czyli większe z maksimów półrocznych (zimowe, gdy są równe), lub minimum, czyli mniejsze z minimów, z datą ekstremum tego półrocza (źr. 1)
>
> **Konwencja:** rok bez obu półroczy nie ma ekstremum; rok, którego ekstremum nie ma daty, jest pomijany i wymieniany
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, Rocznik Hydrologiczny 2022 and hydrologia_info_ogolne.txt of the public data, the winter half-year 1 November to 30 April, the summer one 1 May to 31 October; the hydrological year named after the year of its end; no characteristic for a period with a break in the observations <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
>
> Funkcja `statystyk.seasonality.half_year_extremes`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:extremes_of_half_years -->

Kąt każdej daty liczy się na roku kalendarzowym, do którego data należy, a udziały półroczy – według półroczy roku
hydrologicznego:

<!-- spec:circular_mean_of_dates -->

<a id="spec-circular_mean_of_dates"></a>

> **Średni termin i koncentracja dat** · Statystyk, wzór grupy B [`circular_mean_of_dates`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Czas każdej daty, czyli jej dzień roku kalendarzowego (1 = 1 stycznia) minus połowa, i długość jej roku, 365 lub 366 dni; ich `circular_mean`; średni dzień 365,25 f + 0,5 i jego MM-DD w roku zwykłym 2001 (źr. 1)
>
> **Konwencja:** lata przestępne według reguły gregoriańskiej; kierunek przeliczany z powrotem na dzień w roku średnim 365,25 dnia (m u Halla i Blöschla; Bayliss i Jones przyjmują 365, co pod koniec roku daje termin wcześniejszy nawet o ćwierć dnia); data średniego dnia zaokrąglana funkcją round Pythona (połowa do dnia parzystego), dzień powyżej 365 przypada na 31 grudnia; daty wyłącznie z lat przestępnych, od 1 marca do 31 sierpnia, wracają o dzień późniejsze (1 marca 2024 r. jako 03-02), bo numer dnia w roku o 366 dniach odczytuje się w roku zwykłym
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $m$ | `mean_year_days` | Średnia liczba dni w roku | 1461/4 | d | (źr. 2) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Bayliss, A.C. and Jones, R.C. (1992). The peaks-over-threshold database at the Institute of Hydrology. Report to MAFF, Institute of Hydrology, Wallingford, March 1992 (published as IH Report No. 121, 1993), section 3.2, pp. 18-19: theta_i = day 2 pi / LENYR - ADJUST with ADJUST = (1/2)(2 pi / 365) for the middle of the day, LENYR 365 or 366; xbar, ybar the means of cos and sin; tan(thetabar) = ybar / xbar with pi or 2 pi added by their signs; MPD = thetabar 365 / (2 pi) + 0.5; section 3.3, p. 21: r = sqrt(xbar^2 + ybar^2), MPD less meaningful when r is close to zero <https://nora.nerc.ac.uk/id/eprint/14407/>
> 2. Hall, J. and Blöschl, G. (2018). Spatial patterns and characteristics of flood seasonality in Europe. Hydrology and Earth System Sciences 22, 3883-3901, eq. 2: m, the mean number of days per year, taken as 365.25, the mean of 1901-2099; Bayliss and Jones (1992, p. 19) take 365 <https://hess.copernicus.org/articles/22/3883/2018/hess-22-3883-2018.pdf>
>
> Funkcja `statystyk.seasonality.circular_mean_date`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:circular_mean_of_dates -->

<!-- spec:seasonality_of_extremes -->

<a id="spec-seasonality_of_extremes"></a>

> **Sezonowość ekstremów rocznych** · Statystyk, wzór grupy B [`seasonality_of_extremes`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Kołowy średni termin i koncentracja datowanych ekstremów rocznych oraz ich udziały w półroczu zimowym (listopad–kwiecień) i letnim (maj–październik) (źr. 1)
>
> **Konwencja:** półrocza IMGW-PIB według miesiąca kalendarzowego każdej daty
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, Rocznik Hydrologiczny 2022 and hydrologia_info_ogolne.txt of the public data, the winter half-year 1 November to 30 April, the summer one 1 May to 31 October; the hydrological year named after the year of its end; no characteristic for a period with a break in the observations <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
>
> Funkcja `statystyk.seasonality.extreme_seasonality`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:seasonality_of_extremes -->

**Założenia i zakres.** Jedno ekstremum na rok i niezależne zdarzenia. Przy małym $r$ średni termin traci sens:
gdy wezbrania mają dwie pory, średni kierunek może wskazać miesiąc, w którym wezbrań prawie nie ma. Hall i Blöschl
(2018) analizują tylko stacje, na których test Rayleigha odrzuca równomierny rozkład terminów; Statystyk tego testu nie
liczy. Maksimum z przepływów dobowych (średnich z doby) jest zwykle niższe od maksimum IMGW-PIB wyznaczonego ze
wszystkich obserwacji i może wystąpić innego dnia (rozdział 8).

**Typowe błędy.** Średnia arytmetyczna numerów dni. Podawanie średniego terminu bez koncentracji $r$. Wybieranie
maksimów w latach kalendarzowych, gdy wezbrania zimowe przechodzą przez przełom roku.

### Przykład: terminy maksimów i minimów rocznych w Vidnavie

```bash
statystyk series seasonality --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --parameter Q --statistic max
statystyk series seasonality --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --parameter Q --statistic min
```

| Wielkość (pole wyniku) | Maksima roczne | Minima roczne |
|---|---|---|
| Liczba lat (`years`) | 70 | 70 |
| Średni termin (`mean_date`, `mean_day`) | 15 czerwca (dzień 165,9) | 3 października (dzień 276,1) |
| Koncentracja $r$ (`concentration`) | 0,595 | 0,524 |
| Udział półrocza zimowego (`winter_share`) | 0,214 | 0,371 |
| Udział półrocza letniego (`summer_share`) | 0,786 | 0,629 |

Liczba maksimów rocznych w poszczególnych miesiącach (policzona z listy `years` wyniku):

| I | II | III | IV | V | VI | VII | VIII | IX | X | XI | XII |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 0 | 5 | 7 | 14 | 13 | 15 | 7 | 5 | 1 | 0 | 0 |

**Jak czytać wynik.** Wezbrania w Vidnavie mają jedną porę: 42 z 70 maksimów przypada na maj, czerwiec i lipiec, a tylko
co piąte na półrocze zimowe. Średni termin, 15 czerwca, wypada w środku tej pory, a koncentracja ($r = 0{,}595$) mówi,
że jest to termin typowy, choć rozrzut wynosi kilka miesięcy. Gdyby maksima dzieliły się po równo między roztopy i
letnie deszcze, $r$ byłoby małe, a średni termin wypadłby między porami i nie opisywał żadnej. Największe przepływy
dobowe wielolecia to 112 m³/s (7 lipca 1997 r.), 108 m³/s (15 września 2024 r.), 94,9 m³/s (2 sierpnia 1977 r.) i
69,0 m³/s (6 września 2007 r.) – wszystkie letnie. Kwiecień, najzasobniejszy w wodę miesiąc reżimu (p. 9.2), ma tylko
siedem maksimów rocznych: roztopy podnoszą przepływ na wiele tygodni, a deszcze letnie dają krótkie, wysokie kulminacje.
Reżim i sezonowość ekstremów to różne cechy rzeki.

Minima roczne przypadają głównie na sierpień–listopad (48 z 70), a mniejsza grupa na grudzień–marzec (14 lat) – to
niżówki zimowe, gdy mróz zatrzymuje wodę w śniegu i lodzie.

## 9.6. Analiza harmoniczna cyklu rocznego

**Idea.** Cykl roczny wielkości, która zmienia się w roku płynnie i powtarzalnie (temperatura powietrza i wody), daje
się przybliżyć sumą średniej i kilku fal sinusoidalnych o okresach roku, pół roku itd. (harmonik, *harmonics*). Każda
harmonika ma amplitudę (połowę rozpiętości jej wahań), fazę (termin maksimum) i udział w wariancji szeregu.
Współczynniki dopasowuje się metodą najmniejszych kwadratów do wartości dobowych (Wilks 2011, rozdz. 9.4).

<!-- spec:harmonic_fit -->

<a id="spec-harmonic_fit"></a>

> **Dopasowanie średniej i harmonik cyklu rocznego metodą najmniejszych kwadratów** · Statystyk, specyfikacja [`harmonic_fit`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#harmonic_fit) · wersja wzoru 1 · status: **sprawdzony tylko wyroczniami** (`oracle only`)
>
> $$
> x(t) = A_0 + \sum_{k=1}^{K}\left(a_k \cos\frac{2\pi k t}{P} + b_k \sin\frac{2\pi k t}{P}\right),\quad C_k = \sqrt{a_k^2 + b_k^2},\quad d_k = \frac{(\operatorname{atan2}(b_k, a_k) \bmod 2\pi)\,P}{2\pi k} + 1
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $d$ | `day_of_year` (ciąg) | Dzień roku hydrologicznego każdej wartości, 1 = 1 listopada | d | [1; 366] | nie podano w źródłach | [1; 366] (źr. 4) |
> | $x$ | `values` (ciąg) | Wartości dobowe w dowolnej jednostce, najczęściej temperatura wody lub powietrza; NaN oznacza dzień bez wartości | °C | (−∞; ∞) | nie podano w źródłach | [−22,2; 29,3] (źr. 5) |
> | $K$ | `n_harmonics` (liczba całkowita) | Liczba dopasowywanych harmonik | – | [1; 4] | nie podano w źródłach | [1; 4] (źr. 6) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $A_0$ | `mean` | Średnia dopasowanego cyklu, w jednostce wartości | °C | (−∞; ∞) |
> | $C_k$ | `amplitudes` (ciąg) | Amplituda każdej harmoniki, w jednostce wartości | °C | [0; ∞) |
> | $d_k$ | `phase_days` (ciąg) | Dzień roku hydrologicznego pierwszego maksimum każdej harmoniki | d | [1; 366,25] |
> | – | `explained_variances` (ciąg) | Udział w wariancji, który każda harmonika dodaje do dopasowania harmonik poprzednich | – | [0; 1] |
> | $R^2$ | `r_squared` | Udział wariancji wyjaśnionej przez całe dopasowanie | – | [0; 1] |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jeden dzień na każdą wartość | `same_length` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | co najmniej 4 K + 2 wartości: dwukrotność liczby 2 K + 1 współczynników (reguła Hydrologa) | `enough_values` | odmowa obliczeń: wzór jest nieokreślony | (źr. 7) |
> | najdłuższa przerwa między dniami z wartością, na okręgu roku, jest krótsza niż P / (2 K): harmoniki są rozdzielone | `year_covered` | odmowa obliczeń: wzór jest nieokreślony | (źr. 2) |
> | 0 < sum((x - mean)^2) < inf: wartości nie są wszystkie równe, a float64 mieści ich wariancję, więc istnieją R² i fazy | `values_not_all_equal` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $P$ | `period_days` | Okres cyklu rocznego, długość roku średniego | 1461/4 | d | (źr. 8) |
>
> **Konwencje**
>
> - t to dzień roku hydrologicznego minus jeden (1 listopada = 0), P = 365,25 dnia: od 31 października do 1 listopada kąt przesuwa się o 1,25 dnia po roku zwykłym (t = 364) i o 0,25 dnia po roku przestępnym (t = 365)
> - dzień fazy to dzień roku hydrologicznego, w którym harmonika osiąga maksimum: wartość dnia leży w t = dzień - 1, a dzień fazy to t + 1
> - udział harmoniki w wariancji to przyrost R² po dołączeniu jej do dopasowania metodą najmniejszych kwadratów harmonik poprzednich (dopasowania zagnieżdżone, dodatkowa suma kwadratów Drapera i Smitha); dla całkowitej liczby lat równo rozmieszczonych dni harmoniki są ortogonalne, a udział jest równy (n/2) C_k^2 / ((n - 1) s^2) Wilksa; Hydrolog 0.8 wycinał zamiast tego współczynniki z całego dopasowania, co w latach z lukami dawało ujemne udziały
> - R² = 1 - SSR / SST, gdzie SST to suma kwadratów odchyleń wartości od ich średniej
> - wartości w dowolnej jednostce (°C w dokumentach): średnia i amplitudy są w tej jednostce
>
> **Założenia**
>
> - cykl roczny jest okresowy o okresie roku średniego; trend lub zmiana reżimu w okresie rozkłada się na harmoniki
> - harmonika o zerowej amplitudzie nie ma fazy: jej dzień fazy jest wtedy szumem zaokrągleń, należy go odczytywać tylko razem z amplitudą
>
> **Zgodność z obserwacjami według źródeł:** brak: opis średniego cyklu rocznego; Wilks (2011) nie podaje miary jego zgodności z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Wilks, D.S. (2011). Statistical Methods in the Atmospheric Sciences, 3rd ed. Academic Press, Oxford, section 9.4: the harmonic functions of a periodic series, their amplitude, phase and share of the variance, fitted by regression; not opened — *źródło niedostępne publicznie (dostarczone przez autora)*
> 2. Feichtinger, H.G., Gröchenig, K. and Strohmer, T. (1995). Efficient numerical methods in non-uniform sampling theory. Numerische Mathematik 69, 423-440, section 4, Propositions 1 and 2, pp. 429-430: a trigonometric polynomial of degree M on a period of 1 sampled with a largest gap delta < 1/(2M) (on the circle) is a stable sampling set, its condition number at most ((1 + 2 delta M) / (1 - 2 delta M))^2; for larger gaps no estimate is known (after Gröchenig 1992, Math. Comp. 59, 181-194) <http://www.math.ucdavis.edu/~strohmer/papers/1995/fgs0195.ps.gz>
> 3. Draper, N.R. and Smith, H. (1998). Applied Regression Analysis, 3rd ed. Wiley, New York, section 6.1: the extra sum of squares of terms added to a fitted model, which never increases the residual sum of squares; not opened — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. IMGW-PIB, hydrologia_info_ogolne.txt of the public hydrological data, the hydrological year from 1 November to 31 October: days 1 to 365, or 366 when it ends in a leap year <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/>
> 5. IMGW-PIB, synoptic station Warszawa-Okęcie (352200375), daily data 1991-2020 (a fixture of Hydrolog's tests, warszawa_okecie_1991_2020.csv.gz), the daily mean air temperature, -22.2 to 29.3 degC <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/>
> 6. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 3: harmonics 1 to 4 (default 2: the annual and the half-year one), as the option of series harmonics
> 7. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 3: too_few_values
> 8. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 3: the period P = 365.25 d, the mean year of 1901-2099, in which every fourth year is a leap year (the Julian year)
>
> Funkcja `statystyk.harmonics.harmonic_fit`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:harmonic_fit -->

Dzień maksimum harmoniki jest dniem roku hydrologicznego (1 = 1 listopada). Polecenie `statystyk series harmonics`
dopasowuje harmoniki do średniego cyklu całego okresu i osobno do każdego roku hydrologicznego z wystarczającą liczbą
wartości:

<!-- spec:annual_cycle_of_a_daily_series -->

<a id="spec-annual_cycle_of_a_daily_series"></a>

> **Cykl roczny szeregu dobowego** · Statystyk, wzór grupy B [`annual_cycle_of_a_daily_series`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Dzień roku hydrologicznego każdej daty (1 = 1 listopada); `harmonic_fit` wszystkich dni okresu, czyli średni cykl roczny, oraz każdego roku hydrologicznego z co najmniej 300 dniami z wartością, który spełnia warunki wstępne dopasowania (źr. 1)
>
> **Konwencja:** rok hydrologiczny trwa od listopada do października i nosi numer roku, w którym się kończy (IMGW-PIB); rok, którego wartości dopasowanie odrzuca (wszystkie równe albo luka zbyt długa dla harmonik), nie ma własnego dopasowania
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `min_year_values` | Najmniejsza liczba wartości w roku hydrologicznym, który ma własne dopasowanie | 300 | d | (źr. 2) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 3: the result of series harmonics
> 2. Hydrolog, ADR-0031 (2026): regime, seasonality, harmonics, Sen's slope and baseflow (docs/decisions/), restated in ADR-0063, point 3: each hydrological year with at least 300 values has a fit of its own
>
> Funkcja `statystyk.harmonics.annual_cycle`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:annual_cycle_of_a_daily_series -->

**Zakres stosowania.** Metoda zakłada cykl okresowy o długości przeciętnego roku. Opisuje dobrze przebieg temperatury;
przepływu – słabo, bo wezbrania są nieregularne. Trend w danych rozkłada się na harmoniki i zniekształca ich
amplitudy. Rok, który ma za mało wartości, Statystyk pomija i wymienia w uwadze `short_years_left_out`, a rok, którego
luki nie pozwalają wyznaczyć cyklu, w uwadze `years_without_fit`.

**Typowe błędy.** Odczytywanie fazy harmoniki o pomijalnej amplitudzie (jej termin maksimum to szum zaokrągleń).
Dopasowanie harmonik do szeregu z wyraźnym trendem bez komentarza. Porównywanie dni maksimum liczonych od początku roku
hydrologicznego z dniami roku kalendarzowego.

### Przykład: cykl roczny temperatury powietrza w Šumperku

```bash
statystyk series harmonics --input-file docs/podrecznik/dane/sumperk_Tmean_dobowe_1991_2020.csv --value-column Tmean --date-column date --years 1991-2020
```

Wynik dla całego okresu (pole `period`, 10 958 dni, 30 lat):

| Wielkość | Harmonika 1 (roczna) | Harmonika 2 (półroczna) |
|---|---|---|
| Amplituda | 10,50 °C | 0,15 °C |
| Dzień maksimum (roku hydrologicznego) | 258,9 (około 17 lipca) | 171,3 |
| Udział w wariancji | 0,793 | 0,00016 |

Średnia okresu wynosi 8,41 °C (lata hydrologiczne 1991–2020, więc nieco inny okres niż standardowa norma 1991–2020,
rozdział 11), a obie harmoniki wyjaśniają razem 79,3% zmienności temperatur dobowych ($R^2 = 0{,}793$). Cykl jest prawie
sinusoidą: druga harmonika ma pomijalną amplitudę, więc jej termin nic nie znaczy. Maksimum cyklu przypada niespełna
cztery tygodnie po przesileniu letnim – to skutek bezwładności cieplnej podłoża i atmosfery. Pozostałe
21% zmienności to zmiany pogody z dnia na dzień, których cykl roczny nie opisuje. Pojedynczy rok jest mniej regularny:
dla roku hydrologicznego 1992 (drugi element listy `years`) amplituda pierwszej harmoniki wynosi 11,13 °C, drugiej
1,64 °C, a $R^2 = 0{,}872$.

Dla porównania przepływ Vidnavki:

```bash
statystyk series harmonics --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --years 1991-2020
```

Pierwsza harmonika ma amplitudę 0,75 m³/s i maksimum w drugiej połowie maja (dzień 204,4), ale obie harmoniki
wyjaśniają tylko 4,0% zmienności przepływów dobowych ($R^2 = 0{,}040$). Wezbrań nie da się opisać falą sinusoidalną; do
opisu rytmu odpływu służą współczynniki Pardégo (p. 9.2).

## 9.7. Krzywa natężenia przepływu

**Idea.** Stan wody (*water level, stage*) mierzy się codziennie albo co kilka minut, a przepływ tylko podczas
okresowych pomiarów hydrometrycznych. Przepływy dobowe IMGW-PIB oblicza ze stanów wody za pomocą krzywej natężenia
przepływu (krzywej przepływu, krzywej konsumcyjnej; *rating curve, stage–discharge relation*), a gdy krzywa się
zmienia, poprawia przepływy archiwalne (IMGW-PIB, Rocznik Hydrologiczny). Dla stabilnego profilu kontrolnego
zależność ta jest bliska funkcji potęgowej (WMO 2010, równ. 1.4; ISO 1100-2:2010).

<!-- spec:rating_curve -->

<a id="spec-rating_curve"></a>

> **Przepływ przy danym stanie wody z potęgowej krzywej natężenia przepływu** · Hydrolog, specyfikacja [`rating_curve`](../FORMULAS.md#rating_curve) · wersja wzoru 1 · status: **sprawdzony tylko wyroczniami** (`oracle only`)
>
> $$
> Q = \begin{cases} a\,(H - H_0)^{b} & H > H_0 \\ 0 & H \le H_0 \end{cases}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $H$ | `water_levels` (ciąg) | Stany wody H, przy których odczytuje się przepływ, w jednostce stanów krzywej | cm | (−∞; ∞) | nie podano w źródłach | [−10; 330] (źr. 3) |
> | $a$ | `a` | Przepływ przy wysokości H - H0 równej jednej jednostce H (C według WMO) | $\mathrm{m^{3}/s\text{ na }cm^{b}}$ | [0; ∞) | nie podano w źródłach | [0,003; 0,04] (źr. 4) |
> | $b$ | `b` | Wykładnik wysokości nad stanem przepływu zerowego (beta według WMO) | – | [0; ∞) | nie podano w źródłach | [1,2; 3,1] (źr. 4) |
> | $H_0$ | `h0` | Stan przepływu zerowego albo efektywnego przepływu zerowego (e według WMO) | cm | (−∞; ∞) | nie podano w źródłach | [−30; 55] (źr. 4) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $Q$ | `discharge_m3_per_s` (ciąg) | Przepływ przy każdym stanie | m³/s | [0; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | a (max(H) - H0)**b < 1,8e308: przepływ przy każdym stanie jest liczbą float64 | `finite_discharge` | odmowa obliczeń: wzór jest nieokreślony | (źr. 5) |
>
> **Konwencje**
>
> - H i H0 w jednej jednostce stanów: cm, jak podaje je IMGW-PIB, albo m; a w m³/s na (jednostkę H)^b, więc ta sama krzywa ze stanami w m ma a 100^b razy większe i H0 100 razy mniejsze (symetria `levels_in_another_unit`); Q w m³/s
> - Q = 0 przy H0 i poniżej, czyli przy stanie przepływu zerowego (e według WMO): brak przepływu przez kontrolę, niezależnie od b
> - H0 to stan przepływu zerowego, a nie zero wodowskazu (poziom odniesienia łaty wodowskazowej)
>
> **Założenia**
>
> - jedna zależność stan–przepływ jednej kontroli (przekrojowej albo korytowej) w całym zakresie stanów: bez przesunięć krzywej, histerezy ani zmiennej cofki
>
> **Zgodność z obserwacjami według źródeł:** brak: WMO-No. 1044 przedstawia równanie jako krzywą natężenia przepływu dla kontroli przekrojowych i korytowych (rozdz. 1.3 oraz 1.5.4 do 1.5.6) i nie podaje żadnej miary jego zgodności z pomiarami przepływu; dopasowanie krzywej do jej pomiarów opisuje specyfikacja `rating_curve_fit`
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.5.4, eq. 1.4, pp. II.1-6 to II.1-7: Q = C (h - e)^beta, h the gauge height, e the gauge height of zero flow for a control of regular shape, or of effective zero flow for a control of irregular shape, C the discharge when the head h - e equals 1, beta the slope of the rating on logarithmic paper <https://library.wmo.int/idurl/4/32726>
> 2. ISO 1100-2:2010. Hydrometry - Measurement of liquid flow in open channels - Part 2: Determination of the stage-discharge relationship, the power-law rating equation and its fit to gaugings — *źródło niedostępne publicznie (dostarczone przez autora)*
> 3. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, stages of -10 cm (below the gauge zero, the catalog's example) to 329 cm (station_daily.csv); 6 to 161 cm at 150170070
> 4. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, the curves fitted to them with levels in cm: a 0.0049 to 0.035, b 1.28 to 3.02 (all the pairs of 150170070), H0 -25.2 to 52.6 cm
> 5. NumPy documentation, numpy.finfo, float64: the largest number 1.7976931348623157e+308 <https://numpy.org/doc/stable/reference/generated/numpy.finfo.html>
>
> Funkcja `hydrolog.hydrometrics.rating_curve.rating_discharge`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:rating_curve -->

**Znaczenie parametrów.** $H_0$ to stan, przy którym przepływ ustaje (stan przepływu zerowego, *gauge height of zero
flow*; dla nieregularnego przekroju – stan przepływu zerowego „efektywnego”). **To nie jest zero wodowskazu** (*gauge
datum*), czyli poziom odniesienia łaty wodowskazowej (rzędna „P.z.” w rocznikach IMGW-PIB); stany wody poniżej zera
wodowskazu są czymś zwyczajnym. Współczynnik $a$ to przepływ przy głębokości $H - H_0$ równej jednostce stanu, a jego
jednostka zależy od jednostki stanu: ta sama krzywa ze stanami w metrach ma inne $a$ niż ze stanami w centymetrach
(ramka). Wykładnik $b$ zależy od rodzaju kontroli przepływu: inny jest dla kontroli przekrojowej (próg, przelew,
przewężenie), inny dla kontroli korytowej, gdzie o przepływie decyduje opór całego odcinka koryta (WMO 2010,
s. II.1-2 i II.1-8).

**Dopasowanie.** Hydrolog dopasowuje krzywą metodą najmniejszych kwadratów na przepływach. WMO (2010, rozdz. 1.12.2)
opisuje metodę najmniejszych kwadratów na logarytmach, w której krzywa jest prostą na papierze logarytmicznym. Obie
metody dają różne krzywe z tych samych par (przykład w ramce): na przepływach większą wagę mają duże przepływy (błędy
bezwzględne), na logarytmach wszystkie pomiary ważą tyle samo względnie. WMO zaleca, by pomiarów było wiele i by
obejmowały cały zakres stanów (WMO 2010, s. II.1-3).

<!-- spec:rating_curve_fit -->

<a id="spec-rating_curve_fit"></a>

> **Krzywa natężenia przepływu Q = a (H - H0)^b dopasowana do par stan–przepływ metodą najmniejszych kwadratów na Q** · Hydrolog, specyfikacja [`rating_curve_fit`](../FORMULAS.md#rating_curve_fit) · wersja wzoru 2 · status: **sprawdzony tylko wyroczniami** (`oracle only`)
>
> $$
> (\hat a, \hat b, \hat H_0) = \arg\min_{a \ge 0,\, 0 \le b < 100,\, \min H - 1024\,(\max H - \min H) < H_0 < \min H} \sum_{i=1}^{n} \left(Q_i - a\,(H_i - H_0)^{b}\right)^2,\quad R^2 = 1 - \frac{SS_{res}}{SS_{tot}}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $H$ | `water_levels` (ciąg) | Stan wody H każdego pomiaru przepływu, w jednej jednostce stanów | cm | (−∞; ∞) | nie podano w źródłach | [−10; 330] (źr. 5) |
> | $Q$ | `discharges_m3_per_s` (ciąg) | Przepływ zmierzony przy każdym stanie | m³/s | [0; ∞) | nie podano w źródłach | [0,5; 125] (źr. 6) |
> | $H_{0,start}$ | `h0_initial` | Punkt startowy poszukiwania H0, poniżej każdego stanu | cm | (−∞; ∞) | nie podano w źródłach | [−30; 60] (źr. 7) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $a$ | `a` | Przepływ przy wysokości równej jednej jednostce H | $\mathrm{m^{3}/s\text{ na }cm^{b}}$ | [0; ∞) |
> | $b$ | `b` | Wykładnik wysokości nad stanem przepływu zerowego | – | [0; ∞) |
> | $H_0$ | `h0` | Stan przepływu zerowego, poniżej każdego stanu | cm | (−∞; ∞) |
> | $R^2$ | `r_squared` | Współczynnik determinacji krzywej na Q | – | (−∞; 1] |
> | $s$ | `std_residuals` | Odchylenie standardowe reszt Q - Q(H) | m³/s | [0; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jeden przepływ na każdy stan | `same_length` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 8) |
> | n >= 3: co najmniej trzy pary dla trzech parametrów a, b i H0 | `enough_pairs` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | min(H) < max(H): jednakowe stany nie wyznaczają ani b, ani H0 | `levels_not_all_equal` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | min(Q) < max(Q): przepływ niezmienny ze stanem daje dopasowanie b = 0 przy dowolnym H0 | `discharges_not_all_equal` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | h0_initial < min(H): poszukiwanie zaczyna się wewnątrz swojego ograniczenia, z H0 poniżej każdego stanu | `start_below_levels` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | suma kwadratów ma minimum przy b < 100 i H0 powyżej 1024 rozstępów stanów poniżej najniższego stanu, które poszukiwanie osiąga i w którym krzywa przy każdym stanie jest liczbą float64; pary, w których przepływ rośnie jak funkcja wykładnicza H, nie mają go, bo ich krzywa jest wklęsła na papierze logarytmicznym przy każdej wartości próbnej H0 | `least_squares_minimum` | odmowa obliczeń: wzór jest nieokreślony | (źr. 3) |
> | n >= 12: co najmniej 12 do 15 pomiarów przepływu z okresu analizy | `enough_gaugings` | wynik z ostrzeżeniem: poza zakresem stosowalności | (źr. 8) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `least_gaugings` | Najmniejsza liczba pomiarów przepływu z okresu analizy | 12 | – | (źr. 8) |
>
> **Konwencje**
>
> - najmniejsze kwadraty na Q, reszty arytmetyczne wszystkich par z jednakową wagą; WMO-No. 1044 (rozdz. 1.12.2) dopasowuje prostą na papierze logarytmicznym, log Q względem log(H - H0), co daje inną krzywą (sześć pomiarów przepływu z katalogu: b = 1,640 na Q, 1,820 w logarytmach)
> - ograniczenia a >= 0, b od 0 do 100 (25 razy więcej niż największy wykładnik wiarygodnej krzywej, ADR-0041) i H0 od 1024 rozstępów stanów poniżej najniższego stanu do 2^-30 skali stanów poniżej niego (potęgi dwójki, która sprowadza największe \|H\| do [1/2, 1)), czyli około 5e-7 cm dla stanów rzędu kilku metrów; koniec poszukiwania odległy o mniej niż 10^-3 od ograniczenia b albo, względnie, o mniej niż 10^-3 od najgłębszego ograniczenia H0 nie jest minimum: najmniejsze kwadraty par, w których przepływ rośnie jak funkcja wykładnicza H (pary z dwóch krzywych, kontrola złożona), zmierzają do Q = C exp(k H), granicy krzywej, gdy H0 dąży do minus nieskończoności, a b do plus nieskończoności, i osiągają ograniczenia
> - poszukiwanie na stanach i przepływach podzielonych dokładnie przez potęgi dwójki sprowadzające ich największe wartości bezwzględne do [1/2, 1) (krzywa jest następnie przeskalowana z powrotem, więc stany w cm albo m i przepływy przeskalowane przez potęgę dwójki dają tę samą krzywą): wartości próbne H0 według WMO-No. 1044 (rozdz. 1.5.4), czyli ograniczenie, `h0_initial` oraz rozstęp stanów razy 2^j poniżej najniższego stanu dla j = -20 do 10; dla każdej z nich najlepsze b, przy a w postaci jawnej, na siatce od 0 do 8 co 0,25 i dalej z mnożnikiem 1,13 do 100, uściślone między sąsiadami najlepszego punktu przez `minimize_scalar` z SciPy (ograniczona metoda Brenta, xatol 1e-12); ln głębokości H0 uściślony tak samo między sąsiadami najlepszej wartości próbnej; następnie `curve_fit` z SciPy od tego końca, metoda obszaru zaufania z odbiciem (*trust region reflective*) w granicach ograniczeń z ftol, xtol i gtol równymi 1e-12 i co najwyżej 10 000 obliczeń funkcji, której wynik przyjmuje się tylko wtedy, gdy nie ma większej sumy kwadratów reszt niż punkt wyjścia
> - R2 = 1 - SS_res / SS_tot na Q; s to odchylenie standardowe reszt z dzielnikiem n - 1 (numpy.std, ddof 1)
> - H, H0 i `h0_initial` w jednej jednostce stanów (cm albo m); a w m³/s na (jednostkę H)^b; Q w m³/s
>
> **Założenia**
>
> - pary odpowiadają jednej zależności stan–przepływ jednej kontroli w całym okresie (bez przesunięć krzywej, histerezy ani zmiennej cofki); sprawdzenie ze specyfikacji `rating_curve_plausibility` wskazuje krzywe, dla których tak nie jest
> - błędy tylko w Q, niezależne i o jednakowej wariancji
>
> **Zgodność z obserwacjami według źródeł:** brak: metoda najmniejszych kwadratów daje krzywą najbliższą pomiarom przepływu w wartościach Q; WMO-No. 1044 (rozdz. 1.12.2) nie podaje żadnej miary zgodności takiego dopasowania, a otwarty przykład obliczeniowy z pomiarami przepływu i dopasowanymi parametrami nie jest znany (WMO-No. 1044, Rantz 1982, Kennedy 1984)
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.5.4, eq. 1.4, pp. II.1-6 to II.1-7: Q = C (h - e)^beta, h the gauge height, e the gauge height of zero flow for a control of regular shape, or of effective zero flow for a control of irregular shape, C the discharge when the head h - e equals 1, beta the slope of the rating on logarithmic paper <https://library.wmo.int/idurl/4/32726>
> 2. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.12.2, p. II.1-20: the equation of the relation may be computed by the method of least squares, which assumes that the relation plots as a straight line on logarithmic paper <https://library.wmo.int/idurl/4/32726>
> 3. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.5.4, pp. II.1-7 to II.1-8: e of a channel control or a section control of irregular shape may be determined by successive approximations, adding or subtracting trial values of e until the rating plots as a straight line on logarithmic paper; with values of e smaller than the true one the rating is concave upward, with greater ones concave downward <https://library.wmo.int/idurl/4/32726>
> 4. ISO 1100-2:2010. Hydrometry - Measurement of liquid flow in open channels - Part 2: Determination of the stage-discharge relationship, the power-law rating equation and its fit to gaugings — *źródło niedostępne publicznie (dostarczone przez autora)*
> 5. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, stages of -10 cm (below the gauge zero, the catalog's example) to 329 cm (station_daily.csv); 6 to 161 cm at 150170070
> 6. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, discharges of 0.5 (the catalog's example) to 122.3 m3/s (station_daily.csv)
> 7. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, the starts of their fits: -23 (the catalog's example of stages below the gauge zero), 40 and 41.2 cm
> 8. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.5.1, p. II.1-3: at a minimum the list of discharge measurements should include at least 12 to 15 measurements, all made during the period of analysis <https://library.wmo.int/idurl/4/32726>
>
> Funkcja `hydrolog.hydrometrics.rating_curve.fit_rating_curve`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:rating_curve_fit -->

**Punkt startowy.** Poszukiwanie $H_0$ zaczyna się od wartości podanej opcją `--h0-initial`, a bez niej od stanu
położonego poniżej najniższego stanu o dziesiątą część rozstępu stanów, nie mniej niż o jedną jednostkę stanów. Start
zależy więc od jednostki (cm albo m); w teście porównawczym Hydrologa starty od 0,1 do 1 rozstępu poniżej najniższego
stanu dawały to samo minimum ([`docs/COMPUTATION_PATHS.md`](../COMPUTATION_PATHS.md), p. 3.8):

<!-- spec:rating_curve_start -->

<a id="spec-rating_curve_start"></a>

> **Punkt startowy poszukiwania stanu przepływu zerowego krzywej natężenia przepływu** · Hydrolog, wzór grupy B [`rating_curve_start`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Bez `h0_initial` poszukiwanie zaczyna się od H0 = min(H) - max(1; 0,1 (max(H) - min(H))), poniżej każdego stanu niezależnie od znaku stanów. (źr. 1)
>
> **Konwencja:** Co najmniej jedna jednostka stanów (1 cm albo 1 m), więc punkt startowy zależy od jednostki; w teście porównawczym Hydrologa na syntetycznych krzywych starty od 0,1 do 1 rozstępu poniżej najniższego stanu prowadziły do tego samego minimum metody najmniejszych kwadratów.
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `start_fraction` | Ułamek rozstępu stanów, o który start poszukiwania stanu przepływu zerowego leży poniżej najniższego stanu | 0,1 | – | (źr. 2) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, docs/COMPUTATION_PATHS.md, sect. 3.8, the H0 starting point (0.8.0); the R oracle (tests/oracles/rating_curve/r_rating_oracle.R) starts there too
> 2. Hydrolog, docs/COMPUTATION_PATHS.md, sect. 3.8, the H0 starting point
>
> Funkcja `hydrolog.hydrometrics.rating_curve.RatingCurve.fit`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:rating_curve_start -->

**Pomiary odstające.** Z opcją `--remove-outliers` Hydrolog dopasowuje krzywą dwa razy: pomija pary, których reszta z
pierwszego dopasowania przekracza `--outlier-std` odchyleń standardowych reszt (domyślnie 2), i dopasowuje krzywą do
pozostałych. To własna reguła Hydrologa; WMO (2010, rozdz. 1.12.1) nie odrzuca takiego pomiaru, tylko zaleca pomiar
kontrolny, gdy pomiar odbiega od krzywej o ponad 5 %:

<!-- spec:rating_curve_outlier_screening -->

<a id="spec-rating_curve_outlier_screening"></a>

> **Odrzucanie pomiarów odstających przy dopasowaniu krzywej natężenia przepływu** · Hydrolog, wzór grupy B [`rating_curve_outlier_screening`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Przy `remove_outliers` pary, których reszta z pierwszego dopasowania przekracza `outlier_std` odchyleń standardowych reszt (n - 1), są pomijane, a krzywa jest dopasowywana ponownie do pozostałych, jeden raz, gdy zostają co najmniej 3 pary. (źr. 1)
>
> **Konwencja:** Jedno przejście: pary z \|r\| > k s są pomijane, a z \|r\| = k s zachowywane; start drugiego dopasowania jest taki sam jak pierwszego; własna reguła Hydrologa, podczas gdy WMO-No. 1044 (rozdz. 1.12.1) sprawdza pomiar przepływu odbiegający od krzywej o więcej niż 5 procent pomiarem kontrolnym.
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.12.1, pp. II.1-19 to II.1-20: a measurement that does not check the rating by 5 per cent is repeated <https://library.wmo.int/idurl/4/32726>
>
> Funkcja `hydrolog.hydrometrics.rating_curve.RatingCurve.fit`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:rating_curve_outlier_screening -->

**Wiarygodność krzywej.** Krzywa dopasowana do par z dwóch różnych zależności (przeniesione zero wodowskazu, rozmyte
albo zamulone koryto) ma zwykle bardzo stromy wykładnik i $H_0$ daleko poniżej wszystkich stanów. Hydrolog oznacza
takie krzywe jako mało wiarygodne, ale ich nie odrzuca ([ADR-0041](../decisions/0041-implausible-rating-curves-flagged-not-refused.md)). Reguła jest własną regułą Hydrologa bez źródła w
literaturze, dlatego wynik zawiera uwagę `unreferenced_formula`. Przykład z ADR-0041: krzywa wodowskazu IMGW-PIB
150170070 z lat 1981–1990 ma $b = 6{,}50$ i $H_0 = -88$ cm przy stanach od 45 do 161 cm.

<!-- spec:rating_curve_plausibility -->

<a id="spec-rating_curve_plausibility"></a>

> **Wiarygodność krzywej natężenia przepływu jako krzywej jednej zależności stan–przepływ (reguła Hydrologa z ADR-0041)** · Hydrolog, specyfikacja [`rating_curve_plausibility`](../FORMULAS.md#rating_curve_plausibility) · wersja wzoru 1 · status: **bez przypadku referencyjnego i wyroczni** (`unreferenced`)
>
> $$
> b \notin [1, 4] \Rightarrow \text{b\_out\_of\_range},\quad \min H - H_0 > \max H - \min H \Rightarrow \text{h0\_too\_low}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $H$ | `water_levels` (ciąg) | Stany par, do których dopasowano krzywą | cm | (−∞; ∞) | nie podano w źródłach | [−10; 330] (źr. 4) |
> | $b$ | `b` | Wykładnik krzywej | – | [0; ∞) | nie podano w źródłach | [1,2; 3,1] (źr. 5) |
> | $H_0$ | `h0` | Stan przepływu zerowego krzywej | cm | (−∞; ∞) | nie podano w źródłach | [−30; 55] (źr. 5) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | – | `exponent` (wybór) | Czy b leży w przedziale od 1 do 4 | – | jedna z: `plausible`, `b_out_of_range` |
> | – | `zero_flow_stage` (wybór) | Czy H0 leży poniżej najniższego stanu co najwyżej o rozstęp stanów | – | jedna z: `plausible`, `h0_too_low` |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | H0 < max(H): krzywa, która przy żadnym ze stanów nie daje przepływu, nie jest krzywą tych par; stan nie wyższy od H0 może być wartością odstającą | `zero_flow_below_a_level` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `lowest_exponent` | Dolna granica wiarygodnego wykładnika b | 1 | – | (źr. 1) |
> | – | `highest_exponent` | Górna granica wiarygodnego wykładnika b | 4 | – | (źr. 1) |
>
> **Konwencje**
>
> - b od 1 do 4, z granicami włącznie: kontrole przekrojowe 1,5 do 2,5 oraz 2 lub więcej w korytach naturalnych, kontrole korytowe zwykle poniżej 2 (WMO-No. 1044, s. II.1-2 i II.1-8); przekroje złożone i przepływ pozakorytowy mieszczą się w zakresie; rzeczywista kontrola przekrojowa o nachyleniu 4,3 (rys. II.1.5) zostaje oznaczona
> - H0 poniżej najniższego stanu co najwyżej o rozstęp stanów, z granicą włącznie: własne ograniczenie Hydrologa; stany to stany par przekazanych do dopasowania, przed usunięciem wartości odstających
> - ocena, a nie odmowa: krzywa jest mimo to podawana (ADR-0041)
>
> **Założenia**
>
> - krzywa dopasowana do par z dwóch zależności (przesunięte zero wodowskazu, zmiana koryta w okresie) ma bardzo duże b i H0 daleko poniżej każdego stanu
>
> **Zgodność z obserwacjami według źródeł:** brak: heurystyka Hydrologa (ADR-0041), niesprawdzona na obserwacjach; WMO-No. 1044 pokazuje rzeczywistą kontrolę przekrojową, której krzywa ma nachylenie około 4,3 poniżej 1,4 m (rys. II.1.5, s. II.1-9), a reguła oznacza ją jako `b_out_of_range`
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog ADR-0041 (2026). Implausible rating curves: flagged, not refused, docs/decisions/0041-implausible-rating-curves-flagged-not-refused.md, decision 1: b from 1 to 4, H0 below the lowest stage by at most the range of the stages; Hydrolog's own rule, published by no source
> 2. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.3, eq. 1.1, p. II.1-2: beta = 1.5 for a rectangular and 2.5 for a V-shaped section control; sect. 1.5.6, p. II.1-8: logarithmic ratings of section controls in natural channels almost always have a slope of 2 or greater, those of channel controls usually less than 2 <https://library.wmo.int/idurl/4/32726>
> 3. WMO (2010). Manual on Stream Gauging, Volume II: Computation of Discharge, WMO-No. 1044, Geneva, sect. 1.5.6, fig. II.1.5, p. II.1-9: the rating of a real stream with section control throughout, e = 0.6 m, has a slope of about 4.3 below 1.4 m and 2.8 above 1.5 m <https://library.wmo.int/idurl/4/32726>
> 4. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, stages of -10 cm (below the gauge zero, the catalog's example) to 329 cm (station_daily.csv); 6 to 161 cm at 150170070
> 5. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, the curves fitted to them with levels in cm: a 0.0049 to 0.035, b 1.28 to 3.02 (all the pairs of 150170070), H0 -25.2 to 52.6 cm
>
> Funkcja `hydrolog.hydrometrics.rating_curve.rating_curve_plausibility`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:rating_curve_plausibility -->

**Typowe błędy.** Podawanie $a$ bez jednostki stanu. Mylenie $H_0$ z zerem wodowskazu. Ekstrapolacja krzywej poza
zakres pomiarów, zwłaszcza na wezbrania. Jedna krzywa dla okresu, w którym zmieniło się koryto albo zero wodowskazu.
Traktowanie przepływów dobowych policzonych z krzywej jak pomiarów.

### Przykład 1: krzywa jednego roku w Vidnavie

```bash
hydrolog hydrometrics rating-curve --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --level-column H --discharge-column Q --date-column date --years 2010
```

Z 365 par dobowych roku hydrologicznego 2010 (najniższy stan 72 cm):
$a = 0{,}00163$ m³/s na cm$^b$, $b = 2{,}10$, $H_0 = 58{,}1$ cm, $R^2 = 0{,}993$, odchylenie standardowe reszt
0,29 m³/s; krzywa jest wiarygodna według reguły Hydrologa (`plausible`).

Z odrzucaniem pomiarów odstających (próg domyślny, 2 odchylenia standardowe):

```bash
hydrolog hydrometrics rating-curve --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --level-column H --discharge-column Q --date-column date --years 2010 --remove-outliers
```

Hydrolog pomija 12 par i z pozostałych 353 dopasowuje $b = 2{,}20$, $H_0 = 55{,}7$ cm, $R^2 = 0{,}996$ i odchylenie
standardowe reszt 0,22 m³/s. Wyższy $R^2$ nie dowodzi lepszej krzywej: liczy się go już bez par, które do krzywej
pasowały najgorzej. Zanim pominie się pary, warto sprawdzić, z których dni pochodzą.

**Zastrzeżenie.** Pary dobowe nie są pomiarami hydrometrycznymi: przepływy dobowe służba hydrologiczna oblicza ze stanów
wody krzywą natężenia przepływu (z poprawkami w okresach zjawisk lodowych). Dopasowana krzywa odtwarza więc krzywą,
której użyto w danym roku, a nie niezależny pomiar. Do tego jednak dobrze służy: pozwala śledzić, jak ta krzywa
zmieniała się w czasie.

### Przykład 2: przesuwanie się krzywej w ciągu 35 lat

```bash
hydrolog hydrometrics rating-curve --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --level-column H --discharge-column Q --date-column date --years 1991-2025 --years-per-period 10
```

Hydrolog dopasowuje krzywą każdego dziesięciolecia (pole `periods`) i odczytuje ją przy medianach stanu (82 cm) i
przepływu (1,03 m³/s) wszystkich par. Stanów z lat 1995–2004 w pliku nie ma (uwaga `missing_pairs_removed`), więc
pierwszy okres to w istocie lata 1991–1994, a drugi 2005–2010:

| Okres | Liczba par | $b$ | $H_0$ [cm] | $R^2$ | $Q$ przy $H$ = 82 cm [m³/s] | $H$ przy $Q$ = 1,03 m³/s [cm] |
|---|---|---|---|---|---|---|
| 1991–2000 | 1461 | 2,91 | 15,9 | 0,924 | 3,59 | 59,0 |
| 2001–2010 | 2191 | 2,00 | 55,4 | 0,977 | 1,63 | 76,6 |
| 2011–2020 | 3653 | 1,90 | 64,9 | 0,921 | 0,94 | 82,8 |
| 2021–2025 | 1826 | 1,96 | 55,9 | 0,953 | 0,94 | 83,2 |

Wszystkie krzywe są wiarygodne według reguły Hydrologa, a jednak ten sam przepływ 1,03 m³/s odpowiadał w latach
1991–1994 stanowi 59 cm, a od 2011 r. – stanowi 83 cm. Zależność stan–przepływ w Vidnavie przesunęła się o
ponad dwadzieścia centymetrów. Przyczyną może być zmiana koryta w profilu wodowskazowym, zmiana samego wodowskazu albo
nowa krzywa służby hydrologicznej; z danych tego nie odczytamy. Krzywa wszystkich par ma $R^2 = 0{,}801$, mniej
niż krzywa któregokolwiek okresu, bo łączy kilka różnych zależności, a jej $H_0$ leży tuż pod najniższym stanem
(32 cm), czyli na granicy dopuszczalnego obszaru: to sygnał, że jedna krzywa potęgowa słabo opisuje te pary.

Wniosek praktyczny: szereg stanów wody z wielu dziesięcioleci nie musi być jednorodny, nawet gdy szereg przepływów
jest. Przed analizą stanów (strefy stanów w p. 9.8, trendy stanów w rozdziale 10) sprawdź, czy zależność stan–przepływ
się nie zmieniła.

## 9.8. Strefy stanów wody Rybczyńskiego

**Idea.** Zakres stanów wody wodowskazu dzieli się na stany niskie, średnie i wysokie. Granice stałe dla wszystkich
rzek (np. stan średni ± coś) źle opisują rzeki o różnym reżimie, więc Rybczyński wyznaczał je z kształtu krzywej
częstości i krzywej czasu trwania stanów danego wodowskazu (Pomianowski, Rybczyński i Wóycicki 1939, rozdz. 12):

- **stany niskie** kończą się na stanie, który trwa najdłużej, czyli na najczęstszym: poniżej niego rzeka opada powoli,
  zasilana prawie tylko wodą gruntową;
- **stany wysokie** zaczynają się tam, gdzie krzywa czasu trwania załamuje się ku górze. Punkt ten wyznacza styczna do
  krzywej, równoległa do jej cięciwy, to jest do prostej łączącej najwyższy i najniższy punkt krzywej. Tak samo można
  powiedzieć: wysoka jest klasa stanów trwająca krócej niż klasa przeciętna.

Autorzy sprawdzali punkt styczności na przekrojach koryta: zgadza się dość dobrze ze średnią wysokością brzegów. Jeżeli
znasz wysokość brzegów, jest ona pewniejszą granicą niż konstrukcja na krzywej. Skróty NTW, STW i WTW to nazwy stref w
Hydrologu.

<!-- spec:water_level_frequency -->

<a id="spec-water_level_frequency"></a>

> **Rozkład częstości i czasu trwania stanów wody** · Hydrolog, wzór grupy B [`water_level_frequency`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** Klasy o szerokości `bin_width`, których granice są całkowitymi wielokrotnościami tej szerokości, od wielokrotności równej najniższemu stanowi lub niższej do pierwszej wyższej od najwyższego stanu; liczebność każdej klasy, jej częstość 100 n_i / n %, częstość skumulowana od najniższej klasy i czas trwania D_i = 100 - częstość skumulowana poniżej klasy i, czyli udział stanów równych dolnej granicy klasy lub wyższych. (źr. 1)
>
> **Konwencja:** Klasy [dolna, górna): stan równy granicy należy do klasy powyżej niej; całkowite wielokrotności, jak pełne decymetry u Pomianowskiego, Rybczyńskiego i Wóycickiego (1939, s. 77-81), więc klasy stanów w cm i w m są te same (szerokości 10 i 0,1); czas trwania jako udział wartości osiągniętych lub przekroczonych.
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Searcy, J.K. (1959). Flow-duration curves. Manual of Hydrology: Part 2, Low-flow techniques. U.S. Geological Survey Water-Supply Paper 1542-A, p. 2: the percent of time a value was equalled or exceeded; p. 6: class intervals barely including the extremes of the record <https://pubs.usgs.gov/wsp/1542a/report.pdf>
>
> Funkcja `hydrolog.hydrometrics.rating_curve.WaterLevelFrequency.frequency_distribution`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:water_level_frequency -->

<!-- spec:rybczynski_zones -->

<a id="spec-rybczynski_zones"></a>

> **Strefy stanów niskich, średnich i wysokich według Rybczyńskiego (NTW, STW, WTW)** · Hydrolog, specyfikacja [`rybczynski_zones`](../FORMULAS.md#rybczynski_zones) · wersja wzoru 2 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> D_i = 1 - \frac{\sum_{j<i} n_j}{\sum_j n_j},\quad h_i = \frac{e_i - e_a}{e_b - e_a},\quad H_{STW} = e_u,\ u = \max \arg\min_i (D_i + h_i),\quad H_{NTW} = \frac{e_m + e_{m+1}}{2},\ m = \arg\max_{j<u} n_j
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $e$ | `bin_edges` (ciąg) | Granice klas stanów, rosnące | cm | (−∞; ∞) | nie podano w źródłach | [−10; 340] (źr. 4) |
> | $n$ | `counts` (ciąg) | Liczba stanów w każdej klasie | – | [0; ∞) | nie podano w źródłach | [0; 820] (źr. 5) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $H_{NTW}$ | `ntw_upper` | Górna granica stanów niskich (NTW) | cm | (−∞; ∞) |
> | $H_{STW}$ | `stw_upper` | Górna granica stanów średnich (STW) | cm | (−∞; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jedna liczebność na każdą klasę między dwiema granicami | `one_count_per_class` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 2) |
> | e[i+1] > e[i]: klasy o dodatniej szerokości, od najniższego stanu w górę | `edges_increasing` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 2) |
> | sum(n) > 0: częstości wymagają stanów | `some_levels` | odmowa obliczeń: wzór jest nieokreślony | (źr. 2) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | – | `touch_tolerance` | Różnica sum D + h, poniżej której punkty krzywej uznaje się za styczne jednocześnie | 1·10⁻¹² | – | (źr. 6) |
>
> **Konwencje**
>
> - krzywa czasu trwania to łamana przez granice klas: udział czasu D ze stanem równym granicy lub wyższym względem jej wysokości h nad najniższą; obie osie są udziałami rozpiętości samej krzywej, więc cięciwa od jej najwyższego punktu (D 0, h 1) do najniższego (D 1, h 0) ma nachylenie -1
> - styczna równoległa do cięciwy pozostaje nią przy każdej skali i każdym początku osi („na krzywych w dowolnej skali narysowanych”, s. 96), więc granice nie zależą od jednostki stanów, zera wodowskazu ani jednostki czasu (skalowania `levels` i `counts`)
> - z kilku punktów styczności granicą jest najwyższy: klasa trwająca tyle, ile klasa przeciętna, nie jest wysoka, tak jak w drugiej regule źródła
> - druga reguła źródła (s. 96): wysokie są klasy trwające krócej niż klasa przeciętna. Granice są te same, gdy każda klasa nad punktem styczności trwa krócej niż przeciętna, a klasa pod nim nie; Hydrolog stosuje styczną i nie ma opcji dla drugiej reguły
> - gdy żaden punkt nie leży pod cięciwą (jedna klasa, klasy równie długie, najdłużej trwa klasa najwyższa), żaden stan nie jest wysoki: STW kończy się na najwyższej granicy, a WTW jest puste
> - NTW kończy się w środku najczęstszej klasy, czyli na stanie modalnym (Piątek 1996, s. 98), pierwszej z równych, spośród klas pod punktem styczności; źródło mówi o najdłużej trwającym stanie niskim, a przy histogramie o kilku maksimach o najniższym przegięciu krzywej czasu trwania (s. 94), które może leżeć przy niższym maksimum
> - górna granica jest granicą klasy, więc jest znana z dokładnością do jednej klasy; źródło bierze klasy co 10 cm, a klasy co 25 cm już zmieniają krzywą (s. 81)
> - cięciwa kończy się na najwyższym stanie szeregu, więc jedno wyjątkowe wezbranie podnosi górną granicę; źródło brało od 20 do 25 lat (s. 96) i nie podaje najmniejszej długości szeregu
> - źródło mówi o stanach niskich, średnich i wysokich; nazwy NTW, STW i WTW wprowadza Hydrolog
> - klasy i liczebności ze specyfikacji `water_level_frequency` (Tier B), stany w cm albo m
>
> **Założenia**
>
> - stany z wielu lat, dobowe lub częstsze, przy jednym zerze wodowskazu i jednym korycie: przesunięte zero miesza dwie krzywe
> - brak pewniejszych danych o brzegach albo o podstawach fal wezbraniowych, które źródło woli do wyznaczenia górnej granicy (s. 94-96)
> - rzeki górskie i zasilane z gór, których krzywa czasu trwania załamuje się między stanami średnimi a wysokimi (s. 96); źródło stosowało regułę także do rzek nizinnych, na których bagna i jeziora wydłużają stany średnie
>
> **Zgodność z obserwacjami według źródeł:** podręcznik z 1939 r. porównał punkt styczności z przekrojami: zgadza się dość dobrze ze średnią wysokością brzegów (s. 96), a najdłużej trwający stan niski ze stanem, od którego na rzekach górskich i mieszanych zaczyna się powolne opadanie w czasie posuchy (s. 94); na 54 polskich wodowskazach stany wysokie trwają średnio, zależnie od typu rzeki, od 23 do 43 dni w roku, średnie od 186 do 258, niskie od 76 do 136 (tabela 5, s. 97)
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Pomianowski, K., Rybczyński, M. and Wóycicki, K. (1939). Hydrologia, część III: Hydrografia i hydrometria wód powierzchniowych. Warszawa, ch. 12, 'Podział na strefy', pp. 92-98, after Rybczyński, M. (1932), Biuletyn Towarzystwa Geofizyków w Warszawie 4/5: the lower limit of the medium stages, the longest-lasting low stage (p. 94); their upper limit, the point where a line parallel to the chord between the highest and the lowest point of the duration curve touches the curve (p. 96); fig. 57, p. 95: both limits on a curve; table 5, p. 97: the duration of the zones at 54 Polish gauges <http://bcpw.bg.pw.edu.pl/Content/702/09prwhIII_podzial.pdf>
> 2. Pomianowski, K., Rybczyński, M. and Wóycicki, K. (1939). Hydrologia, część III: Hydrografia i hydrometria wód powierzchniowych. Warszawa, ch. 11, pp. 77-81: stages in classes of 10 cm; the points of the frequency curve at the class marks (p. 78), those of the duration curve at the class limits (p. 80); classes of 1 and 10 cm give almost the same curve, those of 25 cm a visibly different one (p. 81) <http://bcpw.bg.pw.edu.pl/Content/702/08prwhIII_zwiazki.pdf>
> 3. Piątek, G. (1996). Sezonowa zmienność stanów wody polskich rzek przymorskich. Badania Fizjograficzne nad Polską Zachodnią, Seria A, Geografia Fizyczna 47: 93-100, p. 94: the zones by Rybczyński's method from classes of 10 cm; p. 98: in it the upper limit of the low stages is the modal stage <https://bibliotekanauki.pl/articles/2095701.pdf>
> 4. Hydrolog's stage-discharge data: tests/fixtures/rating_curve_pairs.csv, tests/fixtures/station_daily.csv, the catalog's examples of hydrometrics rating-curve and IMGW-PIB 150170070 in ADR-0041, stages of -10 cm (below the gauge zero, the catalog's example) to 329 cm (station_daily.csv); 6 to 161 cm at 150170070
> 5. Hydrolog's water level data: tests/fixtures/station_daily.csv and the classes of 5 to 20 cm of the catalog's and the tests' examples, 1,811 daily stages of 45 to 329 cm: classes of 10 cm hold up to 483 levels, of 20 cm up to 815
> 6. IEEE 754 double precision (float64), points whose D + h differ by the rounding of the shares and heights, a few 1e-16, touch together; the sums of two points that do not touch together differ by at least one over the number of levels times the number of classes
>
> Funkcja `hydrolog.hydrometrics.rating_curve.rybczynski_zones`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:rybczynski_zones -->

### Przykład: strefy stanów w Vidnavie

```bash
hydrolog hydrometrics water-level-zones --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column H
```

Z 9131 stanów dobowych (lata 1991–1994 i 2005–2025; dni bez stanu wymienia uwaga `missing_values_removed`) w klasach co
10 cm Hydrolog wyznacza: NTW do 85 cm, STW od 85 do 100 cm i WTW powyżej 100 cm (do 340 cm). Najliczniejsza jest klasa
80–90 cm. Stany wysokie trwają tu średnio 21 dni w roku.

**Wpływ okresu.** Najwyższy stan szeregu jest końcem cięciwy, więc o granicy stanów wysokich decyduje też
jedno największe wezbranie. W Vidnavie lata 2005–2014 dają granicę 100 cm, a lata 2005–2025, z wezbraniem z września
2024 r., 110 cm; pojedyncze lata od 60 cm (1993) do 110 cm (2009, 2024). Podawaj szereg
wieloletni i porównuj strefy wodowskazów tylko z tego samego okresu i przy tej samej szerokości klasy.

**Klasy.** Granice klas są wielokrotnościami ich szerokości, przy 10 cm pełnymi decymetrami, jak w podręczniku z
1939 r. Stany w metrach z klasami o szerokości 0,1 dają więc te same strefy co stany w centymetrach.

**Zastrzeżenie.** Polecenie bierze wszystkie stany pliku. Tymczasem w Vidnavie ten sam przepływ odpowiadał w latach
1991–1994 stanowi o ponad dwadzieścia centymetrów niższemu niż od 2011 r. (p. 9.7), więc strefy całego
zapisu mieszają stany z różnych warunków koryta: same lata 1991–1994 dają granice 55 i 70 cm zamiast 85 i 100 cm. Do
opisu współczesnych stref przygotuj plik ze stanami jednego, jednorodnego okresu.

## 9.9. Objętości odpływu

**Idea.** Przepływ mówi, ile wody przepływa w sekundzie; gospodarka wodna, bilanse zlewni i porównania lat potrzebują
objętości, czyli ilości wody, która odpłynęła w danym czasie. Ze średniego przepływu dobowego $Q$ [m³/s] objętość dnia
to $Q$ razy liczba sekund doby, 86 400 s (doba to jednostka spoza SI akceptowana do użytku z SI, BIPM 2019, tab. 8).
Objętość miesiąca i roku hydrologicznego (*runoff volume*) jest sumą objętości ich dni. Krzywa sumowa (objętość
skumulowana, *cumulative volume*) pokazuje, ile wody odpłynęło od początku roku hydrologicznego (1 listopada) do końca
każdego dnia; zestawiona z krzywą średnią z wielolecia od razu pokazuje, czy rok jest mokry, czy suchy, i od kiedy.

<!-- spec:runoff_volumes -->

<a id="spec-runoff_volumes"></a>

> **Objętości odpływu dobowe, miesięczne i roczne** · Hydrolog, wzór grupy B [`runoff_volumes`](../FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** objętość dnia V = Q x 86 400 s [m³] dla jego średniego przepływu Q [m³/s]; objętość miesiąca i roku hydrologicznego: suma objętości jego dni z wartością; miesiąc lub rok jest kompletny, gdy każdy jego dzień ma wartość; średnia objętość roczna z lat kompletnych i średnia objętość każdego miesiąca (od listopada do października) z jego kompletnych miesięcy; objętość skumulowana roku na koniec każdego jego dnia oraz średnia objętości skumulowanych lat kompletnych z ich pierwszych 365 dni (źr. 1)
>
> **Konwencja:** doba trwająca 86 400 s (BIPM 2019, tab. 8, z tabeli jednostek `nogat_formulas`); rok hydrologiczny 1 listopada – 31 października, nazwany rokiem jego końca, liczy 366 dni, gdy obejmuje 29 lutego; dzień, którego wartość jest NaN lub nie jest liczbą skończoną albo którego daty brak, nic nie dodaje i czyni swój miesiąc i rok niekompletnymi; 366. dzień roku przestępnego nie wchodzi do średniej objętości skumulowanej; daty ściśle rosną
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $\Delta t$ | `day` | Liczba sekund w dobie | 86 400 | s/d | (źr. 2) |
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, Słownik hydrologiczny (glossary of terms used in hydrological forecasts), entry 54 (rok hydrologiczny); BIPM (2019), The International System of Units (SI), 9th edition, table 8 (the day, d = 86 400 s), the hydrological year in Poland from 1 November (00:00 UTC) to 31 October (23:59 UTC); 1 d = 24 h = 86 400 s <https://www.imgw.pl/sites/default/files/inline-files/slownik-dla-mediow_chok.pdf>
> 2. BIPM (2019), The International System of Units (SI), 9th edition, version 4.01, Table 8, non-SI units accepted for use with the SI <https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-EN.pdf>
>
> Funkcja `hydrolog.statistics.volumes.runoff_volumes`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:runoff_volumes -->

**Lata i miesiące niepełne.** Dzień bez wartości nic nie dodaje do objętości, więc objętość miesiąca albo roku z
brakami jest zaniżona. Dlatego Hydrolog podaje przy każdym roku i miesiącu liczbę dni z danymi i znacznik `complete`,
a średnią objętość roczną, średnie objętości miesięcy i średnią krzywą sumową liczy tylko z lat i miesięcy pełnych.
Lata ucięte na końcach zapisu wymienia też uwaga `record_cuts_years`.
Średnia krzywa sumowa kończy się na 365. dniu: 31 października roku przestępnego (p. 9.1) do niej nie wchodzi. Rok, w
którym żaden dzień nie ma wartości, nie pojawia się w wyniku wcale.

**Typowe błędy.** Porównywanie objętości roku z brakami z objętościami lat pełnych. Liczenie objętości w latach
kalendarzowych i porównywanie jej z rocznikami IMGW-PIB (p. 9.1). Podawanie stanów wody zamiast przepływów: polecenie
przyjmuje przepływy w m³/s.

### Przykład: objętości odpływu Vidnavki w Vidnavie

```bash
hydrolog stats runoff-volume --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date
```

Wynik obejmuje 70 lat hydrologicznych 1956–2025 (pole `period_years`), wszystkie pełne.

Średnia objętość roczna wynosi 54,2 mln m³. Najwięcej wody odpłynęło w latach 1977 (130,3 mln m³), 2010
(98,5 mln m³) i 1997 (93,4 mln m³), najmniej w latach 1990 (21,5 mln m³) i 2015 (27,5 mln m³). W roku 1977 sam
sierpień dał 46,0 mln m³, a we wrześniu 2024 r. odpłynęło 29,1 z 71,9 mln m³ całego roku, ponad połowa średniej
objętości rocznej. Średnio najwięcej wody odpływa w kwietniu (6,88 mln m³), maju (6,31 mln m³) i lipcu
(6,02 mln m³), najmniej w listopadzie (2,94 mln m³): to ten sam rytm roztopów i letnich deszczów, który opisują
współczynniki Pardégo (p. 9.2).

Krzywa sumowa dotyczy domyślnie ostatniego pełnego roku, 2025; pełne ciągi obu krzywych wypisuje opcja `--json`. Do
końca kwietnia odpłynęło w nim 17,9 mln m³ wobec 24,4 mln m³ średnio (73 %), a do końca roku 31,69 mln m³ wobec
54,21 mln m³ średniej krzywej sumowej. Ta ostatnia wartość jest nieco mniejsza od średniej objętości rocznej
(54,24 mln m³), bo nie zawiera 366. dnia lat przestępnych.

## Źródła

Źródła oznaczone „niedostępne” nie są w otwartym dostępie; ich treść znamy z cytowań w źródłach otwartych.

- Bayliss A.C., Jones R.C. (1993) Peaks-over-threshold flood database: summary statistics and seasonality. Institute
  of Hydrology, Wallingford, IH Report 121 (raport z 1992 r. dla MAFF). Niedostępne.
- BAWiki, Bundesanstalt für Wasserbau: hasło „Parde coefficient”. http://wiki.baw.de/en/index.php/Parde_coefficient
- BIPM (2019) The International System of Units (SI), wyd. 9, tab. 8 (jednostki spoza SI akceptowane do użytku z SI:
  doba, 1 d = 86 400 s). https://www.bipm.org/documents/20126/41483022/SI-Brochure-9-EN.pdf
- Burn D.H. (1997) Catchment similarity for regional flood frequency analysis using seasonality measures. Journal of
  Hydrology 202, 212–230. Niedostępne.
- Dynowska I. (1971) Typy reżimów rzecznych w Polsce. Zeszyty Naukowe UJ, Prace Geograficzne 28. Niedostępne.
- Dynowska I. (1997) Reżim odpływu rzecznego. W: Atlas Rzeczypospolitej Polskiej. Główny Geodeta Kraju, Warszawa.
  Niedostępne.
- Hall J., Blöschl G. (2018) Spatial patterns and characteristics of flood seasonality in Europe. Hydrology and
  Earth System Sciences 22, 3883–3901. https://hess.copernicus.org/articles/22/3883/2018/
- Hydrolog, decyzje architektoniczne: [ADR-0029](../decisions/0029-station-analyses-for-obserwator.md) (analizy stacji dla Obserwatora: dzień bez wartości), [ADR-0031](../decisions/0031-regime-seasonality-harmonics-sens-slope-and-baseflow.md) (reżim,
  sezonowość, harmoniki), [ADR-0041](../decisions/0041-implausible-rating-curves-flagged-not-refused.md) (mało wiarygodne krzywe przepływu), [ADR-0063](../decisions/0063-the-station-statistics-by-specs.md) (statystyki stacji według
  specyfikacji), katalog `docs/decisions/`; ścieżki obliczeń [`docs/COMPUTATION_PATHS.md`](../COMPUTATION_PATHS.md), p. 3.8 (punkt startowy
  krzywej natężenia przepływu).
- IMGW-PIB: dane publiczne i opisy formatów (`hydrologia_info_ogolne.txt`), Rocznik Hydrologiczny.
  https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/
- IMGW-PIB: Słownik dla mediów — najważniejsze pojęcia i zwroty w hydrologii, hasło 54 (rok hydrologiczny).
  https://www.imgw.pl/sites/default/files/inline-files/slownik-dla-mediow_chok.pdf
- ISO 1100-2:2010 Hydrometry – Measurement of liquid flow in open channels – Part 2: Determination of the
  stage-discharge relationship. Niedostępne.
- Pardé M. (1933) Fleuves et rivières. Armand Colin, Paryż. Niedostępne.
- Perz A. (2019) Cechy reżimu odpływu rzek Kotliny Kłodzkiej. Badania Fizjograficzne, Seria A – Geografia Fizyczna
  10 (A70), 65–83. doi:10.14746/bfg.2019.10.6
- Piątek G. (1996) Sezonowa zmienność stanów wody polskich rzek przymorskich. Badania Fizjograficzne nad Polską
  Zachodnią, Seria A, Geografia Fizyczna 47, 93–100. https://bibliotekanauki.pl/articles/2095701.pdf
- Pomianowski K., Rybczyński M., Wóycicki K. (1939) Hydrologia, cz. III: Hydrografia i hydrometria wód powierzchniowych. Warszawa, rozdz. 11 i 12.
  http://bcpw.bg.pw.edu.pl/Content/702/09prwhIII_podzial.pdf
- Robson A., Reed D. (1999) Flood Estimation Handbook, t. 3: Statistical procedures for flood frequency estimation.
  Institute of Hydrology, Wallingford. Niedostępne.
- Sumner G., Homar V., Ramis C. (2001) Precipitation seasonality in eastern and southern coastal Spain. International
  Journal of Climatology 21, 219–247.
- Walsh R.P.D., Lawler D.M. (1981) Rainfall seasonality: description, spatial patterns and change through time.
  Weather 36(7), 201–208. Niedostępne.
- Wilks D.S. (2011) Statistical Methods in the Atmospheric Sciences, wyd. 3. Academic Press, Oxford. Niedostępne.
- WMO (2010) Manual on Stream Gauging, t. II: Computation of Discharge. WMO-No. 1044, Genewa.
  https://library.wmo.int/idurl/4/32726
- Wrzesiński D. (2017) Typologia reżimu odpływu rzek w Polsce w podejściu nadzorowanym i nienadzorowanym. Badania
  Fizjograficzne, Seria A – Geografia Fizyczna 8 (A68), 253–264. doi:10.14746/bfg.2017.8.19
- Wrzesiński D. (2018) Typologia reżimu odpływu rzek w Polsce w różnych fazach oscylacji północnoatlantyckiej. Badania
  Fizjograficzne, Seria A – Geografia Fizyczna 9 (A69), 249–261. doi:10.14746/bfg.2018.9.19
