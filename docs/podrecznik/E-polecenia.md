# E. Polecenia narzędzi a rozdziały podręcznika

Każde polecenie Hydrologa, Statystyka i Meteorologa jest zadeklarowane raz, w katalogu poleceń swojego narzędzia, i
z tej jednej deklaracji powstają: polecenie wiersza poleceń (`hydrolog <grupa> <polecenie>`, `statystyk …`,
`meteorolog …`), narzędzie serwera MCP i funkcja biblioteki z tymi samymi opcjami. Każdy przykład w podręczniku podaje
wiersz, którym można go powtórzyć; dodanie `--json` daje wynik jako dokument JSON (koperta `hydrolog-result/1`,
`statystyk-result/1` albo `meteorolog-result/1` z polem `formula_versions`, zob. dodatek D), a `--lang en` — opis po
angielsku.

Opcje, jednostki, ograniczenia i przykłady polecenia podaje samo narzędzie:

```sh
hydrolog tc kirpich --help
hydrolog commands schema --command "tc kirpich"
statystyk series frequency --help
meteorolog commands list
```

Poniższa tabela jest generowana z katalogów poleceń: wymienia każde polecenie z jego opisem z
katalogu oraz rozdziały, których przykłady je uruchamiają. Kreska oznacza polecenie, którego
żaden rozdział jeszcze nie używa.

<!-- generated:commands -->

