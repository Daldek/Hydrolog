# 12. Studia przypadków

Poprzednie rozdziały omawiały metody po kolei, każdą na przykładzie. Ten rozdział składa je w dwa
zadania, które w praktyce wykonuje się w całości:

- **12.1. Hydrogram projektowy zlewni niekontrolowanej** (ang. *ungauged catchment*): Kamiennik po
  przekrój w Świerzawie, 37,22 km², bez wodowskazu. Przepływ o zadanym prawdopodobieństwie
  przewyższenia wyznacza się z opadu (rozdziały 1–6), a wynik trzeba podać razem z jego niepewnością.
- **12.2. Charakterystyka hydrologiczna przekroju kontrolowanego**: wodowskaz ČHMÚ Vidnava na
  Vidnavce (0-203-1-309000), lata hydrologiczne 1956–2025. Te same pytania rozstrzyga się tu statystyką
  obserwacji (rozdziały 7–9).
- **12.3. Zestawienie obu dróg**: co mówi statystyka wodowskazu z innej zlewni sudeckiej o hydrogramie
  Kamiennika, a czego nie mówi.

Charakterystyki zlewni i przepływy wodowskazu są rzeczywiste, a opad projektowy jest umowny (rozdział 2,
przykład 2.3). Liczby tego rozdziału policzono w grudniu 2026 r. Hydrologiem i Statystykiem w wersjach
rozwojowych po 0.16.0 i 0.3.0. Każda pochodzi z polecenia podanego obok, więc można ją powtórzyć; analizy
częstości, trendu i jednorodności liczy Statystyk poleceniem `statystyk …` (rozdziały 7 i 10). Statystyki opadów
stacji (sumy, normy, SPI) liczy Meteorolog; omawia je rozdział 11, a ten rozdział ich nie używa.

## 12.1. Hydrogram projektowy Kamiennika w Świerzawie

**Zadanie.** Wyznaczyć hydrogram odpływu bezpośredniego Kamiennika w przekroju zamykającym w
Świerzawie dla prawdopodobieństwa przewyższenia $p$ = 1 %, podać przepływy dla kilku innych
prawdopodobieństw i ocenić, które założenia najbardziej zmieniają wynik. Zlewnia nie ma wodowskazu,
więc nie ma z czym skalibrować modelu; wynik jest tak dobry jak jego założenia.

### Krok 1. Dane zlewni

Charakterystyki zlewni zebrano w karcie zlewni (rozdział 1, p. 1.9) i w pliku
`tests/fixtures/kamiennik.json` (format `WatershedParameters`), który czytają wszystkie polecenia tego
studium. Każdy krok używa innej części pliku:

| Pole pliku | Wartość | Krok, który go używa |
|---|---|---|
| `area_km2` | 37,22 km² | splot: przeliczenie opadu efektywnego na przepływ (rozdz. 5) |
| `cn` | 65 (AMC II) | straty SCS-CN (rozdz. 3, p. 3.11) |
| `flow_path_length_km`, `flow_path_slope_m_per_m` | 15,88 km; 0,0114 m/m | czas koncentracji: Kirpich, część korytowa Kerby’ego–Kirpicha (rozdz. 4) |
| `overland_length_km`, `overland_slope_m_per_m`, `retardance` | 0,3 km; 0,082 m/m; 0,4 | spływ po stoku w metodzie Kerby’ego–Kirpicha (rozdz. 4) |
| `flow_path_equal_area_slope_m_per_m`, `Lc_km`, `manning_n`, `urban_pct`, `forest_pct` | 0,00848 m/m; 6,76 km; 0,035; 1 %; 57,4 % | parametry Nasha metodą Lutza (rozdz. 5, p. 5.6) |

Wartości geometryczne pochodzą z Hydrografu (granica zlewni, droga spływu i spadki z NMT GUGiK);
pozostałe są przyjęciami omówionymi w poprzednich rozdziałach: CN 65 dla warunków przeciętnych w
rozdziale 3, współczynnik Kerby’ego 0,4 w rozdziale 4 (p. 4.8), $n$ Manninga 0,035 w rozdziale 5
(przykład 5.7). Błąd w tym pliku przenosi się na każdy dalszy krok, dlatego przed obliczeniami warto
porównać go z mapą i z kartą zlewni.

### Krok 2. Opad projektowy

