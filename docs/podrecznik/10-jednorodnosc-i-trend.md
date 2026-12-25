# 10. Jednorodność i trend

Analiza częstości przepływów maksymalnych (rozdział 7) zakłada, że maksima roczne pochodzą z jednego, niezmiennego
rozkładu prawdopodobieństwa: szereg jest jednorodny (*homogeneous*) i stacjonarny (*stationary*). Założenie to łamią
zmiany klimatu i użytkowania zlewni, budowa zbiornika, regulacja koryta, a także zmiany samego wodowskazu i krzywej
natężenia przepływu (p. 9.7). Dlatego metodyka KZGW (2017, s. 7–11) wymaga sprawdzenia jednorodności szeregu przed
obliczeniem przepływów o zadanym prawdopodobieństwie przewyższenia.

Rozdział opisuje testy, którymi [Statystyk](https://github.com/Daldek/Statystyk), narzędzie rodziny Nogat do statystyk
szeregów czasowych, bada szereg wartości rocznych (polecenia `statystyk series trend` i
`statystyk series homogeneity`): test Manna–Kendalla (trend monotoniczny) z nachyleniem Sena (wielkość zmiany), testy
dwóch prób Manna–Whitneya i Kołmogorowa–Smirnowa (różnica między częściami szeregu) oraz test Pettitta (punkt zmiany,
*change point*). Zaczyna od tego, jak czytać wynik każdego testu statystycznego.

> **Przykład liczbowy.** Przykłady do tego rozdziału liczy się wydanymi wersjami narzędzi. Nazwy plików w poleceniach
> zastąp własnymi; oba polecenia na maksimach rocznych wodowskazu pokazuje rozdział 12 (p. 12.2, krok 5).

## 10.1. Jak czytać wynik testu statystycznego

Test statystyczny (*hypothesis test*) sprawdza, czy dane są zgodne z hipotezą zerową $H_0$ (*null hypothesis*): w tym
rozdziale – „szereg nie ma trendu” albo „obie części szeregu pochodzą z tego samego rozkładu”. Z danych liczy się
statystykę testową, a z jej rozkładu przy prawdziwej $H_0$ – poziom krytyczny $p$ (*p-value*).

- **$p$** to prawdopodobieństwo otrzymania statystyki co najmniej tak skrajnej jak obliczona, gdyby $H_0$ była
  prawdziwa (Helsel i in. 2020, rozdz. 4). Nie jest to prawdopodobieństwo, że $H_0$ jest prawdziwa.
- **Poziom istotności $\alpha$** (*significance level*) to ryzyko błędnego odrzucenia prawdziwej $H_0$ (błąd pierwszego
  rodzaju), które godzimy się ponieść. Wybiera się go przed obliczeniami; najczęściej $\alpha = 0{,}05$, jak w metodyce
  KZGW (2017). Hipotezę odrzuca się, gdy $p < \alpha$.
- **Brak podstaw do odrzucenia $H_0$ nie dowodzi, że $H_0$ jest prawdziwa.** Test może nie wykryć istniejącej zmiany
  (błąd drugiego rodzaju), zwłaszcza w krótkim szeregu albo przy małej zmianie: moc testu (*power*) rośnie z liczbą
  lat. Słowo „jednorodny” w wyniku Statystyka (`homogeneous: true`) znaczy tylko, że test nie wykrył różnicy
  ([ADR-0022](../decisions/0022-homogeneity-tests.md)).
- **$p$ nie mówi, jak duża jest zmiana.** Przy długim szeregu nawet mała, praktycznie bez znaczenia zmiana daje małe
  $p$. Dlatego obok testu Manna–Kendalla Statystyk podaje nachylenie Sena z przedziałem ufności.
- **Raportuj liczbę wartości, hipotezy, $\alpha$ i samo $p$**, a nie tylko „$p < 0{,}05$”, żeby czytelnik mógł ocenić
  wynik przy innym poziomie istotności (Helsel i in. 2020, rozdz. 4.6).

### Niezależność wartości

Wszystkie testy tego rozdziału zakładają, że wartości są **niezależne**. Kolejne przepływy dobowe czy miesięczne są
silnie skorelowane, więc testy stosuje się do wartości rocznych (maksimów, minimów, średnich). Gdy i wartości roczne
są skorelowane (np. średnie roczne przepływy dużych rzek), test zbyt często wykrywa trend, którego nie ma: w szeregach
symulowanych bez żadnej zmiany, o długości od 30 do 60 wartości, test Manna–Kendalla na poziomie 0,05 znajduje trend
w około 10 szeregach na 100 przy autokorelacji 0,2, w 20 przy 0,4 i w 30 przy 0,6. Miarą zależności sąsiednich
wartości jest współczynnik autokorelacji pierwszego rzędu (*lag-one serial correlation*):

<!-- spec:lag_one_correlation -->

<a id="spec-lag_one_correlation"></a>

> **Współczynnik autokorelacji pierwszego rzędu i jego górna granica dla wartości niezależnych** · Statystyk, specyfikacja [`lag_one_correlation`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#lag_one_correlation) · wersja wzoru 1 · status: **sprawdzony tylko wyroczniami** (`oracle only`)
>
> $$
> r_1 = \frac{\frac{1}{n-1}\sum_{t=1}^{n-1}(x_t - \bar{x})(x_{t+1} - \bar{x})}{\frac{1}{n}\sum_{t=1}^{n}(x_t - \bar{x})^2},\quad r_{1,u} = \frac{-1 + 1{,}645\sqrt{n - 2}}{n - 1}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x_t$ | `values` (ciąg) | Szereg w kolejności czasowej, po jednej wartości na krok, w dowolnej jednostce | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 4) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $r_1$ | `correlation` | Współczynnik autokorelacji pierwszego rzędu | – | (−∞; ∞) |
> | $r_{1,u}$ | `upper_limit` | Granica, poniżej której współczynnik wartości niezależnych pozostaje w około 95 na 100 szeregów | – | (−∞; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | n >= 3: granica wymaga sqrt(n - 2) powyżej 0 | `enough_values` | odmowa obliczeń: wzór jest nieokreślony | (źr. 2) |
> | min(x) < max(x): współczynnik powstaje z dzielenia przez wariancję, a ta przy równych wartościach jest zerowa | `values_not_all_equal` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $z$ | `normal_quantile` | Kwantyl rozkładu normalnego dla testu dwustronnego | 329/200 | – | (źr. 2) |
>
> **Konwencje**
>
> - dzielniki n - 1 dla iloczynów i n dla kwadratów (wzór 14a u Yue i in.); funkcja acf w R dzieli obie sumy przez n, co daje (n - 1) / n tego współczynnika
> - sąsiednie są kolejne wartości podanego szeregu: brakujące lata ich nie rozdzielają
> - górna granica testu dwustronnego na poziomie 0,10, czyli jednostronnego na poziomie 0,05: tylko autokorelacja dodatnia sprawia, że test odrzuca hipotezę zbyt często
>
> **Założenia**
>
> - wartości o rozkładzie zbliżonym do normalnego (Anderson 1942); trend albo skok w szeregu także podnosi współczynnik
>
> **Zgodność z obserwacjami według źródeł:** brak: opis szeregu; Yue i in. (2002) stosują go do przepływów rocznych rzek kanadyjskich
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Yue, S., Pilon, P., Phinney, B., Cavadias, G. (2002). The influence of autocorrelation on the ability to detect trend in hydrological series. Hydrological Processes 16, 1807-1829, eqs. 14a and 14b, p. 1813: r_k = [1/(n - k)] sum (X_t - mean)(X_(t+k) - mean) / {(1/n) sum (X_t - mean)^2}, after Salas et al. (1980) <https://doi.org/10.1002/hyp.1095>
> 2. Yue, S., Pilon, P., Phinney, B., Cavadias, G. (2002). The influence of autocorrelation on the ability to detect trend in hydrological series. Hydrological Processes 16, 1807-1829, Appendix B, eq. B1, p. 1827: [-1 - 1.645 sqrt(n - 2)] / (n - 1) <= r1 <= [-1 + 1.645 sqrt(n - 2)] / (n - 1), the two-tailed test at 0.10, after Anderson (1942), Yevjevich (1972) and Salas et al. (1980) <https://doi.org/10.1002/hyp.1095>
> 3. Anderson, R.L. (1942). Distribution of the serial correlation coefficients. Annals of Mathematical Statistics 13(1), 1-13 — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), tables 1.1, 1.2, 3.10 and 3.13: annual maxima of 0.81 to 111 m3/s, the series of the tests whose independence is checked <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
>
> Funkcja `statystyk.autocorrelation.lag_one_correlation`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:lag_one_correlation -->

Trend albo skok sam podnosi ten współczynnik, dlatego Statystyk najpierw odejmuje zmianę, którą wskazał test:

<!-- spec:independence_check -->

<a id="spec-independence_check"></a>

> **Sprawdzenie niezależności wartości szeregu** · Statystyk, wzór grupy B [`independence_check`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** `lag_one_correlation` szeregu po odjęciu zmiany, którą wskazał test, podawany tylko wtedy, gdy przekracza swoją górną granicę: w `series trend` po odjęciu prostej Sena, w `series homogeneity` po odjęciu średniej każdej z części szeregu przed punktem zmiany Pettitta i po nim (źr. 1)
>
> **Konwencja:** sprawdza założenie testu: nie zmienia żadnej wartości p ani decyzji; nie jest podawany, gdy reszta jest stała albo wynika tylko z zaokrąglenia wartości
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Yue, S., Pilon, P., Phinney, B., Cavadias, G. (2002). The influence of autocorrelation on the ability to detect trend in hydrological series. Hydrological Processes 16, 1807-1829, steps 1 and 2, p. 1822: the series is detrended by Sen's slope and r1 computed from the rest <https://doi.org/10.1002/hyp.1095>
>
> Funkcja `statystyk.autocorrelation.serial_correlation`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:independence_check -->

Gdy współczynnik reszty przekracza granicę, wynik testu ma uwagę `serial_correlation`. Uwaga nie zmienia $p$ ani decyzji;
mówi, że na decyzji nie można polegać. W `series homogeneity` pojawia się też wtedy, gdy szereg ma zmianę innego
kształtu niż skok, na przykład trend. Brak uwagi nie dowodzi niezależności, zwłaszcza w krótkim szeregu. Istnieją testy
zmodyfikowane dla wartości skorelowanych (Hamed i Rao 1998; Yue i Wang 2004), ale Statystyk ich nie oferuje.

Trzeba też pamiętać o wielokrotnym testowaniu: przy wielu stacjach albo wielu testach część odrzuceń wypada
przypadkiem, średnio w odsetku równym $\alpha$.

## 10.2. Test Manna–Kendalla

**Idea.** Test Manna–Kendalla (*Mann–Kendall test*) porównuje każdą parę wartości szeregu: liczy, ile razy wartość
późniejsza jest większa od wcześniejszej, a ile razy mniejsza. Statystyka $S$ to różnica tych liczb: duża dodatnia przy
trendzie rosnącym, duża ujemna przy malejącym, bliska zera bez trendu (Mann 1945; Kendall 1975; Hirsch, Slack i Smith
1982; Gilbert 1987). Test jest nieparametryczny: nie zakłada rozkładu normalnego, a ponieważ korzysta tylko ze
znaków różnic, pojedyncza wartość odstająca ma na niego mały wpływ. Wykrywa trend monotoniczny, niekoniecznie
liniowy.

<!-- spec:mann_kendall -->

<a id="spec-mann_kendall"></a>

> **Test trendu Manna–Kendalla: S, Var(S) z poprawką na wiązania, Z i dwustronne p** · Statystyk, specyfikacja [`mann_kendall`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#mann_kendall) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> S = \sum_{i<j} \operatorname{sgn}(x_j - x_i),\quad \operatorname{Var}(S) = \frac{n(n-1)(2n+5) - \sum_p t_p(t_p-1)(2t_p+5)}{18},\quad Z = \frac{S - \operatorname{sgn} S}{\sqrt{\operatorname{Var}(S)}},\quad p = \begin{cases} P(|S'| \ge |S|) & n < n_0 \\ 2\,P(Z' > |Z|) & n \ge n_0 \end{cases}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x_i$ | `values` (ciąg) | Szereg uporządkowany w czasie, po jednej wartości na krok czasowy: maksima, średnie lub minima roczne, sumy lub liczebności, w dowolnej jednostce | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 7) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $S$ | `s` (liczba całkowita) | Statystyka S Kendalla: liczba par rosnących pomniejszona o liczbę par malejących | – | (−∞; ∞) |
> | $\operatorname{Var}(S)$ | `var_s` | Wariancja S przy braku trendu, z poprawką na grupy wartości równych; 0 dla szeregu wartości równych | – | [0; ∞) |
> | $Z$ | `z` | Standaryzowana statystyka z poprawką na ciągłość równą jeden | – | (−∞; ∞) |
> | $p$ | `p_value` | Dwustronna wartość p hipotezy braku trendu; wartość mniejszą od najmniejszej dodatniej liczby zmiennoprzecinkowej zastępuje się tą liczbą | – | (0; 1] |
> | – | `p_value_method` (wybór) | Sposób wyznaczenia p: dokładny poniżej n0 wartości, przybliżenie normalne od n0 | – | jedna z: `exact`, `normal` |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | n >= 3 | `enough_values` | odmowa obliczeń: wzór jest nieokreślony | (źr. 4) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $n_0$ | `exact_below` | Liczba wartości, od której wartość p wyznacza się z przybliżenia normalnego | 10 | wartości | (źr. 8) |
>
> **Konwencje**
>
> - wartości są wiązane, gdy są dokładnie równe (szereg liczony w arytmetyce zmiennoprzecinkowej należy najpierw zaokrąglić do jego dokładności); sgn(0) = 0, jak definiuje KZGW (2017) we wzorze 1.2, choć w podanych tam przykładach obliczeniowych parę wiązaną liczy się jako -1
> - Var(S) z poprawką na grupy wartości wiązanych (Gilbert, wzór 16.3; Hirsch i in., wzór 3b; pakiet R trend); KZGW (2017, s. 11) pomija tę poprawkę
> - Z z poprawką na ciągłość o jeden w stronę 0 oraz Z = 0 dla S = 0 (Gilbert, wzór 16.4; KZGW, wzór 1.4)
> - wartość p jest dwustronna: poniżej n0 wartości — dokładne P(\|S'\| >= \|S\|) po wszystkich różnych uporządkowaniach wartości, jednakowo prawdopodobnych przy braku trendu, z uwzględnieniem wiązań (współczynniki q-wielomianowe, MacMahon 1916); od n0 wartości — 2 P(Z' > \|Z\|) z górnego ogona rozkładu normalnego (`norm.sf` z scipy, jak pakiet R trend), co zachowuje cyfry znaczące przy silnym trendzie
> - wartość p mniejszą od najmniejszej dodatniej liczby zmiennoprzecinkowej (\|Z\| powyżej około 38,5) zastępuje się tą liczbą, końcem fizycznego przedziału (0, 1]
> - szereg w dowolnej jednostce: statystyki są bezwymiarowe
>
> **Założenia**
>
> - wartości są niezależne i mają jednakowy rozkład przy braku trendu (Gilbert 1987, s. 213; KZGW 2017, s. 10): autokorelacja, np. przepływów dobowych lub miesięcznych, sprawia, że test zbyt często odrzuca hipotezę
> - wartości są uporządkowane w czasie, po jednej na krok czasowy; luki w zapisie nie wchodzą do testu
>
> **Zgodność z obserwacjami według źródeł:** brak: test hipotezy o braku trendu; jego źródła nie porównują go z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Gilbert, R.O. (1987). Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, New York, eqs. 16.1 to 16.4, pp. 209-211: S, Var(S) corrected for ties, Z with a continuity correction of one; section 16.4.1 and table A18: the exact probabilities of S below n = 10 <https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf>
> 2. Hirsch, R.M., Slack, J.R., Smith, R.A. (1981). Techniques of trend analysis for monthly water quality data. U.S. Geological Survey Open-File Report 81-488 (Water Resources Research 18(1), 107-121, 1982), eqs. 1, 2, 3b and 4, PDF pp. 6-7: S, its variance with ties after Kendall (1975) and Z; 'even for n = 10 the normal approximation is excellent, provided one uses a continuity correction of one unit' <https://pubs.usgs.gov/of/1981/0488/report.pdf>
> 3. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), eqs. 1.1 to 1.4, pp. 10-11: S with sgn(0) = 0, its variance without the correction for ties, u = (S - sgn S) / sigma, the normal approximation 'już dla N >= 10' <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
> 4. Pohlert, T. trend: Non-Parametric Trend Tests and Change-Point Detection, R package version 1.1.10, CRAN, R/mk.test.R: at least 3 values ('x' must have at least 3 elements), S, varS corrected for ties, z = sgn(S) (\|S\| - 1) / sigma, the two-sided p 2 min(0.5, P(Z > \|z\|)) <https://cran.r-project.org/package=trend>
> 5. Mann, H.B. (1945). Nonparametric tests against trend. Econometrica 13, 245-259 — *źródło niedostępne publicznie (dostarczone przez autora)*
> 6. Kendall, M.G. (1975). Rank Correlation Methods, 4th ed. Griffin, London, p. 55: the normal approximation of S from n = 10 (quoted by Gilbert 1987, p. 211) — *źródło niedostępne publicznie (dostarczone przez autora)*
> 7. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1 (pp. 11-12), 1.2 (pp. 13-14), 3.10 (p. 48) and 3.13 (pp. 55-56): the Mann-Kendall test of the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: annual maxima of 0.81 to 111 m3/s <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
> 8. Gilbert, R.O. (1987). Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, New York, section 16.4.2, p. 211: the normal approximation from n = 10 after Kendall (1975, p. 55), as KZGW (2017, p. 11) and Hirsch et al. (1981, PDF p. 7) state it; section 16.4.1 and table A18: the exact probabilities below <https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf>
>
> Funkcja `statystyk.stationarity.mann_kendall`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:mann_kendall -->

**Polecenie.** Szereg podaje się w pliku albo wprost (`--values`, z latami w `--value-years`):

```bash
statystyk series trend --input-file wartosci_roczne.csv --value-column Qmax --year-column year --alpha 0.05
```

Wynik podaje $S$ (`s_statistic`), $\mathrm{Var}(S)$ (`var_s`), $Z$ (`z_score`), $p$ (`p_value`) z drogą jego
obliczenia, decyzję (`trend_detected`, `trend_direction`) i nachylenie Sena (p. 10.3).

**Konwencje Statystyka.** Wartości równe (*ties*) to wartości dokładnie równe; szereg policzony w arytmetyce
zmiennoprzecinkowej trzeba najpierw zaokrąglić do dokładności pomiaru, bo 4,7 i 4,6999999 nie są dla testu równe (sumy
opadu Meteorolog zaokrągla sam, p. 11.1; [ADR-0033](../decisions/0033-review-of-the-station-analyses.md)). Wariancja
$S$ jest pomniejszona o poprawkę na grupy wartości równych, jak u Gilberta (1987) i w pakiecie R `trend`; metodyka
KZGW (2017, s. 11) tej poprawki nie stosuje. Dla krótkiego szeregu (mniej niż $n_0$ wartości) $p$ pochodzi z
dokładnego rozkładu $S$ – wszystkich uporządkowań wartości, jednakowo prawdopodobnych przy braku trendu – a od $n_0$
wartości z przybliżenia normalnego z poprawką na ciągłość (Gilbert 1987, rozdz. 16.4;
[ADR-0049](../decisions/0049-exact-small-sample-p-values-and-intervals-of-independent-values.md)). Pole
`p_value_method` mówi, którą drogę wybrano (`exact` albo `normal`). Decyzję i kierunek trendu opisuje ramka:

<!-- spec:trend_decision -->

<a id="spec-trend_decision"></a>

> **Decyzja o istnieniu i kierunku trendu w teście Manna–Kendalla** · Statystyk, wzór grupy B [`trend_decision`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** `trend_detected` to p < alpha; `trend_direction` to `increasing` dla S > 0 i `decreasing` dla S < 0, gdy wykryto trend, w przeciwnym razie `none`; przedział Sena jest podawany od dziesięciu wartości, a poniżej nich lub gdy ranga wypada poza zakres nachyleń — null (źr. 1)
>
> **Konwencja:** test dwustronny na poziomie alpha podanym przez wywołującego, przedział na poziomie 1 - alpha; czasy muszą ściśle rosnąć (jedna wartość na krok czasowy)
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Gilbert, R.O. (1987). Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, New York, eqs. 16.1 to 16.4, pp. 209-211: S, Var(S) corrected for ties, Z with a continuity correction of one; section 16.4.1 and table A18: the exact probabilities of S below n = 10 <https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf>
>
> Funkcja `statystyk.stationarity.mann_kendall_test`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:trend_decision -->

**Zakres stosowania.** Wartości roczne, niezależne, w kolejności czasowej, po jednej na rok; brakujące lata nie
zmieniają testu (liczy się tylko kolejność), ale z latami (`--value-years` albo `--year-column`) nachylenie Sena jest liczone
na rok, a bez nich na krok szeregu:

<!-- spec:trend_times -->

<a id="spec-trend_times"></a>

> **Czasy wartości w teście Manna–Kendalla i nachyleniu Sena** · Statystyk, wzór grupy B [`trend_times`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** czasy wartości: ich lata (`years`, `year_column`) albo, bez nich, kroki 0, 1, 2 … szeregu; brakująca wartość jest pomijana, ale zachowuje swój krok (źr. 1)
>
> **Konwencja:** nachylenie Sena na rok przy podanych latach, na krok bez nich
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Gilbert, R.O. (1987). Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, New York, section 16.5, eqs. 16.8 and 16.9, p. 218: the N' slopes (x_i' - x_i) / (i' - i) of the pairs of data i' > i of different times (several values of one time give no slope among themselves), their median; Example 16.5, p. 219 <https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf>
>
> Funkcja `statystyk.operations.series_trend`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:trend_times -->

Polskie zastosowania to przede wszystkim szeregi kilkudziesięciu maksimów rocznych przed analizą
częstości (KZGW 2017) oraz trendy wskaźników klimatycznych (rozdział 11).

**Typowe błędy.**

- **Remisy liczone jako −1.** W przykładach metodyki KZGW (2017) para wartości równych liczy się jako −1, choć wzór (1.2)
  metodyki daje dla niej 0, więc wydrukowanych wartości $S$ nie należy brać za wzorcowe.
- **Wartości „prawie równe”** z obliczeń zmiennoprzecinkowych (zaokrąglij szereg do dokładności danych).
- **Test wartości dobowych** zamiast rocznych: silna autokorelacja daje fałszywe trendy.
- **Testowanie wielu szeregów i raportowanie tylko istotnych.**

## 10.3. Nachylenie Sena i jego przedział ufności

**Idea.** Test mówi, czy trend jest, a nachylenie Sena (*Sen's slope*, estymator Theila–Sena) – jak szybko wartości się
zmieniają: to mediana nachyleń odcinków łączących wszystkie pary punktów szeregu (Sen 1968; Gilbert 1987, rozdz. 16.5;
Helsel i in. 2020, rozdz. 10.1). Mediana sprawia, że wartości odstające mają na wynik mały wpływ, inaczej niż w
regresji liniowej. Wyraz wolny prostej to wyraz Conovera (Conover 1980), czyli wartość prostej w chwili zerowej.

<!-- spec:sen_slope -->

<a id="spec-sen_slope"></a>

> **Nachylenie Sena szeregu z wyrazem wolnym Conovera** · Statystyk, specyfikacja [`sen_slope`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#sen_slope) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> b = \operatorname*{median}_{t_i < t_j} \frac{x_j - x_i}{t_j - t_i},\quad a = \operatorname{median}(x) - b \operatorname{median}(t)
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x_i$ | `values` (ciąg) | Szereg, po jednej wartości na każdą chwilę z `times`, w dowolnej jednostce; nachylenie ma jednostkę szeregu na jednostkę czasu | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 5) |
> | $t_i$ | `times` (ciąg) | Czas każdej kolejnej wartości: jej rok albo krok 0, 1, 2 … szeregu; kilka wartości może mieć ten sam czas. Nachylenie jest wyrażone na jednostkę tych czasów | a | (−∞; ∞) | nie podano w źródłach | [1965; 2005] (źr. 6) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $b$ | `slope` | Nachylenie Sena: mediana nachyleń par o różnych czasach, w jednostce wartości na jednostkę czasu | m³/s/a | (−∞; ∞) |
> | $a$ | `intercept` | Wyraz wolny Conovera: wartość prostej w czasie 0 (w roku 0 przy latach) | m³/s | (−∞; ∞) |
> | $N'$ | `n_slopes` (liczba całkowita) | Liczba par o różnych czasach | – | [1; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jeden czas na każdą wartość | `same_length` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | t[i+1] >= t[i]: wartości uporządkowane w czasie, dopuszczalne kilka wartości z jednego czasu | `times_in_order` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | t[-1] > t[0]: nachylenie wymaga dwóch wartości o różnych czasach | `two_times` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | 2 (max x - min x) / (najmniejszy krok t) oraz prosta (max x - min x) / (najmniejszy krok t) max\|t\| + max\|x\| są skończone w float64: tak samo każde nachylenie, różnica dwóch nachyleń i wyraz wolny | `slopes_in_float64` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Konwencje**
>
> - nachylenia tylko par o różnych czasach: kilka wartości z jednego czasu (przypadek wzoru 16.5 Gilberta) nie daje nachylenia między sobą
> - na jednostkę podanych czasów: na rok przy latach, na krok przy krokach 0, 1, 2 … szeregu; pakiety R trend i modifiedmk liczą nachylenia na krok indeksu, co daje to samo, gdy lata następują po sobie
> - mediana parzystej liczby nachyleń jest średnią dwóch środkowych
> - wyraz wolny Conovera median(x) - b median(t) (Helsel i in. 2020, wzór 10.3), czyli wartość prostej w t = 0; opis pakietu R trend (*vignette*) podaje inną możliwość: medianę reszt
> - co najwyżej 5 000 wartości: wszystkie nachylenia są przechowywane w pamięci, po osiem bajtów każde, 100 MB przy 5 000 wartości; estymator jest przeznaczony dla wartości niezależnych, rocznych lub miesięcznych, których najdłuższe serie liczą kilkaset lat
>
> **Założenia**
>
> - liniowy trend wartości w czasie; estymator jest odporny na wartości odstające, nie na autokorelację wartości (podobnie jak test Manna–Kendalla)
>
> **Zgodność z obserwacjami według źródeł:** brak: estymator nachylenia trendu monotonicznego; jego źródła nie porównują go z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Gilbert, R.O. (1987). Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, New York, section 16.5, eqs. 16.8 and 16.9, p. 218: the N' slopes (x_i' - x_i) / (i' - i) of the pairs of data i' > i of different times (several values of one time give no slope among themselves), their median; Example 16.5, p. 219 <https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf>
> 2. Helsel, D.R., Hirsch, R.M., Ryberg, K.R., Archfield, S.A., Gilroy, E.J. (2020). Statistical Methods in Water Resources. U.S. Geological Survey Techniques and Methods 4-A3, section 10.1.1, eqs. 10.1 to 10.3, pp. 266-268: the Theil-Sen slope, the median of all pairwise slopes, and the intercept b0 = y_med - b1 x_med (Conover 1999) <https://pubs.usgs.gov/tm/04/a03/tm4a3.pdf>
> 3. Sen, P.K. (1968). Estimates of the regression coefficient based on Kendall's tau. Journal of the American Statistical Association 63, 1379-1389 — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. Conover, W.J. (1980). Practical Nonparametric Statistics, 2nd ed. Wiley, New York, the intercept median(x) - slope median(t) — *źródło niedostępne publicznie (dostarczone przez autora)*
> 5. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1 (pp. 11-12), 1.2 (pp. 13-14), 3.10 (p. 48) and 3.13 (pp. 55-56): the Mann-Kendall test of the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: annual maxima of 0.81 to 111 m3/s <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
> 6. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1 (pp. 11-12), 1.2 (pp. 13-14), 3.10 (p. 48) and 3.13 (pp. 55-56): the Mann-Kendall test of the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: the years 1965 to 2005 <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
>
> Funkcja `statystyk.stationarity.sen_line`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:sen_slope -->

Przedział ufności (*confidence interval*) nachylenia wyznacza się z rang uporządkowanych nachyleń, przesuniętych o
wielkość zależną od wariancji $S$ tego samego testu (Gilbert 1987, rozdz. 16.5). Statystyk interpoluje między rangami,
jak w przykładzie 16.5 i programie Gilberta; pakiet R `trend` zaokrągla rangi, przez co dla krótkich szeregów granice
różnią się o kilka procent. Przedział ma ten sam poziom ufności $1 - \alpha$ co test, a dla szeregu krótszego niż
$n_0$ wartości nie jest podawany, bo opiera się na przybliżeniu normalnym $S$
([ADR-0049](../decisions/0049-exact-small-sample-p-values-and-intervals-of-independent-values.md)).

<!-- spec:sen_interval -->

<a id="spec-sen_interval"></a>

> **Przedział ufności nachylenia Sena według Gilberta** · Statystyk, specyfikacja [`sen_interval`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#sen_interval) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> C = z_{1-\alpha/2}\sqrt{\operatorname{Var}(S)},\quad M_1 = \frac{N' - C}{2},\quad M_2 = \frac{N' + C}{2},\quad b_L = Q_{(M_1)},\quad b_U = Q_{(M_2+1)}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x_i$ | `values` (ciąg) | Szereg, po jednej wartości na każdą chwilę z `times`, w dowolnej jednostce | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 4) |
> | $t_i$ | `times` (ciąg) | Czas każdej kolejnej wartości: jej rok albo krok 0, 1, 2 … szeregu; kilka wartości może mieć ten sam czas. Nachylenie jest wyrażone na jednostkę tych czasów | a | (−∞; ∞) | nie podano w źródłach | [1965; 2005] (źr. 5) |
> | $\operatorname{Var}(S)$ | `var_s` | Wariancja statystyki S Kendalla, na której opiera się przedział: wariancja z testu Manna–Kendalla tych wartości, z poprawką na wiązania (wzór 16.3 Gilberta albo wzór 16.5 przy kilku wartościach z jednego czasu) | – | [0; ∞) | nie podano w źródłach | [3139; 7921] (źr. 6) |
> | $\alpha$ | `alpha` | Poziom istotności: przedział ufności obejmuje 1 - alpha | – | (0; 1) | nie podano w źródłach | [0,05; 0,05] (źr. 7) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $b_L$ | `lower` | Dolna granica przedziału nachylenia | m³/s/a | (−∞; ∞) |
> | $b_U$ | `upper` | Górna granica przedziału nachylenia | m³/s/a | (−∞; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | jeden czas na każdą wartość | `same_length` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | t[i+1] >= t[i]: wartości uporządkowane w czasie, dopuszczalne kilka wartości z jednego czasu | `times_in_order` | odmowa obliczeń: wartości niemożliwe fizycznie | (źr. 1) |
> | t[-1] > t[0]: nachylenie wymaga dwóch wartości o różnych czasach | `two_times` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | 2 (max x - min x) / (najmniejszy krok t) oraz prosta (max x - min x) / (najmniejszy krok t) max\|t\| + max\|x\| są skończone w float64: tak samo każde nachylenie, różnica dwóch nachyleń i wyraz wolny | `slopes_in_float64` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
> | 1 <= M1 oraz M2 + 1 <= N': obie rangi leżą wśród N' uporządkowanych nachyleń (C <= N' - 2) | `ranks_within_slopes` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Konwencje**
>
> - liniowa interpolacja między rangami według Gilberta (jego przykład 16.5 i podprogram CONINT, załącznik B); pakiet R trend zaokrągla rangi (round(), połówki do parzystej), a Helsel i in. (2020, wzory 10.6–10.7) przyjmują rangi całkowite, co przesuwa granice nawet o 5 % wartości granicy przy n <= 34 (zamrożona wyrocznia testowa, ADR-0063)
> - Var(S) testu tych samych wartości, podawana przez wywołującego; Gilbert w ćwiczeniu 16.3 celowo buduje ją bez poprawki na wiązania
> - z(1 - alpha/2) standardowego rozkładu normalnego (`norm.ppf` z scipy); dla alpha, przy którym 1 - alpha/2 zaokrągla się do 1, przedział nie istnieje
> - `series trend` podaje przedział od dziesięciu wartości (Gilbert 1987, s. 218: przedział opiera się na przybliżeniu normalnym S), poniżej — null
> - co najwyżej 5 000 wartości, jak nachylenie Sena
>
> **Założenia**
>
> - S ma w przybliżeniu rozkład normalny przy braku trendu, od około dziesięciu wartości, chyba że jest wiele wiązań (Gilbert 1987, s. 218)
>
> **Zgodność z obserwacjami według źródeł:** brak: nieparametryczny przedział ufności nachylenia (Gilbert 1987, § 16.5); jego źródła nie porównują go z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Gilbert, R.O. (1987). Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, New York, section 16.5, steps 1 to 4, p. 218: C = Z(1 - alpha/2) [Var(S)]^(1/2), M1 = (N' - C)/2, M2 = (N' + C)/2, the limits the M1-th and the (M2 + 1)-th of the ordered slopes, 'for n as small as 10 unless there are many ties'; Example 16.5, p. 219, interpolates between ranks, as subroutine CONINT, appendix B, p. 289 <https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf>
> 2. Helsel, D.R., Hirsch, R.M., Ryberg, K.R., Archfield, S.A., Gilroy, E.J. (2020). Statistical Methods in Water Resources. U.S. Geological Survey Techniques and Methods 4-A3, section 10.1.1, eqs. 10.1 to 10.3, pp. 266-268: the Theil-Sen slope, the median of all pairwise slopes, and the intercept b0 = y_med - b1 x_med (Conover 1999) <https://pubs.usgs.gov/tm/04/a03/tm4a3.pdf>
> 3. Sen, P.K. (1968). Estimates of the regression coefficient based on Kendall's tau. Journal of the American Statistical Association 63, 1379-1389 — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1 (pp. 11-12), 1.2 (pp. 13-14), 3.10 (p. 48) and 3.13 (pp. 55-56): the Mann-Kendall test of the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: annual maxima of 0.81 to 111 m3/s <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
> 5. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1 (pp. 11-12), 1.2 (pp. 13-14), 3.10 (p. 48) and 3.13 (pp. 55-56): the Mann-Kendall test of the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: the years 1965 to 2005 <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
> 6. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1 (pp. 11-12), 1.2 (pp. 13-14), 3.10 (p. 48) and 3.13 (pp. 55-56): the Mann-Kendall test of the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: n = 30 to 41 with ties, Var(S) 3,139.7 to 7,920.7 <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
> 7. Obserwator 3.1.0.dev0, analysis registry (src/obserwator/store/analysis_registry.py), the stored analyses mann_kendall.* of series trend; KZGW (2017), p. 11, options alpha = 0.05; the significance level 0.05 of KZGW's test
>
> Funkcja `statystyk.stationarity.sen_interval`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:sen_interval -->

**Jak czytać.** Nachylenie ma jednostkę szeregu na rok (z latami) albo na krok szeregu (bez lat). Przedział
obejmujący zero odpowiada zwykle brakowi istotnego trendu przy tym samym $\alpha$. Prostą Sena stosuj tylko w zakresie
lat danych: wyraz wolny to wartość prostej w roku zerowym naszej ery, sama w sobie bez znaczenia.

W wyniku są to pola `sen_slope`, `sen_slope_lower`, `sen_slope_upper` i `sen_intercept`. Szereg o wyraźnym
trendzie nie nadaje się do analizy częstości bez wyjaśnienia przyczyny zmiany.

## 10.4. Testy jednorodności

### Podział szeregu

Testy dwóch prób porównują dwie części szeregu: wartości sprzed i od wskazanego roku. Rok podziału powinien wynikać
ze znanego zdarzenia – oddania zbiornika do użytku, przeniesienia wodowskazu, regulacji koryta – ustalonego **przed**
obejrzeniem danych (Helsel i in. 2020, rozdz. 12.6.1). Bez takiego roku Statystyk dzieli szereg na połowy.

<!-- spec:homogeneity_split -->

<a id="spec-homogeneity_split"></a>

> **Podział szeregu na dwie części w testach jednorodności** · Statystyk, wzór grupy B [`homogeneity_split`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** pierwsza część to pierwsze n // 2 wartości albo wartości z lat przed `split_year`; druga część to pozostałe (źr. 1)
>
> **Konwencja:** `split_year` oraz `change_point_year` testu Pettitta wskazują rok pierwszej wartości drugiej części (ADR-0022)
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0022 (2026-11-06): homogeneity tests of annual maxima, decisions 2 and 5 <docs/decisions/0022-homogeneity-tests.md>
>
> Funkcja `statystyk.homogeneity.homogeneity_tests`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:homogeneity_split -->

**Polecenie.** Rok podziału podaje `--split-year`:

```bash
statystyk series homogeneity --input-file wartosci_roczne.csv --value-column Qmax --year-column year --split-year 1995
statystyk series homogeneity --half-year-file polrocza.csv
statystyk series homogeneity --input-file przeplywy_dobowe.csv --value-column Q --date-column date
```

Z szeregu dobowego Statystyk sam wybiera maksima roczne. Liczą się lata z wartością w co najmniej 300 dniach
(`--min-year-days`), nieucięte na końcach zapisu; regułę, jej uzasadnienie i pola, które mówią o latach z brakami i
pominiętych, opisuje rozdział 7 (p. 7.2). Kody braku danych są odrzucane tak samo jak tam.

Wynik opisuje też obie części: `before` (sprzed roku podziału) i `after` (od niego) podają lata pierwszej i ostatniej
wartości, liczbę wartości, średnią i medianę każdej z nich, by było widać, czym części się różnią.

<!-- spec:homogeneity_parts -->

<a id="spec-homogeneity_parts"></a>

> **Części szeregu w testach jednorodności** · Statystyk, wzór grupy B [`homogeneity_parts`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** każda część podziału, `before` (przed punktem podziału) i `after` (po nim), ma lata swojej pierwszej i ostatniej wartości, liczbę wartości n, ich średnią arytmetyczną i medianę (źr. 1)
>
> **Konwencja:** mediana parzystej liczby wartości to średnia dwóch środkowych (mediana numpy); bez lat pola lat mają wartość null
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0079 (2026-12-05): the parts of the homogeneity tests and the short months of a winter, decision 1 <docs/decisions/0079-the-parts-of-the-homogeneity-tests-and-the-short-months-of-a-winter.md>
>
> Funkcja `statystyk.homogeneity.homogeneity_tests`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:homogeneity_parts -->

**Nie wybieraj roku podziału z tych samych danych.** Analityk, który widzi „skok” w szeregu i dzieli szereg w tym
miejscu, zawsze dostanie zaniżone $p$, bo wybrał podział najbardziej różnicujący części (Helsel i in. 2020,
rozdz. 12.6.3): w szeregach symulowanych bez żadnej zmiany test Manna–Whitneya na poziomie 0,05 odrzuca wtedy
jednorodność w około 30 przypadkach na 100. To samo dotyczy roku wskazanego przez test Pettitta. Do szukania punktu
zmiany służy właśnie ten test, bo jego $p$ uwzględnia przeszukiwanie.

### Test Manna–Whitneya

**Idea.** Test Manna–Whitneya (*Mann–Whitney U test*, test sumy rang Wilcoxona) sprawdza, czy wartości jednej części
są na ogół większe od wartości drugiej (Mann i Whitney 1947; Helsel i in. 2020, rozdz. 5.1). Statystyka $U$ pierwszej
części to liczba par (wartość z pierwszej części, wartość z drugiej), w których pierwsza jest większa; para wartości
równych liczy się za pół. Przy jednorodności $U$ jest bliskie połowy liczby wszystkich par, a skrajnie małe albo duże
$U$ oznacza przesunięcie. Statystyk liczy test dwustronnie biblioteką SciPy (`mannwhitneyu`): rozkładem dokładnym dla
małych prób bez wartości równych (gdy choć jedna część ma najwyżej 8 wartości), w pozostałych przypadkach
przybliżeniem normalnym z poprawkami na wartości równe i ciągłość
([ADR-0022](../decisions/0022-homogeneity-tests.md)). Test nie ma własnej specyfikacji, bo jest obliczeniem
powierzonym bibliotece.

<!-- TODO spec: Mann–Whitney U of the two parts of a series and its two-sided p (SciPy mannwhitneyu, a delegated computation, CMP-1.2) -->

### Test Kołmogorowa–Smirnowa

**Idea.** Test Kołmogorowa–Smirnowa dla dwóch prób (*two-sample Kolmogorov–Smirnov test*) porównuje dystrybuanty
empiryczne obu części: statystyka $D$ to największa odległość między nimi. Reaguje na każdą różnicę rozkładów –
położenia, rozrzutu i kształtu – ale samo przesunięcie wykrywa zwykle słabiej niż test Manna–Whitneya. Maksima roczne
podawane z dokładnością trzech cyfr znaczących często się powtarzają, a dokładny rozkład $D$ z biblioteki SciPy
zakłada brak wartości równych i wtedy zawyża $p$. Dlatego dla prób z wartościami równymi i niezbyt dużych Statystyk
liczy $p$ dokładnie, przeliczając wszystkie podziały połączonych wartości (Schröer i Trenkler 1995, jak funkcja
`ks.test` w R; [ADR-0049](../decisions/0049-exact-small-sample-p-values-and-intervals-of-independent-values.md)).
Różnica bywa mała, ale może odwrócić decyzję, gdy $p$ leży blisko $\alpha$. Duże próby z wartościami równymi (iloczyn
liczebności części od 10 000) liczy SciPy, więc ich $p$ jest przybliżone.

<!-- spec:ks_exact -->

<a id="spec-ks_exact"></a>

> **Dokładna dwustronna wartość p statystyki D dwupróbkowego testu Kołmogorowa–Smirnowa z uwzględnieniem wiązań** · Statystyk, specyfikacja [`ks_exact`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#ks_exact) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> D = \max_x |F_1(x) - F_2(x)|,\quad p = 1 - \frac{\#\{\text{ścieżek z } |i n - j m| < m n D \text{ na końcach grup wartości równych}\}}{\binom{m + n}{m}}
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x$ | `first` (ciąg) | Pierwsza próba, np. wartości przed podziałem | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 3) |
> | $y$ | `second` (ciąg) | Druga próba, w jednostce pierwszej | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 3) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $D$ | `d` | Największa odległość między dystrybuantami prób | – | [0; 1] |
> | $p$ | `p_value` | Dokładna dwustronna wartość p hipotezy, że obie próby pochodzą z jednego rozkładu | – | (0; 1] |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | m n < 10000, granica testu dokładnego w R: ścieżki są liczone na siatce m n punktów | `exact_size` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Stałe**
>
> | Symbol | Stała | Znaczenie | Wartość | Jednostka | Źródło |
> |---|---|---|---|---|---|
> | $m n$ | `exact_product` | Graniczny iloczyn liczebności prób dla testu dokładnego | 10 000 | – | (źr. 1) |
>
> **Konwencje**
>
> - dwustronna; D wyznacza się tylko tam, gdzie kończy się grupa równych wartości, bo tam dystrybuanty empiryczne mają skoki
> - `homogeneity_tests` stosuje ją dla prób z wartościami wiązanymi i m n < 10000; bez wiązań oraz powyżej tej granicy — `ks_2samp` z scipy, dokładny dla rozkładu ciągłego (zachowawczy przy wiązaniach: Helsel i in. 2020, przykład 5.1: 0,0524 wobec 0,0478)
> - próby w dowolnej jednostce: D i p są bezwymiarowe
>
> **Założenia**
>
> - wartości niezależne; przy jednorodności każdy podział połączonych wartości jest jednakowo prawdopodobny
>
> **Zgodność z obserwacjami według źródeł:** brak: dokładny rozkład statystyki testowej przy hipotezie zerowej; jego źródła nie porównują go z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. R Core Team. R: A Language and Environment for Statistical Computing, version 4.4.3, package stats, function ks.test, help page ks.test, Details: in the two-sample case an exact p-value is computed if the product of the sample sizes is less than 10000, with or without ties (the algorithm of Schröer and Trenkler 1995); Examples: with ties, D = 3/7, p = 8/33 <https://stat.ethz.ch/R-manual/R-devel/library/stats/html/ks.test.html>
> 2. Schröer, G., Trenkler, D. (1995). Exact and randomization distributions of Kolmogorov-Smirnov tests two or three samples. Computational Statistics & Data Analysis 20(2), 185-202 — *źródło niedostępne publicznie (dostarczone przez autora)*
> 3. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1, 1.2, 3.10 and 3.13 (pp. 11-56): the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: annual maxima of 0.81 to 111 m3/s <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
>
> Funkcja `statystyk.homogeneity.ks_exact`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:ks_exact -->

### Test Pettitta

**Idea.** Test Pettitta (*Pettitt's change-point test*) nie wymaga roku podziału: dla każdego możliwego podziału
porównuje wartości przed nim i po nim, a punkt zmiany wskazuje tam, gdzie różnica jest największa (Pettitt 1979;
Helsel i in. 2020, rozdz. 12.6.3). Jego $p$ jest przybliżone i zachowawcze – dla krótkich szeregów zawyżone – ale
uwzględnia to, że punkt zmiany wybrano z danych.

<!-- spec:pettitt -->

<a id="spec-pettitt"></a>

> **Test punktu zmiany Pettitta: K, punkt zmiany i przybliżone p** · Statystyk, specyfikacja [`pettitt`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#pettitt) · wersja wzoru 1 · status: **sprawdzony na przypadkach referencyjnych** (`referenced`)
>
> $$
> U_t = 2\sum_{i \le t} r_i - t(n + 1),\quad K = \max_{1 \le t < n} |U_t|,\quad p = \min\left(1,\ 2 e^{-6K^2/(n^3 + n^2)}\right)
> $$
>
> **Dane wejściowe**
>
> | Symbol | Argument | Znaczenie | Jednostka | Zakres fizyczny | Zakres stosowalności | Zakres typowy |
> |---|---|---|---|---|---|---|
> | $x_i$ | `values` (ciąg) | Szereg uporządkowany w czasie, np. maksima roczne, w dowolnej jednostce | m³/s | (−∞; ∞) | nie podano w źródłach | [0,81; 111] (źr. 4) |
>
> **Wyniki**
>
> | Symbol | Wynik | Znaczenie | Jednostka | Zakres fizyczny |
> |---|---|---|---|---|
> | $K$ | `k` (liczba całkowita) | Statystyka Pettitta, największe \|U_t\| | – | [0; ∞) |
> | $p$ | `p_value` | Przybliżona dwustronna wartość p hipotezy braku zmiany; wartość mniejszą od najmniejszej dodatniej liczby zmiennoprzecinkowej zastępuje się tą liczbą | – | (0; 1] |
> | $t$ | `change_point_index` (liczba całkowita) | Podział t, przy którym występuje K: liczba wartości przed zmianą | – | [1; ∞) |
>
> **Warunki**
>
> | Warunek | Nazwa | Gdy nie jest spełniony | Źródło |
> |---|---|---|---|
> | n >= 2: podział t z zakresu 1 … n - 1 | `enough_values` | odmowa obliczeń: wzór jest nieokreślony | (źr. 2) |
> | min(x) < max(x): równe wartości dają U_t = 0 dla każdego t, bez punktu zmiany | `values_not_all_equal` | odmowa obliczeń: wzór jest nieokreślony | (źr. 1) |
>
> **Konwencje**
>
> - rangi środkowe wartości wiązanych (`rankdata` z scipy, `rank` w R)
> - K po t = 1 … n - 1 (pakiet R trend uwzględnia także t = n, gdzie U_n = 0); punktem zmiany jest pierwsze t, przy którym występuje K (pakiet R trend zwraca wszystkie takie t), czyli liczba wartości przed zmianą, która w `homogeneity_tests` wskazuje rok pierwszej wartości po zmianie
> - p to przybliżenie Pettitta 2 exp(-6 K^2 / (n^3 + n^2)), ograniczone do 1, dobre dla p <= 0,5 (pakiet R trend); dla krótkich szeregów jest zachowawcze: dziesięć rosnących wartości daje 0,066, podczas gdy dokładne p permutacyjne wynosi 2 / C(10, 5) = 0,0079
> - wartość p mniejszą od najmniejszej dodatniej liczby zmiennoprzecinkowej zastępuje się tą liczbą, końcem fizycznego przedziału (0, 1]
>
> **Założenia**
>
> - wartości niezależne, z co najwyżej jedną zmianą położenia rozkładu
>
> **Zgodność z obserwacjami według źródeł:** brak: test hipotezy o braku zmiany; jego źródła nie porównują go z obserwacjami
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Pohlert, T. trend: Non-Parametric Trend Tests and Change-Point Detection, R package version 1.1.10, CRAN, R/pettitt.test.R and its help page: U_k = 2 sum_{i<=k} r_i - k (n + 1) of the ranks, U* = max \|U_k\|, the change point where \|U_k\| is largest, p = min(1, 2 exp(-6 U*^2 / (n^3 + n^2))), 'good for p <= 0.5' (after Verstraeten et al. 2006) <https://cran.r-project.org/package=trend>
> 2. Hussain, M.M. pyHomogeneity: a Python package for homogeneity tests of time series data, version 1.1, GitHub mmhs013/pyHomogeneity, pyhomogeneity.py, __pettitt and pettitt_test: U = 2 cumsum(r) - k (n + 1) over k = 1 … n - 1, the first k of max \|U\|, p = 2 exp(-6 U^2 / (n^3 + n^2)) <https://github.com/mmhs013/pyHomogeneity>
> 3. Pettitt, A.N. (1979). A non-parametric approach to the change-point problem. Journal of the Royal Statistical Society, Series C (Applied Statistics) 28(2), 126-135 — *źródło niedostępne publicznie (dostarczone przez autora)*
> 4. KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona), examples 1.1, 1.2, 3.3 and 3.4, tables 1.1, 1.2, 3.10 and 3.13 (pp. 11-56): the annual maxima of the Bóbr at Bukówka, the Czarna at Polana, the Rypienica at Rypin and the Świślina at Rzepin: annual maxima of 0.81 to 111 m3/s <https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf>
>
> Funkcja `statystyk.homogeneity.pettitt`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:pettitt -->

W krótkim szeregu test Pettitta nie może niczego odrzucić, choćby zmiana była wyraźna. Mówi o tym uwaga
`pettitt_cannot_reject`:

<!-- spec:pettitt_smallest_p_value -->

<a id="spec-pettitt_smallest_p_value"></a>

> **Najmniejsza możliwa wartość p testu Pettitta** · Statystyk, wzór grupy B [`pettitt_smallest_p_value`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** wartość p ze specyfikacji `pettitt` dla największego K, jakie może dać n wartości, czyli dla części całkowitej n^2 / 4: wszystkie wartości pierwszej połowy są mniejsze od wartości drugiej (źr. 1)
>
> **Konwencja:** test Pettitta odrzuca hipotezę na poziomie alpha tylko wtedy, gdy ta wartość p jest mniejsza od alpha: od 11 wartości na poziomie 0,05 i od 16 na poziomie 0,01; wartości równe zmniejszają największe K, czego się nie uwzględnia
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Pohlert, T. trend: Non-Parametric Trend Tests and Change-Point Detection, R package version 1.1.10, CRAN, R/pettitt.test.R and its help page: U_k = 2 sum_{i<=k} r_i - k (n + 1) of the ranks, U* = max \|U_k\|, the change point where \|U_k\| is largest, p = min(1, 2 exp(-6 U*^2 / (n^3 + n^2))), 'good for p <= 0.5' (after Verstraeten et al. 2006) <https://cran.r-project.org/package=trend>
>
> Funkcja `statystyk.homogeneity.smallest_pettitt_p_value`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:pettitt_smallest_p_value -->

**Jak Statystyk nazywa punkt zmiany.** `change_point_index` to liczba wartości przed zmianą, a `change_point_year` –
rok pierwszej wartości po zmianie. Nie podawaj tego roku jako `--split-year`: $p$ testów Manna–Whitneya i
Kołmogorowa–Smirnowa byłoby zaniżone (wyżej).

<!-- spec:homogeneity_decision -->

<a id="spec-homogeneity_decision"></a>

> **Decyzja o jednorodności szeregu** · Statystyk, wzór grupy B [`homogeneity_decision`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md#tier-b) (Tier B, CMP-2.2)
>
> **Definicja:** test uznaje szereg za jednorodny, gdy jego wartość p wynosi co najmniej alpha; U Manna–Whitneya to `mannwhitneyu` z scipy, wartość p Kołmogorowa–Smirnowa — `ks_2samp` z scipy bez wiązań lub przy m n >= 10000, w przeciwnym razie specyfikacja `ks_exact` (źr. 1)
>
> **Konwencja:** testy dwustronne na poziomie alpha podanym przez wywołującego
>
> **Źródła** (opisy w brzmieniu specyfikacji)
>
> 1. Hydrolog, ADR-0022 (2026-11-06): homogeneity tests of annual maxima, decision 6 <docs/decisions/0022-homogeneity-tests.md>
>
> Funkcja `statystyk.homogeneity.homogeneity_tests`. Ramka wygenerowana ze specyfikacji przez `scripts/generate_handbook.py`; nie edytuj jej ręcznie.

<!-- /spec:homogeneity_decision -->

**Zakres stosowania.** Wartości niezależne; test Pettitta zakłada co najwyżej jedną zmianę położenia. Testy nie
odróżniają skoku od trendu: szereg z trendem ma różne połowy i wyraźny „punkt zmiany” blisko środka, który nie jest
żadnym zdarzeniem. Krótki szereg rzadko daje odrzucenie: przy podziale na połowy testy Manna–Whitneya i
Kołmogorowa–Smirnowa mogą odrzucić jednorodność na poziomie 0,05 dopiero od 8 wartości, a test Pettitta od 11
([ADR-0022](../decisions/0022-homogeneity-tests.md)). Gdy choć jeden test odrzuca jednorodność, wynik ma uwagę
`homogeneity_rejected`. Sygnalizuje ona wynik testu; ocena, czy podział był uprawniony, należy do użytkownika.

**Typowe błędy.** Uznanie „jednorodny” za dowód braku zmiany. Rok podziału wybrany z wykresu albo z wyniku testu
Pettitta na tych samych danych. Przypisanie zmiany przyczynie bez sprawdzenia historii zlewni i wodowskazu. Pominięcie
tego, że szereg niekompletny (np. bez roku największej powodzi) może być „jednorodny”, a mimo to nieprzydatny do
analizy częstości: w Kłodzku na Nysie Kłodzkiej w publicznych danych IMGW-PIB brakuje roku 1997 z powodzią lipcową.

## 10.5. Lista kontrolna

1. Co jest hipotezą zerową, jakie $\alpha$ i ile wartości? Czy wartości są roczne i niezależne (uwaga
   `serial_correlation`)?
2. Podaj $p$, a nie tylko decyzję, i wielkość zmiany (nachylenie Sena z przedziałem).
3. Brak odrzucenia nie dowodzi braku zmiany: krótki szereg ma małą moc.
4. Odrzucenie nie wskazuje przyczyny. Sprawdź historię zlewni i wodowskazu, zmianę krzywej natężenia przepływu
   (p. 9.7) i braki danych.
5. Trend czy skok? Testy reagują na oba; obejrzyj wykres szeregu.
6. Rok podziału ustal przed testem, na podstawie znanego zdarzenia, a nie z tych samych danych.
7. Wiele stacji i wiele testów to także przypadkowe odrzucenia.
8. Zaokrąglij szereg do dokładności danych, zanim policzysz wartości równe.
9. Z ilu lat i z jakimi brakami pochodzą wartości (`years_with_missing_days`, `incomplete_years`)?

## Źródła

Źródła oznaczone „niedostępne” nie są w otwartym dostępie; ich treść znamy z cytowań w źródłach otwartych.

- Conover W.J. (1980) Practical Nonparametric Statistics, wyd. 2. Wiley, Nowy Jork. Niedostępne.
- Gilbert R.O. (1987) Statistical Methods for Environmental Pollution Monitoring. Van Nostrand Reinhold, Nowy Jork,
  rozdz. 16. https://digital.library.unt.edu/ark:/67531/metadc1197046/m2/1/high_res_d/7037501.pdf
- Hamed K.H., Rao A.R. (1998) A modified Mann-Kendall trend test for autocorrelated data. Journal of Hydrology 204,
  182–196. Niedostępne.
- Helsel D.R., Hirsch R.M., Ryberg K.R., Archfield S.A., Gilroy E.J. (2020) Statistical Methods in Water Resources.
  U.S. Geological Survey Techniques and Methods 4-A3. https://pubs.usgs.gov/tm/04/a03/tm4a3.pdf
- Hirsch R.M., Slack J.R., Smith R.A. (1982) Techniques of trend analysis for monthly water quality data. Water
  Resources Research 18(1), 107–121; wersja otwarta: USGS Open-File Report 81-488 (1981).
  https://pubs.usgs.gov/of/1981/0488/report.pdf
- Kendall M.G. (1975) Rank Correlation Methods, wyd. 4. Griffin, Londyn. Niedostępne.
- KZGW (2017) Aktualizacja metodyki obliczania przepływów i opadów maksymalnych o określonym prawdopodobieństwie
  przewyższenia dla zlewni kontrolowanych i niekontrolowanych, załącznik 2 do OPZ (wersja ujednolicona).
  https://kzgw.gov.pl/files/zam-pub/20170402-przeglad-i-aktualizacja-map/zal-2-do-OPZ-ujednolicony-1.pdf
- Mann H.B. (1945) Nonparametric tests against trend. Econometrica 13, 245–259. Niedostępne.
- Mann H.B., Whitney D.R. (1947) On a test of whether one of two random variables is stochastically larger than the
  other. Annals of Mathematical Statistics 18, 50–60. Nie otwierano; cytowane za Helsel i in. (2020).
- Pettitt A.N. (1979) A non-parametric approach to the change-point problem. Journal of the Royal Statistical Society,
  Series C (Applied Statistics) 28(2), 126–135. Niedostępne.
- Pohlert T. trend: Non-Parametric Trend Tests and Change-Point Detection, pakiet R 1.1.10.
  https://cran.r-project.org/package=trend
- R Core Team: R 4.4.3, pakiet stats, funkcja `ks.test`.
  https://stat.ethz.ch/R-manual/R-devel/library/stats/html/ks.test.html
- Schröer G., Trenkler D. (1995) Exact and randomization distributions of Kolmogorov-Smirnov tests two or three
  samples. Computational Statistics & Data Analysis 20(2), 185–202. Niedostępne.
- Sen P.K. (1968) Estimates of the regression coefficient based on Kendall's tau. Journal of the American Statistical
  Association 63, 1379–1389. Niedostępne.
- Statystyk, decyzje architektoniczne z Hydrologa, z którego te testy pochodzą:
  [ADR-0022](../decisions/0022-homogeneity-tests.md) (testy jednorodności),
  [ADR-0033](../decisions/0033-review-of-the-station-analyses.md) (wartości równe w teście Manna–Kendalla),
  [ADR-0049](../decisions/0049-exact-small-sample-p-values-and-intervals-of-independent-values.md) (dokładne $p$
  małych prób), [ADR-0063](../decisions/0063-the-station-statistics-by-specs.md) (statystyki stacji według
  specyfikacji), [ADR-0079](../decisions/0079-the-parts-of-the-homogeneity-tests-and-the-short-months-of-a-winter.md)
  (opis części szeregu), katalog `docs/decisions/`; uwagi o założeniach testów:
  [ADR-003 Statystyka](https://github.com/Daldek/Statystyk/blob/main/docs/decisions/003-calms-in-the-mean-vector-and-notices-of-a-tests-assumptions.md).
- Yue S., Pilon P., Phinney B., Cavadias G. (2002) The influence of autocorrelation on the ability to detect trend in
  hydrological series. Hydrological Processes 16, 1807–1829. https://doi.org/10.1002/hyp.1095
- Yue S., Wang C. (2004) The Mann-Kendall test modified by effective sample size to detect trend in serially
  correlated hydrological series. Water Resources Management 18, 201–218. Niedostępne.
