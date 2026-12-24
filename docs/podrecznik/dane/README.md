# Dane przykładów podręcznika

Każdy plik ma tu swoją sekcję: pochodzenie, polecenie eksportu, data, wiersze atrybucji dostawcy i licencja. W
katalogu są tylko dane otwarte i dane umowne, przyjęte do przykładu. Danych, których dostawca nie udostępnia do
każdego użytku, podręcznik nie rozpowszechnia: podaje polecenie, którym czytelnik pobierze je sam.

## Opad jednej doby na pięciu posterunkach (rozdz. 2, przykład 2.1)

Plik `kamiennik_opad_umowny.csv`: **dane umowne**. Położenia posterunków A–E (`x` na wschód, `y` na północ, układ
PL-1992, EPSG:2180, w metrach) i sumy opadu `precipitation_mm` [mm] przyjęto do przykładu; nie są to pomiary ani
położenia istniejących posterunków. Format opcji `--stations-file` polecenia `hydrolog precip areal`.

Pola wieloboków Thiessena i siatka IDW z przykładu 2.1 pochodzą z granicy zlewni Kamiennika po Świerzawę,
wyznaczonej przez Hydrograf z numerycznego modelu terenu (37,2234 km², PL-1992). Wielobok posterunku to część zlewni
przycięta półpłaszczyznami symetralnych odcinków łączących go z pozostałymi posterunkami; siatka to środki kwadratów
kilometrowej siatki PL-1992 (współrzędne kończące się na 500 m), które leżą w granicy zlewni.

## Vidnavka — Vidnava (ČHMÚ 0-203-1-309000)

Wodowskaz przy granicy z Polską, zlewnia 151,88 km² (metadane ČHMÚ, `PLO_STA`), kod hydrograficzny 2-04-04-0570.
Pliki (rozdziały 8, 9 i 12):

- `vidnavka_vidnava_HQ_dobowe_1956_2025.csv` — stan wody `H [cm]` i przepływ średni dobowy `Q [m3/s]` z kolumnami
  statusu, lata hydrologiczne 1956–2025 (1 listopada 1955 – 31 października 2025). Przepływ ma każdy dzień; stany są z
  lat hydrologicznych 1991–1994 i 2005–2025, pozostałe dni mają status `missing`. Kolumna `year` to rok kalendarzowy.
- `vidnavka_vidnava_Q_polroczne_2005_2025.csv` — charakterystyki półroczy (`period`: `winter` XI–IV, `summer` V–X) i
  średnia roku (`annual`) policzone z przepływów godzinnych ČHMÚ (`QH`), w układzie kolumn, który czyta
  `--half-year-file`. Każda godzina półroczy 2005–2025 ma wartość. Granice półroczy są w UTC, daty ekstremów to pierwsza
  godzina, w której wystąpiły.

Eksport Obserwatorem, 24 grudnia 2026 r., z katalogu danych z publicznym zbiorem ČHMÚ `cz.chmu.hydro_daily`
(`KATALOG_DANYCH` to katalog danych Obserwatora, wersja szeregu `2026-05-21_5fa55ce7`):

```sh
obserwator series export --root KATALOG_DANYCH --dataset cz.chmu.hydro_daily --station 0-203-1-309000 --variables H,Q --start 1955-11-01 --end 2025-10-31 --format csv --output vidnavka_vidnava_HQ_dobowe_1956_2025.csv
```

Półrocza policzono z plików rocznych `H_0-203-1-309000_HQ_RRRR.json` (2004–2025) z
https://opendata.chmi.cz/hydrology/historical/data/hourly/:

```python
import json
from collections import defaultdict

polrocza = defaultdict(list)
for rok in range(2004, 2026):
    with open(f"H_0-203-1-309000_HQ_{rok}.json") as plik:
        szeregi = json.load(plik)["tsList"]
    przeplyw = next(s for s in szeregi if s["tsConID"].startswith("Q"))
    for czas, q in przeplyw["tsData"]["data"]["values"]:
        miesiac = int(czas[5:7])
        hydrologiczny = int(czas[:4]) + (miesiac >= 11)
        polrocza[hydrologiczny, "summer" if 5 <= miesiac <= 10 else "winter"].append((czas, q))

for klucz, godziny in sorted(polrocza.items()):
    wartosci = [q for _, q in godziny]
    print(klucz, min(wartosci), round(sum(wartosci) / len(wartosci), 3), max(wartosci))
```

Wiersze atrybucji dostawcy (zapisane w kolumnach plików):

- Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)
- Dane ČHMÚ zostały przetworzone

## Šlapanka — Mírovka (ČHMÚ 0-203-1-156000)

Dopływ Sázavy na Wyżynie Czesko-Morawskiej, zlewnia 252,88 km². Plik (rozdział 8, przykład 8.5):

- `slapanka_mirovka_Q_dobowe_1956_2025.csv` — przepływ średni dobowy `Q [m3/s]`, lata hydrologiczne 1956–2025, każdy
  dzień z wartością.

Eksport jak wyżej:

```sh
obserwator series export --root KATALOG_DANYCH --dataset cz.chmu.hydro_daily --station 0-203-1-156000 --variables Q --start 1955-11-01 --end 2025-10-31 --format csv --output slapanka_mirovka_Q_dobowe_1956_2025.csv
```

Wiersze atrybucji: te same co dla Vidnavy.

## Šumperk, temperatura powietrza (ČHMÚ 0-203-0-11705)

Stacja na wysokości 328 m n.p.m. Plik (rozdział 9, p. 9.6):

- `sumperk_Tmean_dobowe_1991_2020.csv` — średnia dobowa temperatura powietrza `Tmean [degC]`, lata hydrologiczne
  1991–2020, każdy dzień z wartością.

```sh
obserwator series export --root KATALOG_DANYCH --dataset cz.chmu.meteo_daily --station 0-203-0-11705 --variables Tmean --start 1990-11-01 --end 2020-10-31 --format csv --output sumperk_Tmean_dobowe_1991_2020.csv
```

Wersja szeregu `2026-09-04_9bb50954`. Wiersze atrybucji: te same co dla Vidnavy.

## Kamiennik i sieć do punktu A: hipsometria i cieki (rozdz. 1 i 6)

Pliki `kamiennik_hipsometria.csv`, `kamiennik_siec_1km2.csv`, `kamiennik_siec_0_1km2.csv` i `nysa_szalona_siec.json`
wyznaczył Hydrograf z numerycznego modelu terenu i BDOT10k. Opad projektowy, przekroje odcinków i współczynnik
Kerby’ego w `nysa_szalona_siec.json` są umowne.

- Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT, BDOT10k; dane przetworzone

## Studium hydrogramu projektowego Kamiennika (rozdz. 12, p. 12.1)

Plik `kamiennik_studium.jsonl`: 19 wywołań `hydrograph generate` w formacie JSON Lines polecenia
`hydrolog commands batch` (jedno `{"command": ..., "options": {...}}` w wierszu), z plikiem zlewni
`tests/fixtures/kamiennik.json` podanym ścieżką względną wobec katalogu tego pliku. Wiersze 1–5: model
SCS dla prawdopodobieństw 10, 2, 1, 0,5 i 0,1 %; wiersze 6–10: metoda Lutza dla tych samych
prawdopodobieństw; wiersze 11–19: warianty tabeli „Co najbardziej zmienia wynik” w jej kolejności.

Wysokości opadu są **umowne** (rozdz. 2, przykład 2.3): 60, 88, 100, 112 i 140 mm, górna granica 125 mm i krzywa
$100\,(D/720)^{1/3}$ mm zaokrąglona do 0,1 mm. Nie są to opady projektowe Kamiennika.

```sh
hydrolog commands batch --input-file docs/podrecznik/dane/kamiennik_studium.jsonl --output kamiennik_wyniki.jsonl
```