Wysokość opadu o zadanym czasie trwania i prawdopodobieństwie odczytuje się z atlasu dla punktu przekroju, w
Polsce np. z PMAXTP (rozdział 2, p. 2.3). Studium bierze wysokości umowne z przykładu 2.3, więc jego wynik
pokazuje metodę, a nie przepływ projektowy Kamiennika. Dla czasu trwania 720 min:

| $p$ | 10 % | 2 % | 1 % | 0,5 % | 0,1 % |
|---|---|---|---|---|---|
| kwantyl [mm] | 60 | 88 | 100 | 112 | 140 |
| górna granica przedziału ufności [mm] | 66 | 106 | 125 | 146 | 185 |

Im mniejsze $p$, tym szerszy przedział: przy 10 % górna granica przewyższa kwantyl o 10 %, przy 1 % o
25 %, przy 0,1 % o 32 %. Ta niepewność wchodzi do wyniku razem z opadem (krok 7).

### Krok 3. Czas trwania i kształt deszczu

Rozdział 2 (p. 2.5) sprawdził obliczeniem krytyczny czas trwania deszczu dla modelu SCS: największą
kulminację daje deszcz 720-minutowy (50,33 m³/s), a 1080-minutowy niewiele mniejszą (50,12 m³/s).
Hietogram Beta (2; 5) z krokiem 10 min daje spośród czterech kształtów najwyższą falę (p. 2.4). Studium
przyjmuje więc deszcz 720-minutowy o rozkładzie Beta (2; 5), bez redukcji obszarowej (zlewnia ma
37 km², p. 2.1).

### Krok 4. Straty, czas koncentracji i hydrogram jednostkowy

- Straty: SCS-CN, CN 65, AMC II, $\lambda$ = 0,2: retencja maksymalna 136,77 mm, straty początkowe
  27,35 mm (rozdział 3).
- Czas koncentracji: metoda Kerby’ego–Kirpicha, 208,63 min — z sześciu metod najbliższa danym
  źródłowym Kamiennika; poza nimi jest tylko spadek stoku (rozdział 4, p. 4.10).
- Hydrogram jednostkowy: model SCS jako wariant podstawowy; metoda Lutza (Nash, $n$ = 3,587,
  $K$ = 104,30 min z charakterystyk zlewni, przykład 5.7) jako drugi model, który rozdział 5 (p. 5.8)
  uzasadnia dla zlewni quasi-naturalnej z przewagą lasu, jaką jest Kamiennik.

Wariant podstawowy liczy jedno polecenie:

```sh
hydrolog hydrograph generate --watershed-file tests/fixtures/kamiennik.json --tc-method kerby_kirpich --hyetograph-type beta --total-mm 100 --duration-min 720 --timestep-min 10
```

Kulminacja 50,33 m³/s przychodzi po 410 min od początku opadu; opad efektywny 25,20 mm, współczynnik
odpływu 0,252, objętość odpływu bezpośredniego 938 166 m³, o 0,02 % więcej niż opad efektywny razy
powierzchnia (937 979 m³; bilans objętości, rozdział 5, p. 5.2). Wynik ma jedną uwagę, `outside_applicability`:
spadek stoku 0,082 leży poza danymi Kerby’ego.

### Krok 5. Przepływy dla kilku prawdopodobieństw

To samo polecenie z wysokościami opadu z kroku 2 (`--total-mm`), dla modelu SCS i dla metody Lutza
(`--uh-model nash --nash-estimation lutz` bez `--tc-method`, bo model Nasha nie używa czasu
koncentracji):

| $p$ | $P$ [mm] | $P_e$ [mm] | $C$ | SCS: $Q_{max}$ [m³/s] (czas [min]) | Nash–Lutz: $Q_{max}$ [m³/s] (czas [min]) | Objętość [m³] |
|---|---|---|---|---|---|---|
| 10 % | 60 | 6,29 | 0,105 | 13,39 (450) | 7,91 (620) | 234 193 |
| 2 % | 88 | 18,63 | 0,212 | 37,69 (420) | 22,96 (590) | 693 567 |
| 1 % | 100 | 25,20 | 0,252 | 50,33 (410) | 30,90 (590) | 938 166 |
| 0,5 % | 112 | 32,36 | 0,289 | 64,04 (410) | 39,53 (580) | 1 204 674 |
| 0,1 % | 140 | 50,88 | 0,363 | 99,08 (400) | 61,73 (570) | 1 893 967 |

(objętość z modelu SCS; metoda Lutza daje objętości mniejsze o ok. 0,02 %).

**Jak czytać tabelę.** Opad o $p$ = 0,1 % jest 2,3 raza większy od opadu o $p$ = 10 %, a kulminacja —
7,4 raza (SCS) albo 7,8 raza (Nash–Lutz). To skutek nieliniowości metody SCS-CN: straty początkowe
(27,35 mm) są stałe, więc z każdym kolejnym milimetrem opadu większa jego część odpływa, a
współczynnik odpływu rośnie od 0,105 do 0,363 (rozdział 3, p. 3.4). Przepływu o innym prawdopodobieństwie
nie można więc otrzymać, mnożąc $Q_{1\%}$ przez stosunek opadów; każde prawdopodobieństwo liczy się
osobno. Stosunek kulminacji obu modeli jest za to prawie stały (0,59–0,62): model rozkłada w czasie tę
samą objętość, a o tym, ile wody odpłynie, decydują opad i straty.

### Krok 6. Co najbardziej zmienia wynik

Każdy wiersz tabeli zmienia jedno założenie wariantu podstawowego ($p$ = 1 %, 50,33 m³/s), a
pozostałe zostawia bez zmian:

| Zmienione założenie | Opcja polecenia | $Q_{max}$ [m³/s] | Zmiana | Czas kulminacji [min] |
|---|---|---|---|---|
| — (wariant podstawowy) | — | 50,33 | — | 410 |
| opad: górna granica przedziału ufności, 125 mm | `--total-mm 125` | 79,83 | +58,6 % | 400 |
| wilgotność przed opadem: AMC I (sucho) | `--amc I` | 9,38 | −81,4 % | 490 |
| wilgotność przed opadem: AMC III (mokro) | `--amc III` | 99,74 | +98,2 % | 380 |
| czas koncentracji: Kirpich, 187,13 min | `--tc-method kirpich` | 52,15 | +3,6 % | 400 |
| czas koncentracji: NRCS, 399,39 min | `--tc-method nrcs` | 37,44 | −25,6 % | 540 |
| hydrogram jednostkowy: Nash–Lutz | `--uh-model nash --nash-estimation lutz` | 30,90 | −38,6 % | 590 |
| hydrogram jednostkowy: Clark, $R/t_c$ = 1 | `--uh-model clark --clark-r-tc-ratio 1` | 34,41 | −31,6 % | 490 |
| hietogram blokowy | `--hyetograph-type block` | 40,80 | −18,9 % | 760 |
| hietogram Eulera typu II (krzywa z przykładu 2.3) | `--hyetograph-type euler_ii --depth-duration-mm …` | 42,07 | −16,4 % | 360 |
| czas trwania 1080 min, 114,5 mm | `--duration-min 1080 --total-mm 114.5` | 50,12 | −0,4 % | 530 |

Uwagi `outside_applicability` dotyczą czasu koncentracji (rozdział 4, p. 4.10): przy Kerbym–Kirpichu spadku stoku,
przy Kirpichu powierzchni, długości i spadku, przy NRCS powierzchni. Wariant Nash–Lutz nie używa $t_c$ i nie ma uwag.

**Wnioski.**

- Najwięcej zmieniają wilgotność zlewni przed opadem i wysokość opadu: od 9 do 100 m³/s przy tym
  samym deszczu projektowym i do 80 m³/s przy górnej granicy przedziału ufności. Obie wielkości działają przez
  straty SCS-CN, czyli przez objętość odpływu. Asymetria (−81 % wobec +98 %) wynika z samego
  przeliczenia AMC: retencja $S$ rośnie przy AMC I ze 137 do 326 mm (2,4 raza), a przy AMC III maleje
  do 59 mm (0,43 raza). AMC II nie jest więc wartością środkową, tylko umową; dla wezbrania
  projektowego bronić trzeba raczej wiersza AMC III niż wariantu podstawowego.
- Wybór hydrogramu jednostkowego zmienia kulminację o ok. jedną trzecią, a wybór metody czasu
  koncentracji o jedną czwartą; obie decyzje przesuwają też kulminację w czasie, ale nie zmieniają
  objętości.
- Kształt deszczu zmienia kulminację o 16–19 %, a czas trwania w pobliżu krytycznego — prawie wcale
  (krok 3 dobrał go właśnie tak, by kulminacja była największa).
