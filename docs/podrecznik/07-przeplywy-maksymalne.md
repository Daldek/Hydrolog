# 7. Przepływy maksymalne prawdopodobne

Od wersji 0.14.0 analizę częstości wezbrań (ang. *flood frequency analysis*), czyli przepływy maksymalne
roczne o określonym prawdopodobieństwie przewyższenia $Q_{p\%}$, liczy
[Statystyk](https://github.com/Daldek/Statystyk), narzędzie rodziny Nogat do statystyk szeregów
czasowych, poleceniem `statystyk series frequency`: pozycje wykreślne, momenty i L-momenty próby, rozkłady
GEV, logarytmiczno-normalny, Pearsona typu III i Weibulla, estymacja metodą momentów, L-momentów,
największej wiarygodności i najmniejszych kwadratów, statystyka Andersona–Darlinga, test
Kołmogorowa–Smirnowa, kryterium Akaikego oraz przedziały ufności kwantyli (metoda delta i bootstrap).
Jednorodność i trend ciągu maksimów przed dopasowaniem rozkładu sprawdzają `statystyk series trend`
i `statystyk series homogeneity` (rozdział 10). Wzory tych analiz, ich stałe, zakresy i źródła podaje
katalog wzorów Statystyka ([`docs/FORMULAS.md`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md));
ramki tego podręcznika powstają tylko ze specyfikacji wzorów Hydrologa.

Polecenie `hydrolog stats flood-frequency` działa w wersjach 0.14.x jako przestarzała nazwa polecenia
`statystyk series frequency`: zwraca jego wynik z ostrzeżeniem `deprecated` i zniknie w wersji 0.15.0.
Pełny tekst tego rozdziału, z teorią, zakresem stosowalności i przykładami dla wodowskazów Polana na
Czarnej (metodyka KZGW 2017) i Świerzawa na Kaczawie, zawiera podręcznik Hydrologa 0.13.0:
[07-przeplywy-maksymalne.md](https://github.com/Daldek/Hydrolog/blob/v0.13.0/docs/podrecznik/07-przeplywy-maksymalne.md).

Przepływy charakterystyczne, niżówki i rozkład minimów rocznych, które Hydrolog nadal liczy, omawia
rozdział 8.

## 7.1. Rok hydrologiczny i ekstrema roczne w Hydrologu

Hydrolog nadal wyznacza rok hydrologiczny i ekstrema roczne, z których liczy przepływy charakterystyczne
i rozkład minimów rocznych (rozdział 8). Ekstrema liczy się w latach hydrologicznych, nie kalendarzowych:
wezbranie roztopowe z przełomu zimy i wiosny należy wtedy w całości do jednego roku.

<!-- spec:hydrological_year -->

<a id="spec-hydrological_year"></a>

> **Rok hydrologiczny daty** · wzór grupy B `hydrological_year` (Tier B, CMP-2.2)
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
> Funkcja `hydrolog.statistics._hydrological_year.hydrological_year`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:hydrological_year -->

IMGW-PIB publikuje przepływy charakterystyczne półroczy (zimowego XI–IV i letniego V–X) wyznaczone ze
wszystkich obserwacji i pomiarów, a więc ekstrema bliskie wartościom chwilowym. Hydrolog przyjmuje za
maksimum (minimum) roczne większe (mniejsze) z ekstremów obu półroczy, a rok z jednym półroczem pomija
i wymienia, bo brakujące półrocze mogło zawierać ekstremum:

<!-- spec:half_year_annual_extremes -->

<a id="spec-half_year_annual_extremes"></a>

> **Ekstrema roczne z charakterystyk półroczy** · wzór grupy B `half_year_annual_extremes` (Tier B, CMP-2.2)
>
> **Definicja:** Maksima (minima) roczne z charakterystyk półroczy IMGW-PIB: większa (mniejsza) z wartości półrocza zimowego i letniego każdego roku, który ma obie. (źr. 1)
>
> **Konwencja:** Przy równości przyjmuje się wartość zimową, z datą z jej półrocza; rok z tylko jednym półroczem jest pomijany i wymieniony w `incomplete_years`.
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. IMGW-PIB, public hydrological data: POLR_publiczne_format.txt (file of 2026-04-29), PLWSKP 13 winter half-year XI-IV, 14 summer half-year V-X, 15 year; PLWSKEX 1 minimum, 2 mean, 3 maximum; a value 99999.999 or NULL is a break in observations <https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/polroczne_i_roczne/POLR_publiczne_format.txt>
>
> Funkcja `hydrolog.statistics.characteristic.annual_extremes_from_half_years`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:half_year_annual_extremes -->

Z szeregu dobowego (np. eksportu Obserwatora) ekstremum roku jest skrajnym średnim przepływem dobowym,
i to tylko z lat, które mają wartość w co najmniej 300 dniach i nie są ucięte na początku ani końcu zapisu.
Regułę opisuje ramka `days_of_usable_years` w [rozdziale 8](08-przeplywy-charakterystyczne-nizowki.md#spec-days_of_usable_years).
Maksimum roku z brakami bywa niższe od prawdziwego, dlatego wynik podaje, które z użytych lat je mają
i ile dni zmierzono (`years_with_missing_days`), a uwaga `extreme_left_out` wskazuje pominięty rok z wezbraniem
wyższym niż wszystkie użyte.

**Granica 300 dni jest łagodniejsza od stosowanych.** Metodyka KZGW (2017, s. 6–9) bierze najwyższy przepływ
każdego roku z co najmniej 30 lat i nie mówi, co zrobić z rokiem z brakami. W opracowaniu według niej, gdy każde
maksimum ma być na pewno najwyższe w roku, podaje się `--min-year-days 366`. Domyślna granica zyskuje względem
niej lata i zmierzone wezbrania, a traci tę pewność.

Średnia dobowa spłaszcza kulminację, tym bardziej, im szybciej reaguje zlewnia. Polska metodyka
(KZGW 2017) definiuje przepływ maksymalny roczny jako najwyższą w roku wartość przepływu chwilowego lub
dobowego, a w praktyce posługuje się kulminacjami. Polecenia Hydrologa i Statystyka czytają oba rodzaje
danych: `--half-year-file` (charakterystyki półroczne IMGW-PIB w eksporcie Obserwatora), `--input-file`
z `--date-column` (szereg dobowy) albo `--values` (gotowe ekstrema roczne).

## Źródła

- IMGW-PIB. Dane publiczne, dane hydrologiczne, opis `hydrologia_info_ogolne.txt` (rok hydrologiczny
  i półrocza). https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/
- KZGW (2017). *Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym
  prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych oraz identyfikacji
  modeli transformacji opadu w odpływ* (oprac. K. Banasik, A. Wałęga, S. Węglarczyk, B. Więzik,
  Stowarzyszenie Hydrologów Polskich), załącznik 2 do OPZ, wersja ujednolicona. Krajowy Zarząd Gospodarki
  Wodnej, Warszawa.
  https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf
