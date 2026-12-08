# 10. Jednorodność i trend

Od wersji 0.14.0 testy jednorodności i trendu szeregów wartości rocznych liczy
[Statystyk](https://github.com/Daldek/Statystyk), narzędzie rodziny Nogat do statystyk szeregów
czasowych: `statystyk series trend` (test Manna–Kendalla z poprawką wariancji na wartości wiązane,
nachylenie Sena i jego przedział ufności według Gilberta) i `statystyk series homogeneity` (podział
szeregu, testy dwóch prób Manna–Whitneya i Kołmogorowa–Smirnowa z dokładnym $p$ oraz test Pettitta
punktu zmiany). Wzory tych testów, ich stałe, zakresy i źródła podaje katalog wzorów Statystyka
([`docs/FORMULAS.md`](https://github.com/Daldek/Statystyk/blob/main/docs/FORMULAS.md)); ramki tego
podręcznika powstają tylko ze specyfikacji wzorów Hydrologa.

Polecenia `hydrolog stats mann-kendall` i `hydrolog stats homogeneity` działają w wersjach 0.14.x jako
przestarzałe nazwy poleceń `statystyk series trend` i `statystyk series homogeneity`: zwracają ich wynik
z ostrzeżeniem `deprecated` i znikną w wersji 0.15.0. Pełny tekst tego rozdziału, z opisem, jak czytać
wynik testu statystycznego, listą kontrolną i przykładami dla stacji Warszawa-Okęcie, Bobru w Bukówce
i Nysy Kłodzkiej w Kłodzku, zawiera podręcznik Hydrologa 0.13.0:
[10-jednorodnosc-i-trend.md](https://github.com/Daldek/Hydrolog/blob/v0.13.0/docs/podrecznik/10-jednorodnosc-i-trend.md).

Testy te sprawdzają założenie analizy częstości przepływów maksymalnych (rozdział 7) i minimów rocznych
(rozdział 8, p. 8.4), że wartości roczne pochodzą z jednego, niezmiennego rozkładu, a także zmiany reżimu
odpływu (rozdział 9).