- Te wpływy nie są niezależne i nie sumują się; tabela pokazuje, gdzie szukać danych, a nie przedział
  ufności wyniku. Najwięcej da tu rozpoznanie wilgotności i gleb (rozdział 3) oraz kalibracja
  hydrogramu jednostkowego na wezbraniach zlewni podobnej (KZGW 2017; rozdział 5, p. 5.8).

### Krok 7. Całe studium jednym poleceniem

Wszystkie 19 obliczeń kroków 5 i 6 zawiera plik `docs/podrecznik/dane/kamiennik_studium.jsonl`: jeden
wiersz to jedno wywołanie `hydrograph generate` z opcjami pod nazwami z katalogu poleceń (dodatek E).
Polecenie `commands batch` uruchamia je w jednym procesie i zapisuje wynik każdego w osobnym wierszu
pliku wynikowego, w tej samej kolejności (wiersze 1–5: model SCS dla $p$ od 10 do 0,1 %; 6–10: metoda
Lutza; 11–19: warianty kroku 6 w kolejności tabeli):

```sh
hydrolog commands batch --input-file docs/podrecznik/dane/kamiennik_studium.jsonl --output kamiennik_wyniki.jsonl
```

Ścieżka pliku zlewni w wywołaniach jest względna wobec katalogu pliku `kamiennik_studium.jsonl`, więc
nie zależy od katalogu roboczego.
Każdy wiersz wyniku jest kopertą `hydrolog-result/1` z polem `formula_versions` (dodatek D) i z
uwagami wyniku; wszystkie 19 wywołań kończy się bez błędu. Taki plik dokumentuje studium lepiej niż
opis słowny: zapisuje każde założenie i pozwala powtórzyć obliczenie po zmianie danych, np. z wysokościami
opadu z atlasu w miejsce umownych.

### Krok 8. Raport obliczeniowy

Polecenie `report generate` liczy hydrogram tak jak `hydrograph generate` (te same opcje) i zapisuje
polski raport w Markdown: parametry zlewni, czas koncentracji, hietogram, opad efektywny, hydrogram
jednostkowy, splot, wynik i bilans wodny, ze wzorami z podstawionymi wartościami i z tabelami rzędnych.
Wysokość umowna nie ma dostawcy. Gdy pochodzi z atlasu, wiersze przypisania dostawcy podaje się opcją
`--attribution`, wszystkie, jakich wymaga regulamin źródła; dla wysokości z PMAXTP są w wyniku
`obserwator pmaxtp fetch` (pole `attribution`):

```sh
hydrolog report generate --output raport_kamiennik.md --watershed-file tests/fixtures/kamiennik.json --tc-method kerby_kirpich --hyetograph-type beta --total-mm 100 --duration-min 720 --timestep-min 10
```

Raport ma osiem rozdziałów, a z opcją `--attribution` kończy się częścią „Źródła danych” z podanymi wierszami.
Raport dokumentuje jeden wariant; tabele kroków 5 i 6 trzeba dołączyć do
opracowania osobno.

### Co podać w wyniku

Wynik studium zlewni niekontrolowanej jest pełny, gdy podaje:

- przepływ kulminacyjny, czas jego wystąpienia i objętość fali, z prawdopodobieństwem przewyższenia;
- opad: źródło (atlas i jego edycja, metoda), punkt, czas trwania, wysokość, kształt hietogramu i krok;
- straty: CN, AMC, $\lambda$; czas koncentracji z metodą; model hydrogramu jednostkowego z parametrami;
- warianty z kroku 6 albo przynajmniej rozrzut modeli i warunków wilgotnościowych;
- wersję Hydrologa i wersje wzorów (`formula_versions`), uwagi wyniku oraz wiersze przypisania danych.

## 12.2. Wodowskaz Vidnavka — Vidnava: charakterystyka hydrologiczna przekroju

**Zadanie.** Opisać reżim przepływu w przekroju wodowskazowym: przepływy charakterystyczne, rozkład
odpływu w roku i jego objętości, składową podziemną, niżówki i przepływy maksymalne o określonym
prawdopodobieństwie przewyższenia. Dane: pliki `docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv`
(przepływy średnie dobowe) i `docs/podrecznik/dane/vidnavka_vidnava_Q_polroczne_2005_2025.csv` (charakterystyki półroczne policzone
z przepływów godzinnych), oba z otwartych danych ČHMÚ (opis: [`docs/podrecznik/dane/README.md`](dane/README.md)).

