# Hydrologia stosowana z Hydrologiem

Podręcznik dla studentów, inżynierów i nauczycieli akademickich: zasady działania modeli i
wzorów, znaczenie zmiennych, zakresy stosowalności, typowe zastosowania, interpretacja wyników i
przykłady na otwartych danych z Polski i Czech oraz na danych umownych. Uczy wzorów trzech narzędzi rodziny Nogat:

- **Hydrologa** (zlewnia, opad projektowy, odpływ, hydrogramy, przepływy charakterystyczne);
- [**Statystyka**](https://github.com/Daldek/Statystyk) (częstość wezbrań, trend, jednorodność, krzywe czasu trwania, sezonowość);
- [**Meteorologa**](https://github.com/Daldek/Meteorolog) (klimat stacji: opad, temperatura, śnieg, susza).

Każda ramka wzoru i każde polecenie podaje narzędzie, które go liczy.

Tekst jest udostępniony na licencji [CC BY 4.0](LICENSE.md): wolno go kopiować, zmieniać i
włączać do własnych skryptów i materiałów dydaktycznych, z podaniem autorstwa („Hydrologia
stosowana z Hydrologiem”, Piotr de Bever i współautorzy, https://github.com/Daldek/Hydrolog).
Kod narzędzi pozostaje na licencji MIT.

## Jak czytać

- Każdy rozdział zaczyna się od idei fizycznej i założeń, potem podaje wzory z pełnym opisem
  zmiennych i jednostek, zakres stosowalności, typowe zastosowania i błędy, a kończy przykładem.
- Wzory, stałe i zakresy w ramkach oznaczonych jako generowane pochodzą wprost ze specyfikacji
  formuł w kodzie narzędzia, które je liczy (standard Nogat CMP); nie są przepisywane ręcznie, więc zawsze
  odpowiadają temu, co program liczy. Jak czytać ramkę, wyjaśnia dodatek D
  ([D.7](D-weryfikacja.md#d7-jak-czytać-ramkę-wygenerowaną-ze-specyfikacji)).
- Przykład przewodni: zlewnia Kamiennika po przekrój w Świerzawie (dorzecze Kaczawy),
  37,22 km². Prowadzi przez cały łańcuch obliczeń: od charakterystyk zlewni do hydrogramu
  projektowego.
- Każdy przykład podaje polecenie, którym można go powtórzyć: `hydrolog …`, `statystyk …` albo
  `meteorolog …`. Rozdziały 7, 10 i 11 podają polecenia z nazwami plików do podstawienia; ich
  przykłady liczbowe liczy się wydanymi wersjami narzędzi.

## Spis treści

1. Zlewnia i jej charakterystyki: powierzchnia, długości, spadki, wskaźniki kształtu, krzywa
   hipsograficzna, sieć rzeczna (rzędowość Strahlera i Shreve’a), gęstość sieci.
2. Opad: opad obszarowy (średnia arytmetyczna, wieloboki Thiessena, IDW, izohiety), opady
   maksymalne o określonym czasie trwania i prawdopodobieństwie przewyższenia PMAXTP
   (IMGW-PIB; to kwantyle, nie opad maksymalny prawdopodobny PMP), hietogramy projektowe
   (blokowy, trójkątny, Beta, Euler typu II).
3. Opad efektywny: metoda SCS-CN (retencja, straty początkowe, warunki wilgotnościowe AMC),
   tablice CN, grupy hydrologiczne gleb (HSG) i klasy uziarnienia USDA.
4. Czas koncentracji: definicje i wzory (Kirpich, NRCS, Giandotti, FAA, Kerby, Kerby–Kirpich),
   zakresy stosowalności, porównanie wyników.
5. Hydrogram jednostkowy: system liniowy i splot; modele SCS, Snydera, Nasha (z parametrami
   Lutza) i Clarka; hydrogram odpływu bezpośredniego i bilans objętości.
6. Transformacja fali wezbraniowej: Muskingum, Muskingum–Cunge, zbiornik (metoda Pulsa),
   kaskada zbiorników liniowych, przesunięcie w czasie; sieć rzeczna; warunki stabilności.
7. Przepływy maksymalne prawdopodobne (Statystyk): maksima roczne i lata z brakami, pozycje
   wykreślne, rozkłady (GEV, logarytmiczno-normalny, Pearsona typu III, Weibulla), estymacja
   (L-momenty, momenty, największa wiarygodność, najmniejsze kwadraty), ocena dopasowania,
   przedziały ufności, przepływ miarodajny i kontrolny.
8. Przepływy charakterystyczne i niżówki: WWQ…NNQ, krzywe czasu trwania (Statystyk), niżówki
   i deficyty, rozkład minimów rocznych, przepływ podstawowy (filtr Lyne’a–Hollicka, BFI), recesja,
   sygnatury hydrologiczne (CAMELS-PL).
9. Reżim i zmienność: współczynniki Pardégo, typy reżimu według Dynowskiej, wskaźnik sezonowości,
   sezonowość ekstremów i analiza harmoniczna (Statystyk), krzywa natężenia przepływu, strefy
   stanów wody.
10. Jednorodność i trend (Statystyk): jak czytać wynik testu, niezależność wartości, testy
    Manna–Kendalla, Manna–Whitneya, Kołmogorowa–Smirnowa i Pettitta, nachylenie Sena.
11. Wskaźniki meteorologiczne (Meteorolog): normy i braki danych według WMO, wskaźniki opadowe
    (ETCCDI, PCI, sezonowość), klasyfikacja Kaczorowskiej, ciągi dni suchych i mokrych, SPI, dni
    charakterystyczne i stopniodni, pokrywa śnieżna, współczynnik hydrotermiczny Sielianinowa.
12. Studia przypadków: hydrogram projektowy zlewni Kamiennika z oceną, które
    założenia najbardziej zmieniają wynik; charakterystyka hydrologiczna wodowskazu Vidnava na Vidnavce
    (otwarte dane ČHMÚ); zestawienie obu dróg.

Dodatki: A. Oznaczenia i jednostki · B. Słowniczek polsko-angielski · C. Bibliografia ·
D. Jak Hydrolog sprawdza poprawność wzorów · E. Polecenia narzędzi a rozdziały podręcznika.

## Dla autorów

Rozdział nie przepisuje równań, stałych ani zakresów wzorów: wstawia ramkę generowaną ze
specyfikacji, czyli parę znaczników, każdy w osobnym wierszu, poza blokiem kodu, z pustym
wnętrzem:

```markdown
<!-- spec:kirpich -->
<!-- /spec:kirpich -->
```

- `spec:NAZWA`: wzór grupy A (`formulas/<nazwa>.toml`) albo wzór grupy B z tabeli „Tier B”
  katalogu wzorów Hydrologa ([`docs/FORMULAS.md`](../FORMULAS.md)), Statystyka
  ([`docs/FORMULAS.md`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md)) albo Meteorologa
  ([`docs/FORMULAS.md`](https://github.com/Daldek/Meteorolog/blob/main/docs/FORMULAS.md));
- `spec:NARZĘDZIE/NAZWA`: wzór drugiego narzędzia, gdy dwa mają wzór o tej samej nazwie (na przykład
  `meteorolog/seasonality_index`); sama nazwa oznacza wtedy wzór Hydrologa;
- `spec-table:NAZWA`: tablice opublikowane specyfikacji Hydrologa wiersz po wierszu (na przykład
  `tr55_cn`, `texture_hsg`, `usda_texture`, `scs`);
- `generated:units`, `generated:symbols`, `generated:formulas`, `generated:commands`:
  wykazy dodatków A, D i E.

Polecenie `uv run scripts/generate_handbook.py` wypełnia ramki, a z `--check` tylko sprawdza,
czy są aktualne; nieznana nazwa zatrzymuje generator. Polskie teksty specyfikacji są w pliku
[`_specs_pl.toml`](_specs_pl.toml), a wzór, który nie ma w nim wpisu, dostaje go poleceniem
`uv run scripts/generate_handbook.py --template NAZWA` (wzór wpisu do przetłumaczenia).
Gdy angielski tekst specyfikacji któregoś narzędzia się zmieni, generator zatrzymuje się, dopóki ktoś
nie przejrzy polskiego wpisu. Wzór bez specyfikacji opisuje się słowami ze źródłem, a w miejscu przyszłej ramki zostawia
wiersz `<!-- TODO spec: krótki opis -->`.

## Stan

Rozdziały 1–12 i dodatki A–E są napisane; rozdziały 7, 10 i 11 nie mają jeszcze przykładów liczbowych.
Rozdziały powstały na podstawie przeglądu literatury przeprowadzonego dla każdej rodziny wzorów; źródła
niedostępne w otwartym dostępie są wymienione w bibliografii z adnotacją. Rozdziału nie mają wiatr i róże
kierunków, tablice łącznej częstości ani epizody powyżej progu: opisują je dokumentacje Meteorologa i Statystyka.