| Polecenie | Co robi | Rozdziały |
|---|---|---|
| `hydrolog tc faa` | Oblicz czas spływu powierzchniowego metodą FAA (L, spadek, C). | [4](04-czas-koncentracji.md) |
| `hydrolog tc giandotti` | Oblicz czas koncentracji wzorem Giandottiego (A, L, H). | [4](04-czas-koncentracji.md) |
| `hydrolog tc kerby` | Oblicz czas spływu powierzchniowego wzorem Kerby'ego. | [4](04-czas-koncentracji.md) |
| `hydrolog tc kerby-kirpich` | Oblicz czas koncentracji metodą Kerby–Kirpich (spływ + koryto). | [4](04-czas-koncentracji.md) |
| `hydrolog tc kirpich` | Oblicz czas koncentracji wzorem Kirpicha (długość i spadek drogi spływu). | [4](04-czas-koncentracji.md) |
| `hydrolog tc nrcs` | Oblicz czas koncentracji metodą opóźnienia NRCS (NEH 630) z L, Y i CN. | [4](04-czas-koncentracji.md) |
| `hydrolog tc watershed` | Oblicz czas koncentracji wybraną metodą z parametrów zlewni. | [4](04-czas-koncentracji.md) |
| `hydrolog cn list` | Zwróć pełną tablicę CN TR-55 (pokrycia, stany, grupy A–D). | – |
| `hydrolog cn lookup` | Odczytaj CN z tablic TR-55 dla grupy gleby i pokrycia terenu. | [3](03-opad-efektywny.md) |
| `hydrolog cn range` | Zwróć zakres CN pokrycia terenu po stanach hydrologicznych. | [3](03-opad-efektywny.md) |
| `hydrolog cn weighted` | Oblicz średnią ważoną CN zlewni złożonej z kilku pokryć lub gleb. | [3](03-opad-efektywny.md) |
| `hydrolog scs effective` | Oblicz opad efektywny metodą SCS-CN z sumy opadu lub hietogramu. | [3](03-opad-efektywny.md) |
| `hydrolog precip areal` | Oblicz opad obszarowy z posterunków: średnia arytmetyczna, Thiessen, IDW lub izohiety. | [2](02-opad.md) |
| `hydrolog precip hyetograph` | Oblicz hietogram opadu projektowego: blokowy, trójkątny, beta lub Euler II. | [2](02-opad.md) |
| `hydrolog uh clark` | Oblicz hydrogram jednostkowy Clarka z tc oraz stałej retencji R lub stosunku R/tc. | [5](05-hydrogram-jednostkowy.md) |
| `hydrolog uh nash` | Oblicz hydrogram jednostkowy Nasha z n i K, metodą Lutza lub regresją miejską. | [5](05-hydrogram-jednostkowy.md) |
| `hydrolog uh scs` | Oblicz hydrogram jednostkowy SCS (NRCS) z powierzchni i czasu koncentracji. | [5](05-hydrogram-jednostkowy.md) |
| `hydrolog uh snyder` | Oblicz syntetyczny hydrogram jednostkowy Snydera z L, Lc oraz współczynników Ct i Cp. | [5](05-hydrogram-jednostkowy.md) |
| `hydrolog hydrograph generate` | Oblicz projektowy hydrogram odpływu bezpośredniego: opad, SCS-CN, hydrogram jednostkowy, splot. | [2](02-opad.md), [4](04-czas-koncentracji.md), [5](05-hydrogram-jednostkowy.md), [12](12-studia-przypadkow.md) |
| `hydrolog route cascade` | Przeprowadź hydrogram przez kaskadę n zbiorników liniowych (Nash, Kalinin-Miljukow). | [6](06-transformacja-fali.md) |
| `hydrolog route lag` | Przeprowadź hydrogram metodą lagu: odpływ to dopływ przesunięty w czasie. | [6](06-transformacja-fali.md) |
| `hydrolog route level-pool` | Przeprowadź hydrogram przez zbiornik z tabelą pojemność-odpływ (level pool). | [6](06-transformacja-fali.md) |
| `hydrolog route muskingum` | Przeprowadź hydrogram metodą Muskingum: retencja K[XI + (1-X)O] na pododcinkach. | [6](06-transformacja-fali.md) |
| `hydrolog route muskingum-cunge` | Przeprowadź hydrogram metodą Muskingum-Cunge: K i X z prędkości fali, szerokości i spadku odcinka. | [6](06-transformacja-fali.md) |
| `hydrolog route network` | Przeprowadź hydrogramy przez sieć rzeczną: zlewnie, odcinki, zbiorniki, złącza. | [6](06-transformacja-fali.md) |
| `hydrolog route schematic` | Rozmieść sieć rzeczną na schemacie w stylu mapy metra, bez obliczania przepływów. | – |
| `hydrolog morphometry watershed` | Oblicz wskaźniki geometryczne, kształtu i rzeźby zlewni. | [1](01-zlewnia.md) |
| `hydrolog network stats` | Oblicz statystyki rzędów sieci rzecznej (Strahler lub Shreve). | [1](01-zlewnia.md) |
| `hydrolog stats baseflow` | Wydziel przepływ podziemny filtrem Lyne'a i Hollicka: wskaźnik BFI i stała recesji | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| `hydrolog stats characteristic` | Oblicz wartości charakterystyczne I i II stopnia (WQ…NQ, WWQ…NNQ, WWW…NNW) | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| `hydrolog stats low-flow` | Oblicz kwantyle niżówek dla okresów powtarzalności z minimów rocznych | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| `hydrolog stats low-flow-sequences` | Wykryj ciągi niżówkowe (susze) poniżej progu | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| `hydrolog stats regime` | Oblicz reżim odpływu: współczynniki Pardégo, typ reżimu Dynowskiej i sezonowość | [9](09-rezim-i-zmiennosc.md), [12](12-studia-przypadkow.md) |
| `hydrolog stats runoff-volume` | Oblicz roczne i miesięczne objętości odpływu oraz krzywą sumową roku | [9](09-rezim-i-zmiennosc.md), [12](12-studia-przypadkow.md) |
| `hydrolog hydrometrics rating-curve` | Dopasuj krzywą przepływu Q = a·(H − H₀)^b do par stan–przepływ | [9](09-rezim-i-zmiennosc.md) |
| `hydrolog hydrometrics water-level-zones` | Wyznacz strefy stanów wody wg Rybczyńskiego (NTW, STW, WTW) ze szeregu stanów | [9](09-rezim-i-zmiennosc.md) |
| `hydrolog soil hsg` | Zapisz GeoTIFF z grupami HSG sklasyfikowanymi z rastrów iłu, piasku i pyłu. | [3](03-opad-efektywny.md) |
| `hydrolog soil hsg-stats` | Oblicz powierzchnie i udziały grup HSG A-D z rastra HSG, opcjonalnie w prostokącie bbox. | [3](03-opad-efektywny.md) |
| `hydrolog soil texture` | Oblicz klasę uziarnienia USDA i grupę hydrologiczną gleby A-D dla jednej próbki gleby. | [3](03-opad-efektywny.md) |
| `hydrolog report generate` | Utwórz raport obliczeniowy hydrogramu projektowego w Markdown. | [12](12-studia-przypadkow.md) |
| `hydrolog view attribution` | Podaj wiersze, których wymagają regulaminy dostawców danych, i wiersze wycofane. | – |
| `hydrolog config show` | Pokaż obowiązujące ustawienia narzędzia i źródło każdego. | – |
| `hydrolog gui serve` | Uruchom przeglądarkowy interfejs Hydrologa na tym komputerze. | – |
| `hydrolog commands batch` | Uruchom wywołania katalogu (plik JSON Lines albo podane wprost) w jednym procesie. | [12](12-studia-przypadkow.md) |
| `hydrolog commands guide` | Wygeneruj z katalogu przewodnik (AGENTS.md, llms.txt, blok) dla agentów. | – |
| `hydrolog commands list` | Wymień polecenia katalogu: nazwa, operation_id i opis. | – |
| `hydrolog commands schema` | Zwróć opcje, wynik i zasady jednego polecenia albo strony katalogu. | – |
| `statystyk series duration-curve` | Oblicz krzywą czasu trwania szeregu dobowego z liczebnościami klas i klasą modalną | [8](08-przeplywy-charakterystyczne-nizowki.md), [12](12-studia-przypadkow.md) |
| `statystyk series frequency` | Oblicz kwantyle wezbrań dla okresów powtarzalności z maksimów rocznych | [7](07-przeplywy-maksymalne.md), [11](11-wskazniki-meteorologiczne.md), [12](12-studia-przypadkow.md) |
| `statystyk series harmonics` | Dopasuj harmoniki cyklu rocznego szeregu dobowego (średnia, amplituda, termin maksimum) | [9](09-rezim-i-zmiennosc.md) |
| `statystyk series homogeneity` | Zbadaj jednorodność maksimów rocznych testami Manna-Whitneya, Kołmogorowa-Smirnowa i Pettitta | [7](07-przeplywy-maksymalne.md), [10](10-jednorodnosc-i-trend.md), [12](12-studia-przypadkow.md) |
| `statystyk series joint-frequency` | Policz łączną tablicę częstości dwóch wielkości w klasach | – |
| `statystyk series mean-vector` | Oblicz wektor średni kierunków z wielkościami i jego stałość | – |
| `statystyk series rose` | Policz różę kierunków: pary kierunku i wielkości w sektorach | – |
| `statystyk series seasonality` | Oblicz średni termin i koncentrację dat maksimów albo minimów rocznych | [9](09-rezim-i-zmiennosc.md) |
| `statystyk series threshold-events` | Znajdź epizody i dni powyżej albo poniżej progu w szeregu dobowym | – |
| `statystyk series trend` | Zbadaj trend monotoniczny szeregu testem Manna–Kendalla i oszacuj nachylenie Sena | [7](07-przeplywy-maksymalne.md), [8](08-przeplywy-charakterystyczne-nizowki.md), [10](10-jednorodnosc-i-trend.md), [12](12-studia-przypadkow.md) |
| `statystyk aggregate daily` | Oblicz statystyki dobowe z wielolecia szeregu dobowego | – |
| `statystyk aggregate monthly` | Oblicz statystyki miesięczne z przedziałem ufności średniej (t-Studenta) | – |
| `statystyk config show` | Pokaż obowiązujące ustawienia narzędzia i źródło każdego. | – |
| `statystyk commands batch` | Uruchom wywołania katalogu (plik JSON Lines albo podane wprost) w jednym procesie. | – |
| `statystyk commands guide` | Wygeneruj z katalogu przewodnik (AGENTS.md, llms.txt, blok) dla agentów. | – |
| `statystyk commands list` | Wymień polecenia katalogu: nazwa, operation_id i opis. | – |
| `statystyk commands schema` | Zwróć opcje, wynik i zasady jednego polecenia albo strony katalogu. | – |
| `meteorolog climate hydrothermal` | Oblicz współczynnik hydrotermiczny Sielianinowa miesięcy IV–IX i dni IV–IX z Tśr > 10 °C | [11](11-wskazniki-meteorologiczne.md) |
| `meteorolog climate precipitation` | Oblicz statystyki opadu: sumy i normalne, maksima, dni z opadem, natężenie, opady duże, reżim | [11](11-wskazniki-meteorologiczne.md) |
| `meteorolog climate snow` | Oblicz pokrywę śnieżną każdej zimy: dni, największa grubość, pierwszy i ostatni dzień, śnieg świeży | [11](11-wskazniki-meteorologiczne.md) |
| `meteorolog climate spells` | Znajdź ciągi dni bezopadowych albo opadowych z najdłuższym ciągiem i liczebnościami lat | [11](11-wskazniki-meteorologiczne.md) |
| `meteorolog climate spi` | Oblicz SPI w kilku skalach oraz opad względny i jego klasy w miesiącach i latach | [11](11-wskazniki-meteorologiczne.md) |
| `meteorolog climate temperature` | Oblicz statystyki temperatury powietrza: średnie i normalne, dni charakterystyczne, stopniodni | [11](11-wskazniki-meteorologiczne.md) |
| `meteorolog wind direction` | Oblicz statystyki kierunku wiatru: przeważający kierunek, wiatr wypadkowy, stałość | – |
| `meteorolog wind rose` | Policz różę wiatrów: udziały obserwacji w sektorach kierunku i klasach prędkości; rysunek SVG | – |
| `meteorolog wind speed` | Oblicz statystyki prędkości wiatru: percentyle, gęstość mocy, rozkład Weibulla, porywy | – |
| `meteorolog config show` | Pokaż obowiązujące ustawienia narzędzia i źródło każdego. | – |
| `meteorolog commands batch` | Uruchom wywołania katalogu (plik JSON Lines albo podane wprost) w jednym procesie. | – |
| `meteorolog commands guide` | Wygeneruj z katalogu przewodnik (AGENTS.md, llms.txt, blok) dla agentów. | – |
| `meteorolog commands list` | Wymień polecenia katalogu: nazwa, operation_id i opis. | – |
| `meteorolog commands schema` | Zwróć opcje, wynik i zasady jednego polecenia albo strony katalogu. | – |

<!-- /generated:commands -->