### Krok 1. Kontrola danych

Wszystkie 70 lat hydrologicznych 1956–2025 jest kompletnych: każdy dzień ma przepływ. Przepływy godzinne są od 2004 r.,
więc pełne półrocza mają lata 2005–2025. Przepływy charakterystyczne liczy się z lat 1991–2020, jak w rozdziale 8, a
maksima roczne — z całego zapisu, bo do analizy częstości liczy się długość ciągu (rozdział 7).

Dwa rodzaje danych są ze sobą zgodne: w żadnym z 21 wspólnych lat największy przepływ godzinny nie jest mniejszy od
największego dobowego. Różnica jest za to duża. Mediana stosunku maksimum godzinnego do dobowego wynosi 1,64, a w roku
2024 maksima to 316 i 108 m³/s (2,93 raza). Analiza częstości z maksimów dobowych opisuje więc średnie z doby, a nie
kulminacje; krok 5 pokazuje, ile to znaczy.

### Krok 2. Przepływy charakterystyczne, krzywa czasu trwania, niżówki

Rozdział 8 policzył je dla lat 1991–2020 z przepływów dobowych (przykłady 8.1–8.6); najważniejsze wartości:

| Wielkość | Wartość | Skąd |
|---|---|---|
| $SSQ$ | 1,650 m³/s | `stats characteristic`, przykład 8.1 |
| $SWQ$; $WWQ$ | 21,15 m³/s; 112 m³/s (7.07.1997) | jw. |
| $SNQ$; $NNQ$ | 0,364 m³/s; 0,113 m³/s (1.12.2019) | jw. |
| mediana przepływu dobowego $Q_{50\%}$; $Q_{70\%}$; $Q_{95\%}$ | 1,06; 0,74; 0,35 m³/s | `statystyk series duration-curve`, przykład 8.2 |
| niżówki poniżej $SNQ$ | 25 zdarzeń w 12 z 30 lat; najdłuższa 73 dni (2015) | `stats low-flow-sequences`, przykład 8.3 |
| minimum roczne o okresie powtarzalności 100 lat | 0,118 m³/s (95 %: 0,062–0,175) | `stats low-flow`, przykład 8.4 |
| wskaźnik odpływu podziemnego BFI | 0,619 ($\alpha$ = 0,925); 0,520 ($\alpha$ = 0,98) | `stats baseflow`, przykład 8.6 |

Mediana jest niższa od średniej, a średnia jest przekraczana przez mniej niż 30 % dni: odpływ niosą w
dużej części krótkie wezbrania. Ok. 60 % objętości odpływu to składowa wolna (BFI 0,619).

### Krok 3. Reżim odpływu

```sh
hydrolog stats regime --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --first-year 1991 --last-year 2020
```

| | XI | XII | I | II | III | IV | V | VI | VII | VIII | IX | X |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| $\bar Q$ miesiąca [m³/s] | 1,046 | 0,996 | 1,070 | 1,255 | 2,063 | 2,620 | 2,255 | 2,174 | 2,378 | 1,195 | 1,480 | 1,254 |
| współczynnik Pardégo | 0,634 | 0,604 | 0,649 | 0,761 | 1,251 | 1,588 | 1,367 | 1,318 | 1,441 | 0,724 | 0,897 | 0,760 |

Średni przepływ okresu wynosi 1,650 m³/s, udział marca i kwietnia w odpływie 0,237, a wskaźnik
sezonowości Walsha i Lawlera 0,333 (rozdział 9, p. 9.4). Hydrolog zalicza Vidnavkę w Vidnavie do typu
4 według Dynowskiej, **niwalno-pluwialnego** (rozdział 9, p. 9.3): miesiącem wiosennym jest kwiecień
($K$ = 1,588, roztopy), a lipiec ma współczynnik 1,441, powyżej granicy 1,00 wzrostu letniego.
Zgadza się to z charakterystykami półroczy z rozdziału 8: największe wezbrania przypadają tu na lato, choć
najwięcej wody płynie w kwietniu.

### Krok 4. Objętości odpływu

```sh
hydrolog stats runoff-volume --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --first-year 1991 --last-year 2020
```

