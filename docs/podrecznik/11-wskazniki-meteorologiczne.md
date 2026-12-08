# 11. Wskaźniki meteorologiczne stacji

Od wersji 0.14.0 wskaźniki meteorologiczne stacji liczy [Meteorolog](https://github.com/Daldek/Meteorolog), narzędzie
rodziny Nogat do statystyk klimatycznych, poleceniami grupy `climate`: `meteorolog climate precipitation` (sumy, normy,
maksima, dni z opadem, natężenie, opady bardzo duże, sezonowość), `meteorolog climate spells` (ciągi dni suchych i
mokrych), `meteorolog climate spi` (standaryzowany wskaźnik opadu, opad względny i klasy Kaczorowskiej),
`meteorolog climate temperature` (średnie, normy, dni charakterystyczne, stopniodni, amplituda dobowa),
`meteorolog climate snow` (pokrywa śnieżna) i `meteorolog climate hydrothermal` (współczynnik hydrotermiczny
Sielianinowa). Wzory tych wskaźników, ich stałe, zakresy i źródła podaje katalog wzorów Meteorologa
([`docs/FORMULAS.md`](https://github.com/Daldek/Meteorolog/blob/main/docs/FORMULAS.md)); ramki tego podręcznika
powstają tylko ze specyfikacji wzorów Hydrologa.

Polecenia grupy `meteo` Hydrologa działają w wersjach 0.14.x jako przestarzałe nazwy poleceń Meteorologa: zwracają
ich wynik z ostrzeżeniem `deprecated` i znikną w wersji 0.15.0. Pełny tekst tego rozdziału, z przykładami dla stacji
Warszawa-Okęcie z lat 1991–2020, zawiera podręcznik Hydrologa 0.13.0:
[11-wskazniki-meteorologiczne.md](https://github.com/Daldek/Hydrolog/blob/v0.13.0/docs/podrecznik/11-wskazniki-meteorologiczne.md).

Wskaźnik sezonowości Walsha i Lawlera, który Hydrolog nadal stosuje do miesięcznych objętości odpływu, omawia
rozdział 9 (p. 9.4).
