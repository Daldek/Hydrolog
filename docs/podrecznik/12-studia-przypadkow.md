# 12. Studia przypadków na danych rzeczywistych

Poprzednie rozdziały omawiały metody po kolei, każdą na przykładzie. Ten rozdział składa je w dwa
zadania, które w praktyce wykonuje się w całości:

- **12.1. Hydrogram projektowy zlewni niekontrolowanej** (ang. *ungauged catchment*): Kamiennik po
  przekrój w Świerzawie, 37,22 km², bez wodowskazu. Przepływ o zadanym prawdopodobieństwie
  przewyższenia wyznacza się z opadu (rozdziały 1–6), a wynik trzeba podać razem z jego niepewnością.
- **12.2. Charakterystyka hydrologiczna przekroju kontrolowanego**: wodowskaz IMGW-PIB Świerzawa na
  Kaczawie (151150170), lata hydrologiczne 1961–2025. Te same pytania rozstrzyga się tu statystyką
  obserwacji (rozdziały 7–9).
- **12.3. Zestawienie obu dróg**: co mówi statystyka wodowskazu o hydrogramie Kamiennika, który uchodzi
  do Kaczawy kilkaset metrów od wodowskazu, a czego nie mówi.

Liczby tego rozdziału policzono Hydrologiem 0.14.2 i Statystykiem 0.2.1 w grudniu 2026 r. Każda
pochodzi z polecenia podanego obok, więc można ją powtórzyć; analizy, które od wersji 0.14.0 liczy
Statystyk, podają polecenie `statystyk …` (rozdział 7). Statystyki opadów stacji IMGW-PIB (sumy,
normalne, SPI) liczy od wersji 0.14.0 Meteorolog (rozdział 11); ich przykłady zawiera podręcznik
Hydrologa 0.13.0
([11-wskazniki-meteorologiczne.md](https://github.com/Daldek/Hydrolog/blob/v0.13.0/docs/podrecznik/11-wskazniki-meteorologiczne.md)),
więc ten rozdział ich nie powtarza.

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

Wysokość opadu podaje atlas PMAXTP IMGW-PIB dla punktu przekroju (51,01544° N, 15,88984° E), metodą
POT (rozdział 2, p. 2.3). Tablicę punktu pobiera Obserwator, a Hydrolog przyjmuje odczytaną z niej wysokość:

```sh
obserwator pmaxtp fetch --latitude 51.01544 --longitude 15.88984 --method POT --json
```

Studium używa wartości pobranych w listopadzie 2026 r., żeby wyniki nie zależały od dnia pobrania. Dla czasu
trwania 720 min:

| $p$ | 10 % | 2 % | 1 % | 0,5 % | 0,1 % |
|---|---|---|---|---|---|
| kwantyl `ks` [mm] | 63,14 | 89,94 | 101,82 | 114,81 | 146,34 |
| górna granica `sg` [mm] | 70,09 | 108,73 | 129,90 | 155,60 | 194,94 |

Im mniejsze $p$, tym szerszy przedział: przy 10 % górna granica przewyższa kwantyl o 11 %, przy 1 % o
28 %, przy 0,1 % o 33 %. Ta niepewność wchodzi do wyniku razem z opadem (krok 7).

### Krok 3. Czas trwania i kształt deszczu

Rozdział 2 (p. 2.5) sprawdził obliczeniem krytyczny czas trwania deszczu dla modelu SCS: największą
kulminację daje deszcz 720-minutowy (52,36 m³/s), a 1080-minutowy niewiele mniejszą (51,97 m³/s).
Hietogram Beta (2; 5) z krokiem 10 min daje spośród czterech kształtów najwyższą falę (p. 2.4). Studium
przyjmuje więc deszcz 720-minutowy o rozkładzie Beta (2; 5), bez redukcji obszarowej (zlewnia ma
37 km², p. 2.1).

### Krok 4. Straty, czas koncentracji i hydrogram jednostkowy

- Straty: SCS-CN, CN 65, AMC II, $\lambda$ = 0,2: retencja maksymalna 136,77 mm, straty początkowe
  27,35 mm (rozdział 3).
- Czas koncentracji: metoda Kerby’ego–Kirpicha, 208,63 min — jedyna z sześciu metod, w której danych
  źródłowych mieści się Kamiennik (rozdział 4, p. 4.10).
- Hydrogram jednostkowy: model SCS jako wariant podstawowy; metoda Lutza (Nash, $n$ = 3,587,
  $K$ = 104,30 min z charakterystyk zlewni, przykład 5.7) jako drugi model, który rozdział 5 (p. 5.8)
  uzasadnia dla zlewni quasi-naturalnej z przewagą lasu, jaką jest Kamiennik.

Wariant podstawowy liczy jedno polecenie:

```sh
hydrolog hydrograph generate --watershed-file tests/fixtures/kamiennik.json --tc-method kerby_kirpich --hyetograph-type beta --total-mm 101.82 --duration-min 720 --timestep-min 10
```

Kulminacja 52,36 m³/s przychodzi po 410 min od początku opadu; opad efektywny 26,25 mm, współczynnik
odpływu 0,258, objętość odpływu bezpośredniego 977 269 m³, o 0,02 % więcej niż opad efektywny razy
powierzchnia (977 074 m³; bilans objętości, rozdział 5, p. 5.2). Wynik nie ma uwag.

### Krok 5. Przepływy dla kilku prawdopodobieństw

To samo polecenie z wysokościami opadu z kroku 2 (`--total-mm`), dla modelu SCS i dla metody Lutza
(`--uh-model nash --nash-estimation lutz` bez `--tc-method`, bo model Nasha nie używa czasu
koncentracji):

| $p$ | $P$ [mm] | $P_e$ [mm] | $C$ | SCS: $Q_{max}$ [m³/s] (czas [min]) | Nash–Lutz: $Q_{max}$ [m³/s] (czas [min]) | Objętość [m³] |
|---|---|---|---|---|---|---|
| 10 % | 63,14 | 7,42 | 0,118 | 15,66 (450) | 9,30 (620) | 276 290 |
| 2 % | 89,94 | 19,65 | 0,218 | 39,66 (420) | 24,20 (590) | 731 462 |
| 1 % | 101,82 | 26,25 | 0,258 | 52,36 (410) | 32,17 (580) | 977 269 |
| 0,5 % | 114,81 | 34,11 | 0,297 | 67,36 (410) | 41,64 (580) | 1 269 869 |
| 0,1 % | 146,34 | 55,36 | 0,378 | 107,48 (390) | 67,08 (570) | 2 060 777 |

(objętość z modelu SCS; metoda Lutza daje objętości mniejsze o ok. 0,02 %).

**Jak czytać tabelę.** Opad o $p$ = 0,1 % jest 2,3 raza większy od opadu o $p$ = 10 %, a kulminacja —
6,9 raza (SCS) albo 7,2 raza (Nash–Lutz). To skutek nieliniowości metody SCS-CN: straty początkowe
(27,35 mm) są stałe, więc z każdym kolejnym milimetrem opadu większa jego część odpływa, a
współczynnik odpływu rośnie od 0,118 do 0,378 (rozdział 3, p. 3.4). Przepływu o innym prawdopodobieństwie
nie można więc otrzymać, mnożąc $Q_{1\%}$ przez stosunek opadów; każde prawdopodobieństwo liczy się
osobno. Stosunek kulminacji obu modeli jest za to prawie stały (0,59–0,62): model rozkłada w czasie tę
samą objętość, a o tym, ile wody odpłynie, decydują opad i straty.

### Krok 6. Co najbardziej zmienia wynik

Każdy wiersz tabeli zmienia jedno założenie wariantu podstawowego ($p$ = 1 %, 52,36 m³/s), a
pozostałe zostawia bez zmian:

| Zmienione założenie | Opcja polecenia | $Q_{max}$ [m³/s] | Zmiana | Czas kulminacji [min] |
|---|---|---|---|---|
| — (wariant podstawowy) | — | 52,36 | — | 410 |
| opad: górna granica `sg` PMAXTP, 129,90 mm | `--total-mm 129.9` | 86,02 | +64,3 % | 400 |
| wilgotność przed opadem: AMC I (sucho) | `--amc I` | 10,19 | −80,5 % | 490 |
| wilgotność przed opadem: AMC III (mokro) | `--amc III` | 102,54 | +95,8 % | 380 |
| czas koncentracji: Kirpich, 187,13 min | `--tc-method kirpich` | 54,23 | +3,6 % | 400 |
| czas koncentracji: NRCS, 399,39 min | `--tc-method nrcs` | 38,96 | −25,6 % | 540 |
| hydrogram jednostkowy: Nash–Lutz | `--uh-model nash --nash-estimation lutz` | 32,17 | −38,6 % | 580 |
| hydrogram jednostkowy: Clark, $R/t_c$ = 1 | `--uh-model clark --clark-r-tc-ratio 1` | 35,82 | −31,6 % | 490 |
| hietogram blokowy | `--hyetograph-type block` | 42,21 | −19,4 % | 760 |
| hietogram Eulera typu II (krzywa PMAXTP $p$ = 1 %) | `--hyetograph-type euler_ii --depth-duration-mm …` | 45,62 | −12,9 % | 350 |
| czas trwania 1080 min, 116,56 mm | `--duration-min 1080 --total-mm 116.56` | 51,97 | −0,7 % | 530 |

Wariant z czasem Kirpicha dostaje uwagi `outside_applicability` dla powierzchni, długości i spadku, a z
czasem NRCS — dla powierzchni (rozdział 4, p. 4.10); pozostałe wiersze nie mają uwag.

**Wnioski.**

- Najwięcej zmieniają wilgotność zlewni przed opadem i wysokość opadu: od 10 do 103 m³/s przy tym
  samym deszczu projektowym i do 86 m³/s przy górnej granicy PMAXTP. Obie wielkości działają przez
  straty SCS-CN, czyli przez objętość odpływu. Asymetria (−80 % wobec +96 %) wynika z samego
  przeliczenia AMC: retencja $S$ rośnie przy AMC I ze 137 do 326 mm (2,4 raza), a przy AMC III maleje
  do 59 mm (0,43 raza). AMC II nie jest więc wartością środkową, tylko umową; dla wezbrania
  projektowego bronić trzeba raczej wiersza AMC III niż wariantu podstawowego.
- Wybór hydrogramu jednostkowego zmienia kulminację o ok. jedną trzecią, a wybór metody czasu
  koncentracji o jedną czwartą; obie decyzje przesuwają też kulminację w czasie, ale nie zmieniają
  objętości.
- Kształt deszczu zmienia kulminację o 13–19 %, a czas trwania w pobliżu krytycznego — prawie wcale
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
opis słowny: zapisuje każde założenie i pozwala powtórzyć obliczenie po zmianie danych, np. po nowym
wydaniu atlasu PMAXTP.

### Krok 8. Raport obliczeniowy

Polecenie `report generate` liczy hydrogram tak jak `hydrograph generate` (te same opcje) i zapisuje
polski raport w Markdown: parametry zlewni, czas koncentracji, hietogram, opad efektywny, hydrogram
jednostkowy, splot, wynik i bilans wodny, ze wzorami z podstawionymi wartościami i z tabelami rzędnych.
Wiersze przypisania dostawcy danych podaje się opcją `--attribution`, wszystkie, jakich wymaga regulamin
źródła; dla wysokości z PMAXTP są w wyniku `obserwator pmaxtp fetch` (pole `attribution`):

```sh
hydrolog report generate --output raport_kamiennik.md --watershed-file tests/fixtures/kamiennik.json --tc-method kerby_kirpich --hyetograph-type beta --total-mm 101.82 --duration-min 720 --timestep-min 10 --attribution '["Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy, dane pochodzą ze strony https://klimat.imgw.pl/opady-maksymalne", "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego pochodzące ze strony https://klimat.imgw.pl/opady-maksymalne zostały przetworzone", "„Modele probabilistyczne opadów maksymalnych o określonym czasie trwania i prawdopodobieństwie przewyższenia – Projekt PMAXTP”, red. Bogdan Ozga-Zieliński, Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy, Warszawa 2022"]'
```

Raport ma osiem rozdziałów i kończy się częścią „Źródła danych” z podanymi wierszami: źródłem danych,
informacją o ich przetworzeniu i monografią PMAXTP. Raport dokumentuje jeden wariant; tabele kroków 5 i 6 trzeba dołączyć do
opracowania osobno.

### Co podać w wyniku

Wynik studium zlewni niekontrolowanej jest pełny, gdy podaje:

- przepływ kulminacyjny, czas jego wystąpienia i objętość fali, z prawdopodobieństwem przewyższenia;
- opad: źródło (PMAXTP, metoda POT), punkt, czas trwania, wysokość, kształt hietogramu i krok;
- straty: CN, AMC, $\lambda$; czas koncentracji z metodą; model hydrogramu jednostkowego z parametrami;
- warianty z kroku 6 albo przynajmniej rozrzut modeli i warunków wilgotnościowych;
- wersję Hydrologa i wersje wzorów (`formula_versions`), uwagi wyniku oraz wiersze przypisania danych.

Wysokość opadu pochodzi z PMAXTP: „Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki
Wodnej – Państwowy Instytut Badawczy, dane pochodzą ze strony https://klimat.imgw.pl/opady-maksymalne”;
„Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego pochodzące ze strony
https://klimat.imgw.pl/opady-maksymalne zostały przetworzone” (Ozga-Zieliński red. 2022).

## 12.2. Wodowskaz Kaczawa — Świerzawa: charakterystyka hydrologiczna przekroju

**Zadanie.** Opisać reżim przepływu w przekroju wodowskazowym: przepływy charakterystyczne, rozkład
odpływu w roku i jego objętości, składową podziemną, niżówki i przepływy maksymalne o określonym
prawdopodobieństwie przewyższenia. Dane: pliki `docs/podrecznik/dane/kaczawa_swierzawa_Q_dobowe_1961_2025.csv`
(przepływy średnie dobowe) i `kaczawa_swierzawa_Q_polroczne_1961_2025.csv` (charakterystyki półroczne
IMGW-PIB), z eksportu Obserwatora (opis i warunki korzystania: [`docs/podrecznik/dane/README.md`](dane/README.md)).

### Krok 1. Kontrola danych

Wszystkie 65 lat hydrologicznych 1961–2025 są kompletne w obu plikach: każdy dzień ma przepływ, a każdy
rok oba półrocza. Przepływy charakterystyczne liczy się z lat 1991–2020, jak w rozdziale 8, a maksima
roczne — z całego zapisu, bo do analizy częstości liczy się długość ciągu (rozdział 7).

Dwa rodzaje danych nie zawsze są ze sobą uzgodnione: w latach 1992, 1993 i 1995 maksimum roczne
z charakterystyk półrocznych IMGW-PIB (7,75; 11,2 i 13,0 m³/s) jest mniejsze od największego przepływu
średniego dobowego tego roku (8,0; 12,6 i 13,2 m³/s), choć kulminacja nie może być mniejsza od średniej
dobowej. We wszystkich trzech przypadkach IMGW-PIB datuje kulminację na ten sam dzień co maksimum
dobowe (1992-03-25, 1993-03-18, 1995-05-14). Z jednego szeregu taki wynik jest niemożliwy, więc oba
publiczne produkty IMGW-PIB pochodzą z różnych weryfikacji albo krzywych natężenia przepływu; wczesna
część zapisu niesie zatem niepewność zgodności produktów rzędu tych różnic (3–11 %). Poza tymi latami
kulminacje półroczne są rzeczywiście chwilowe: mediana stosunku kulminacji do maksimum dobowego w latach
1961–2025 wynosi 1,43 (w 1997 r. 152 wobec 92,7 m³/s). Do analizy częstości studium używa kulminacji
półrocznych, a trzy lata zaznacza jako niezgodne między produktami; gdy wynik od nich zależy, trzeba
zapytać IMGW-PIB, który produkt ma zweryfikowaną krzywą natężenia przepływu.

### Krok 2. Przepływy charakterystyczne, krzywa czasu trwania, niżówki

Rozdział 8 policzył je dla lat 1991–2020 (przykłady 8.1–8.6); najważniejsze wartości:

| Wielkość | Wartość | Skąd |
|---|---|---|
| $SSQ$ | 1,161 m³/s (IMGW-PIB); 1,162 m³/s (dobowe) — średnie zgadzają się do 0,1 %, ekstrema nie (krok 1) | `stats characteristic`, przykład 8.1 |
| $SWQ$; $WWQ$ | 31,38 m³/s; 152 m³/s (20.07.1997) | jw., charakterystyki IMGW-PIB |
| $SNQ$; $NNQ$ | 0,292 m³/s; 0,08 m³/s (3.08.1993) | jw., charakterystyki IMGW-PIB |
| mediana przepływu dobowego $Q_{50\%}$; $Q_{70\%}$; $Q_{95\%}$ | 0,70; 0,55; 0,26 m³/s | `statystyk series duration-curve`, przykład 8.2 |
| niżówki poniżej $SNQ$ | 37 zdarzeń w 15 z 30 lat; najdłuższa 193 dni (2018) | `stats low-flow-sequences`, przykład 8.3 |
| minimum roczne o okresie powtarzalności 100 lat | 0,103 m³/s (dobowe) | `stats low-flow`, przykład 8.4 |
| wskaźnik odpływu podziemnego BFI | 0,604 ($\alpha$ = 0,925); 0,529 ($\alpha$ = 0,98) | `stats baseflow`, przykład 8.6 |

Mediana jest niższa od średniej, a średnia jest przekraczana przez mniej niż 30 % dni: odpływ niosą w
dużej części krótkie wezbrania. Ok. 60 % objętości odpływu to składowa wolna (BFI 0,604).

### Krok 3. Reżim odpływu

```sh
hydrolog stats regime --input-file docs/podrecznik/dane/kaczawa_swierzawa_Q_dobowe_1961_2025.csv --value-column Q --date-column date --first-year 1991 --last-year 2020
```

| | XI | XII | I | II | III | IV | V | VI | VII | VIII | IX | X |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| $\bar Q$ miesiąca [m³/s] | 0,802 | 0,958 | 1,339 | 1,392 | 1,973 | 1,473 | 1,087 | 1,131 | 1,418 | 0,778 | 0,836 | 0,765 |
| współczynnik Pardégo | 0,690 | 0,824 | 1,153 | 1,197 | 1,698 | 1,268 | 0,936 | 0,974 | 1,220 | 0,669 | 0,719 | 0,658 |

Średni przepływ okresu wynosi 1,162 m³/s, udział marca i kwietnia w odpływie 0,248, a wskaźnik
sezonowości Walsha i Lawlera 0,251 (rozdział 9, p. 9.4). Hydrolog zalicza Kaczawę w Świerzawie do typu
4 według Dynowskiej, **niwalno-pluwialnego** (rozdział 9, p. 9.3): miesiącem wiosennym jest marzec
($K$ = 1,698, roztopy), a lipiec ma współczynnik 1,220, powyżej granicy 1,00 wzrostu letniego.
Zgadza się to z charakterystykami półroczy z rozdziału 8: największe wezbrania i najgłębsze niżówki
przypadają tu na lato, choć najwięcej wody płynie w marcu.

### Krok 4. Objętości odpływu

```sh
hydrolog stats runoff-volume --input-file docs/podrecznik/dane/kaczawa_swierzawa_Q_dobowe_1961_2025.csv --value-column Q --date-column date --first-year 1991 --last-year 2020
```

Objętości liczy się z przepływów dobowych (rozdział 9, p. 9.9). Wszystkie 30 lat są kompletne. Średnia
roczna objętość odpływu wynosi 36,68 mln m³. Najsuchszy był rok 2018 (19,29 mln m³, ten sam, w którym
wystąpiła najdłuższa niżówka), najbardziej zasobne lata 1997 (63,41 mln m³, powódź lipcowa) i 2013
(63,30 mln m³): objętość roczna zmienia się ponad trzykrotnie. Średnio najwięcej wody odpływa w marcu
(5,28 mln m³), najmniej w październiku (2,05 mln m³).

### Krok 5. Przepływy maksymalne prawdopodobne (Statystyk)

Przed dopasowaniem rozkładu sprawdza się jednorodność i trend ciągu 65 maksimów rocznych z
charakterystyk półrocznych IMGW-PIB (rozdziały 7 i 10):

```sh
statystyk series homogeneity --half-year-file docs/podrecznik/dane/kaczawa_swierzawa_Q_polroczne_1961_2025.csv
statystyk series trend --values 17.2,21.5,17.9,114,52.3,11.4,27.5,59.6,15.1,5.96,52.8,16.2,9.58,19.3,18.6,13.8,116,9.06,12.9,15.7,57,13,11.8,10.3,8.61,11.5,16,11.5,7.15,2.32,8.05,7.75,11.2,28.2,13,13.8,152,11.5,31,11.5,106,41,10.4,11.2,31,35,11.4,10,38,24,18.4,115,57.7,36.8,10,14.5,9.3,7.18,15.5,51,30.7,10.7,19,80.5,12.2 --years 1961,1962,1963,1964,1965,1966,1967,1968,1969,1970,1971,1972,1973,1974,1975,1976,1977,1978,1979,1980,1981,1982,1983,1984,1985,1986,1987,1988,1989,1990,1991,1992,1993,1994,1995,1996,1997,1998,1999,2000,2001,2002,2003,2004,2005,2006,2007,2008,2009,2010,2011,2012,2013,2014,2015,2016,2017,2018,2019,2020,2021,2022,2023,2024,2025
```

Połowy ciągu (1961–1992 i 1993–2025) nie różnią się istotnie: test Manna–Whitneya $p$ = 0,203,
Kołmogorowa–Smirnowa $p$ = 0,230, Pettitta $p$ = 0,654. Test Manna–Kendalla daje $S$ = −38, $p$ = 0,834:
brak trendu. Ciąg można analizować jako jednorodny. Dopasowanie metodą L-momentów:

```sh
statystyk series frequency --half-year-file docs/podrecznik/dane/kaczawa_swierzawa_Q_polroczne_1961_2025.csv --return-periods 2,10,50,100,200,1000
```

| Rozkład (L-momenty) | $Q_{50\%}$ | $Q_{10\%}$ | $Q_{2\%}$ | $Q_{1\%}$ | $Q_{0{,}5\%}$ | $Q_{0{,}1\%}$ | $A^2$ (krytyczne 5 %) | AIC |
|---|---|---|---|---|---|---|---|---|
| GEV | 17,9 | 54,7 | 130,0 | 184,9 | 261,6 | 578,2 | 1,19 (0,868) | 548,0 |
| logarytmiczno-normalny | 18,5 | 61,7 | 127,2 | 164,3 | 207,6 | 336,4 | 1,74 (1,04) | 552,1 |
| Pearsona III | 15,2 | 66,8 | 135,1 | 166,6 | 199,0 | 276,2 | 11,8 (70,3) | `null` |
| Weibulla | 16,0 | 64,1 | 137,5 | 175,4 | 216,7 | 324,7 | 5,47 (31,0) | `null` |

(przepływy w m³/s). Przedział ufności 95 % kwantyla GEV z bootstrapu parametrycznego (999 prób) wynosi
dla $Q_{10\%}$ od 38,6 do 73,5 m³/s, a dla $Q_{1\%}$ od 84,2 do 371,7 m³/s.

**Jak czytać wynik.** Statystyk wskazuje GEV (najmniejsze AIC), ale jego $A^2$ przekracza wartość
krytyczną poziomu 5 %, a rozkłady Pearsona III i Weibulla nie obejmują kilku najmniejszych maksimów
(uwagi `outside_support`, AIC `null`); żaden z czterech rozkładów nie opisuje tej próby dobrze.
Kwantyle 1 % różnią się między rozkładami o ok. 13 % (od 164 do 185 m³/s), a przedział ufności jednego
rozkładu jest kilkakrotnie szerszy. Największe zaobserwowane maksimum, 152 m³/s w 1997 r., ma według
GEV prawdopodobieństwo przewyższenia między 2 a 1 %, zgodnie z położeniem empirycznym (pierwsze z 65,
ok. 1,5 %). Z maksimów średnich dobowych zamiast kulminacji
`statystyk series frequency --input-file … --value-column Q --date-column date` daje GEV z $Q_{1\%}$ =
118,4 m³/s, o 36 % mniej: w zlewni tej wielkości średnia dobowa nie zastąpi kulminacji (rozdział 7,
p. 7.1). Bootstrap definiuje wpis `quantile_interval_bootstrap` katalogu wzorów Statystyka. Pełne
omówienie tej analizy, z rankingiem wszystkich metod estymacji, zawiera podręcznik Hydrologa 0.13.0
([07-przeplywy-maksymalne.md](https://github.com/Daldek/Hydrolog/blob/v0.13.0/docs/podrecznik/07-przeplywy-maksymalne.md),
p. 7.10).

### Karta przekroju

| Charakterystyka | Wartość | Okres |
|---|---|---|
| średni przepływ $SSQ$ | 1,16 m³/s | 1991–2020 |
| średnia roczna objętość odpływu | 36,68 mln m³ | 1991–2020 |
| typ reżimu (Dynowska) | 4, niwalno-pluwialny; maksimum w marcu, drugie w lipcu | 1991–2020 |
| BFI ($\alpha$ = 0,925) | 0,604 | 1991–2020 |
| $SNQ$; $NNQ$ | 0,292; 0,08 m³/s | 1991–2020 |
| $SWQ$; $WWQ$ | 31,38; 152 m³/s | 1991–2020 |
| $Q_{1\%}$ (GEV, L-momenty, kulminacje) | 184,9 m³/s (95 %: 84,2–371,7) | 1961–2025 |

Dane wodowskazu: „Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – Państwowy
Instytut Badawczy. Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego
zostały przetworzone”. Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations

## 12.3. Zestawienie: Kamiennik a wodowskaz w Świerzawie

**Powierzchnie.** Pliki danych wodowskazu nie podają powierzchni jego zlewni. Sieć Hydrografa z
rozdziału 6 (przykład 6.9, plik `docs/podrecznik/dane/nysa_szalona_siec.json`) ma węzeł J7, Kaczawę
poniżej ujścia Kamiennika: zlewnie powyżej niego mają razem 136,53 km², a sama Kaczawa powyżej ujścia
99,31 km². Karta posterunku IMGW-PIB (hydro.imgw.pl, stacja 151150170, km 69,45 rzeki) podaje
powierzchnię zlewni 136,4 km², o 0,1 % mniej niż J7: wodowskaz leży więc poniżej ujścia Kamiennika, a
Kamiennik stanowi 27 % jego zlewni. Różnica powierzchni nie zmienia liczb poniżej w podanej dokładności.

**Przepływy z jednostki powierzchni.** Dzieląc przepływ przez powierzchnię zlewni (136,53 km² dla
wodowskazu, 37,22 km² dla Kamiennika):

| Wielkość | $Q$ [m³/s] | $Q/A$ [m³/(s·km²)] |
|---|---|---|
| Kamiennik, $Q_{1\%}$, SCS (12.1) | 52,36 | 1,41 |
| Kamiennik, $Q_{1\%}$, Nash–Lutz (12.1) | 32,17 | 0,86 |
| wodowskaz, $Q_{1\%}$, GEV z kulminacji (12.2) | 184,9 | 1,35 (przedział 95 %: 0,62–2,72) |
| wodowskaz, $Q_{1\%}$, rozkład logarytmiczno-normalny | 164,3 | 1,20 |
| wodowskaz, $WWQ$ (1997) | 152 | 1,11 |
| wodowskaz, $Q_{1\%}$, GEV z maksimów dobowych | 118,4 | 0,87 |

Oba warianty Kamiennika są tego samego rzędu co kwantyl wodowskazu i jego przedział oraz co
największe zaobserwowane wezbranie. Przepływ z jednostki powierzchni maleje jednak z powierzchnią
zlewni (we wzorach regionalnych i krzywych obwiedni mniej więcej jak $A^{-0,2}$ do $A^{-0,4}$), więc
zlewnia 3,7 raza mniejsza powinna dawać 1,3–1,7 raza więcej niż wodowskaz. W tej skali wariant SCS
(1,41 wobec 1,35 m³/(s·km²)) leży na dolnym skraju oczekiwań i jest wiarygodny, a Nash–Lutz (0,86) jest
tu prawdopodobnie za niski. To jest sprawdzenie rzędu wielkości, które zaleca rozdział 5 (p. 5.8), a
nie weryfikacja:

- zlewnia wodowskazu jest prawie czterokrotnie większa i obejmuje Kamiennik, a kulminacje dopływu i
  rzeki głównej nie muszą się zbiegać w czasie (rozdział 6, p. 6.8);
- przedział ufności kwantyla wodowskazu jest szerszy niż różnica między modelami Kamiennika, więc
  nie rozstrzyga, który model jest bliższy prawdy;
- hydrogram projektowy zakłada, że wezbranie ma prawdopodobieństwo opadu, który je wywołał (rozdział 5,
  p. 5.8), a kwantyl wodowskazu jest prawdopodobieństwem samego przepływu;
- hydrogram Kamiennika jest odpływem bezpośrednim (rozdział 5), bez przepływu podstawowego, który jest
  w kwantylach wodowskazu; BFI ok. 0,6 (12.2) dotyczy odpływu rocznego, a w kulminacji przepływ
  podstawowy (ok. 1 m³/s, ok. 0,03 m³/(s·km²)) jest pomijalny.

**Objętość fali na tle odpływu rocznego.** Średnia roczna objętość odpływu wodowskazu (36,68 mln m³) to
warstwa 268,6 mm na 136,53 km². Fala Kamiennika o $p$ = 1 % niesie 26,25 mm opadu efektywnego, czyli
odpowiednik ok. 10 % rocznego odpływu z jednostki powierzchni w tej okolicy, w ciągu niecałej doby.
Wynik AMC III (54,07 mm) to już ok. 20 %.

**Czego tu brakuje.** Rzetelna kalibracja hydrogramu Kamiennika wymagałaby wezbrań zarejestrowanych
jednocześnie z opadem w zlewni Kamiennika albo w zlewni podobnej i kontrolowanej, i przeniesienia
parametrów (KZGW 2017; rozdział 5, p. 5.8). Hydrolog daje do tego narzędzia (hydrogram z szeregu opadu,
`hydrograph generate --values`, i porównanie wariantów `commands batch`), ale takich danych to
studium nie ma.

## Źródła

- GUGiK. Numeryczny model terenu i Baza Danych Obiektów Topograficznych BDOT10k, zasób Głównego Urzędu
  Geodezji i Kartografii, pobrane przez Hydrograf w październiku i listopadzie 2026 r.; dane
  przetworzone (granica zlewni, drogi spływu i sieć rzeczna, rozdziały 1 i 6).
- IMGW-PIB. Dane publiczne: dane hydrologiczne dobowe i półroczne wodowskazu Świerzawa na Kaczawie
  (151150170), eksport Obserwatora z 19 listopada 2026 r. ([`docs/podrecznik/dane/README.md`](dane/README.md)).
  https://danepubliczne.imgw.pl/
- KZGW (2017). *Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym
  prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych oraz identyfikacji
  modeli transformacji opadu w odpływ* (oprac. K. Banasik, A. Wałęga, S. Węglarczyk, B. Więzik,
  Stowarzyszenie Hydrologów Polskich), załącznik 2 do OPZ, wersja ujednolicona. Krajowy Zarząd Gospodarki
  Wodnej, Warszawa.
  https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf
- Ozga-Zieliński B. (red.) (2022). *Modele probabilistyczne opadów maksymalnych o określonym czasie
  trwania i prawdopodobieństwie przewyższenia – Projekt PMAXTP*. IMGW-PIB, Warszawa.
  https://klimat.imgw.pl/opady-maksymalne/

Metody, wzory i ich źródła: rozdziały 1–9 i ramki generowane ze specyfikacji; decyzja o przeniesieniu
analiz częstości, trendu i jednorodności do Statystyka: ADR-0081
([`docs/decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md`](../decisions/0081-the-aliases-of-the-commands-moved-to-statystyk-and-meteorolog.md)).