Objętości liczy się z przepływów dobowych (rozdział 9, p. 9.9). Wszystkie 30 lat są kompletne. Średnia
roczna objętość odpływu wynosi 52,07 mln m³, czyli warstwa 343 mm na 151,88 km². Najsuchszy był rok 2015
(27,52 mln m³, ten sam, w którym wystąpiła najdłuższa niżówka), najbardziej zasobne lata 2010 (98,51 mln m³) i
1997 (93,45 mln m³, powódź lipcowa): objętość roczna zmienia się ponad trzykrotnie. Średnio najwięcej wody odpływa w
kwietniu (6,79 mln m³), najmniej w grudniu (2,67 mln m³).

### Krok 5. Przepływy maksymalne prawdopodobne (Statystyk)

Przed dopasowaniem rozkładu sprawdza się jednorodność i trend ciągu 70 maksimów rocznych z
przepływów dobowych (rozdziały 7 i 10):

```sh
statystyk series homogeneity --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date
statystyk series trend --values 9.5,7.5,26.3,37.0,13.8,5.05,22.0,8.62,9.85,24.9,33.4,64.7,17.6,11.2,13.3,26.2,11.2,8.3,13.7,28.6,18.2,94.9,6.68,6.7,24.5,13.1,13.4,3.74,9.9,42.2,15.5,9.0,8.98,6.43,3.18,15.5,6.73,8.4,11.4,17.5,26.9,112.0,6.15,32.3,5.65,24.6,4.08,5.65,16.8,11.6,19.5,69.0,18.0,56.5,23.7,9.05,9.06,25.3,29.0,2.15,8.37,12.0,5.01,12.0,30.6,9.72,19.3,10.2,108.0,14.1 --years 1956,1957,1958,1959,1960,1961,1962,1963,1964,1965,1966,1967,1968,1969,1970,1971,1972,1973,1974,1975,1976,1977,1978,1979,1980,1981,1982,1983,1984,1985,1986,1987,1988,1989,1990,1991,1992,1993,1994,1995,1996,1997,1998,1999,2000,2001,2002,2003,2004,2005,2006,2007,2008,2009,2010,2011,2012,2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025
```

Połowy ciągu (1956–1990 i 1991–2025) nie różnią się istotnie: test Manna–Whitneya $p$ = 0,765,
Kołmogorowa–Smirnowa $p$ = 0,977, Pettitta $p$ = 0,908. Test Manna–Kendalla daje $S$ = −15, $p$ = 0,943:
brak trendu. Ciąg można analizować jako jednorodny. Dopasowanie metodą L-momentów:

```sh
statystyk series frequency --input-file docs/podrecznik/dane/vidnavka_vidnava_HQ_dobowe_1956_2025.csv --value-column Q --date-column date --return-periods 2,10,50,100,200,1000
```

| Rozkład (L-momenty) | $Q_{50\%}$ | $Q_{10\%}$ | $Q_{2\%}$ | $Q_{1\%}$ | $Q_{0{,}5\%}$ | $Q_{0{,}1\%}$ | $A^2$ (krytyczne 5 %) | AIC |
|---|---|---|---|---|---|---|---|---|
| GEV | 13,8 | 40,3 | 89,7 | 123,7 | 169,5 | 346,5 | 0,217 (0,847) | 549,4 |
| logarytmiczno-normalny | 14,1 | 44,0 | 87,4 | 111,3 | 139,0 | 219,4 | 0,548 (0,975) | 549,6 |
| Pearsona III | 12,3 | 47,3 | 90,4 | 110,0 | 130,0 | 177,4 | 18,6 (56,3) | `null` |
| Weibulla | 12,6 | 46,0 | 91,9 | 114,5 | 138,6 | 199,8 | 10,4 (23,2) | `null` |

(przepływy w m³/s). Przedział ufności 95 % kwantyla GEV z bootstrapu parametrycznego (999 prób) wynosi
dla $Q_{10\%}$ od 29,6 do 52,8 m³/s, a dla $Q_{1\%}$ od 61,8 do 230,2 m³/s.

**Jak czytać wynik.** Statystyk wskazuje GEV (najmniejsze AIC), ale rozkład logarytmiczno-normalny jest o 0,3
gorszy, czyli praktycznie równie dobry; $A^2$ obu leży poniżej wartości krytycznej. Rozkłady Pearsona III i Weibulla
nie obejmują kilku najmniejszych maksimów (uwagi `outside_support`, AIC `null`), więc ich $A^2$ poniżej wartości
krytycznej niczego nie dowodzi (rozdział 7, p. 7.7).
Kwantyle 1 % różnią się między rozkładami o ok. 12 % (od 110 do 124 m³/s), a przedział ufności jednego
rozkładu jest kilkakrotnie szerszy. Największe zaobserwowane maksimum, 112 m³/s w 1997 r., ma według
GEV prawdopodobieństwo przewyższenia między 2 a 1 %, zgodnie z położeniem empirycznym (pierwsze z 70,
ok. 1,4 %).

Te kwantyle dotyczą średnich dobowych. Z największych przepływów godzinnych (`statystyk series frequency
--half-year-file docs/podrecznik/dane/vidnavka_vidnava_Q_polroczne_2005_2025.csv`) rozkład logarytmiczno-normalny, wskazany dla
tych 21 lat, daje $Q_{1\%}$ = 370 m³/s (95 %: 126–940), a z maksimów dobowych tych samych lat 136 m³/s: 2,7 raza
mniej. Ciąg 21-letni jest za krótki na kwantyl 1 % (uwaga `short_record`, szeroki przedział), ale stosunek obu wartości
mówi wyraźnie, że w zlewni tej wielkości średnia dobowa nie zastąpi kulminacji (rozdział 7,
p. 7.2). Rozkłady, metody estymacji i ocenę dopasowania omawia rozdział 7, a bootstrap przedziałów ramka
[`quantile_interval_bootstrap`](07-przeplywy-maksymalne.md#spec-quantile_interval_bootstrap).

### Karta przekroju

| Charakterystyka | Wartość | Okres |
|---|---|---|
| średni przepływ $SSQ$ | 1,65 m³/s | 1991–2020 |
| średnia roczna objętość odpływu | 52,07 mln m³ | 1991–2020 |
| typ reżimu (Dynowska) | 4, niwalno-pluwialny; maksimum w kwietniu, drugie w lipcu | 1991–2020 |
| BFI ($\alpha$ = 0,925) | 0,619 | 1991–2020 |
| $SNQ$; $NNQ$ (dobowe) | 0,364; 0,113 m³/s | 1991–2020 |
| $SWQ$; $WWQ$ (dobowe) | 21,15; 112 m³/s | 1991–2020 |
| $Q_{1\%}$ średnich dobowych (GEV, L-momenty) | 123,7 m³/s (95 %: 61,8–230,2) | 1956–2025 |
| największy przepływ godzinny | 316 m³/s (15.09.2024) | 2005–2025 |

Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, licencja CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Dane ČHMÚ zostały przetworzone.

## 12.3. Zestawienie: Kamiennik a wodowskaz w Vidnavie

**Zlewnie.** Kamiennik nie ma wodowskazu, więc rząd wielkości wyniku sprawdza się na innej rzece. Vidnavka jest rzeką
Sudetów tak jak Kamiennik, ale w innej ich części: jej zlewnia (151,88 km² według metadanych ČHMÚ) jest 4,1 raza
większa i sięga Gór Rychlebskich, gdzie letnie ulewy bywają dużo wyższe niż na Pogórzu Kaczawskim. Bliższy jest
wodowskaz IMGW-PIB Świerzawa na Kaczawie (151150170), poniżej ujścia Kamiennika. Jego przepływy pobierzesz
Obserwatorem na warunkach IMGW-PIB (`obserwator series export`), a polecenia tego rozdziału czytają je bez zmian.

**Przepływy z jednostki powierzchni.** Dzieląc przepływ przez powierzchnię zlewni (151,88 km² dla
wodowskazu, 37,22 km² dla Kamiennika):

| Wielkość | $Q$ [m³/s] | $Q/A$ [m³/(s·km²)] |
|---|---|---|
| Kamiennik, $Q_{1\%}$, SCS (12.1) | 50,33 | 1,35 |
| Kamiennik, $Q_{1\%}$, Nash–Lutz (12.1) | 30,90 | 0,83 |
| wodowskaz, $Q_{1\%}$, GEV z maksimów dobowych (12.2) | 123,7 | 0,81 (przedział 95 %: 0,41–1,52) |
| wodowskaz, $WWQ$ dobowe (1997) | 112 | 0,74 |
| wodowskaz, $Q_{1\%}$ z maksimów godzinnych, 21 lat | 370 | 2,44 (przedział 95 %: 0,83–6,19) |
| wodowskaz, największy przepływ godzinny (2024) | 316 | 2,08 |

Hydrogram Kamiennika podaje kulminację, więc porównuje się go z przepływami godzinnymi, a nie dobowymi. Oba warianty
leżą poniżej wartości wodowskazu, w jego bardzo szerokim przedziale (Nash–Lutz na dolnym skraju). Przepływ z jednostki
powierzchni maleje z powierzchnią zlewni (we wzorach regionalnych i krzywych obwiedni mniej więcej jak $A^{-0,2}$ do
$A^{-0,4}$), więc przy takim samym opadzie zlewnia 4,1 raza mniejsza powinna dawać 1,3–1,8 raza więcej niż wodowskaz.
Kamiennik daje mniej. Zgadza się to z różnicą opadów, ale jej nie dowodzi: opad projektowy studium jest umowny. To jest
sprawdzenie rzędu wielkości, które zaleca rozdział 5 (p. 5.8), a nie weryfikacja:

- zlewnie leżą w różnych częściach Sudetów i mają inny opad, inne gleby i inne spadki;
- przedział ufności kwantyla wodowskazu jest szerszy niż różnica między modelami Kamiennika, więc
  nie rozstrzyga, który model jest bliższy prawdy;
- hydrogram projektowy zakłada, że wezbranie ma prawdopodobieństwo opadu, który je wywołał (rozdział 5,
  p. 5.8), a kwantyl wodowskazu jest prawdopodobieństwem samego przepływu;
- hydrogram Kamiennika jest odpływem bezpośrednim (rozdział 5), bez przepływu podstawowego, który jest
  w kwantylach wodowskazu; BFI ok. 0,6 (12.2) dotyczy odpływu rocznego, a w kulminacji przepływ
  podstawowy (ok. 1 m³/s, ok. 0,01 m³/(s·km²)) jest pomijalny.

**Objętość fali na tle odpływu rocznego.** Średnia roczna objętość odpływu wodowskazu (52,07 mln m³) to
warstwa 343 mm. Fala Kamiennika o $p$ = 1 % niesie 25,20 mm opadu efektywnego, czyli
odpowiednik ok. 7 % rocznego odpływu z jednostki powierzchni nad Vidnavką, w ciągu niecałej doby.
Wynik AMC III (52,54 mm) to już ok. 15 %.

**Czego tu brakuje.** Rzetelna kalibracja hydrogramu Kamiennika wymagałaby wezbrań zarejestrowanych
jednocześnie z opadem w zlewni Kamiennika albo w zlewni podobnej i kontrolowanej, i przeniesienia
parametrów (KZGW 2017; rozdział 5, p. 5.8). Hydrolog daje do tego narzędzia (hydrogram z szeregu opadu,
`hydrograph generate --values`, i porównanie wariantów `commands batch`), ale takich danych to
studium nie ma.

## Źródła

- GUGiK. Numeryczny model terenu i Baza Danych Obiektów Topograficznych BDOT10k, zasób Głównego Urzędu
  Geodezji i Kartografii, pobrane przez Hydrograf w październiku i listopadzie 2026 r.; dane
  przetworzone (granica zlewni, drogi spływu i sieć rzeczna, rozdziały 1 i 6).
- ČHMÚ. Otwarte dane: przepływy dobowe i godzinne wodowskazu Vidnava na Vidnavce (0-203-1-309000), licencja
  CC BY 4.0 ([`docs/podrecznik/dane/README.md`](dane/README.md)). https://opendata.chmi.cz
- KZGW (2017). *Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym
  prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych oraz identyfikacji
  modeli transformacji opadu w odpływ* (oprac. K. Banasik, A. Wałęga, S. Węglarczyk, B. Więzik,
  Stowarzyszenie Hydrologów Polskich), załącznik 2 do OPZ, wersja ujednolicona. Krajowy Zarząd Gospodarki
  Wodnej, Warszawa.
  https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf

Metody, wzory i ich źródła: rozdziały 1–10 i ramki generowane ze specyfikacji; decyzja o przeniesieniu
analiz częstości, trendu i jednorodności do Statystyka: ADR-0081
([`docs/decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md`](../decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)).
