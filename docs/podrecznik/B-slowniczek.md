# B. Słowniczek polsko-angielski

Słowniczek zbiera terminy, którym podręcznik podaje odpowiednik angielski: w rozdziałach 1–8 i 12 w
postaci „(ang. *…*)”, w rozdziale 9 i w dodatku D samym terminem angielskim w nawiasie, w dodatku A
w wykazie skrótów (A.3). Terminy polskie są w porządku alfabetycznym (ą po a, ć po c, ł po l, ś po s,
ź i ż po z), a kolumna „Rozdział” odsyła do rozdziałów albo dodatków, które termin wprowadzają;
termin wprowadzony w kilku rozdziałach ma kilka odsyłaczy.

- Ten sam termin angielski bywa odpowiednikiem kilku polskich: *attenuation* to w rozdziale 5
  wytłumienie, a w rozdziale 6 spłaszczenie fali; *runoff coefficient* to w rozdziale 3
  współczynnik odpływu zdarzenia, a w rozdziale 4 współczynnik spływu C metody wymiernej.
- Wiersze z odsyłaczem do dodatku A podają terminy z wykazu skrótów, których rozdziały nie
  tłumaczą w tej postaci (rozkład GEV występuje w rozdziałach 7 i 8, wskaźnik SPI w rozdziale 11).
- Kilka terminów z tytułów podrozdziałów, którym tekst rozdziału nie podaje odpowiednika, ma go w
  specyfikacji wzoru: polski tytuł wzoru w pliku [`_specs_pl.toml`](_specs_pl.toml), angielski w
  specyfikacji. Taki wiersz podaje nazwę specyfikacji.

Rozwinięcia skrótów (AMC, HSG, NRCS, PMAXTP…) podaje dodatek A, A.3.

| Termin polski | Termin angielski | Rozdział |
|---|---|---|
| analiza częstości wezbrań | *flood frequency analysis* | [7](07-przeplywy-maksymalne.md) |
| bezwymiarowy hydrogram jednostkowy SCS | *SCS dimensionless unit hydrograph* | [5](05-hydrogram-jednostkowy.md) |
| całka hipsometryczna | *hypsometric integral* | [1](01-zlewnia.md) |
| chwilowy hydrogram jednostkowy | *instantaneous unit hydrograph* (IUH) | [5](05-hydrogram-jednostkowy.md) |
| cofka | *backwater* | [6](06-transformacja-fali.md) |
| czas do kulminacji | *time to peak* | [5](05-hydrogram-jednostkowy.md) |
| czas koncentracji | *time of concentration* | [4](04-czas-koncentracji.md) |
| czas opóźnienia | *lag time* | [4](04-czas-koncentracji.md), [5](05-hydrogram-jednostkowy.md) |
| czas opóźnienia zlewni (Snydera) | *basin lag* | [5](05-hydrogram-jednostkowy.md) |
| czas połowicznego spadku przepływu | *half-life* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| czas przepływu (czas dobiegu) | *travel time* | [4](04-czas-koncentracji.md) |
| czas spływu do wpustu | *inlet time* | [4](04-czas-koncentracji.md) |
| czas trwania opadu jednostkowego | *unit duration* | [5](05-hydrogram-jednostkowy.md) |
| deficyt (niedobór) odpływu | *deficit volume* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| deniwelacja | *relief* | [1](01-zlewnia.md) |
| deszcz modelowy Eulera typu II | *Euler type II design storm* (specyfikacja `euler_ii_hyetograph`) | [2](02-opad.md) |
| długość zlewni | *basin length* | [1](01-zlewnia.md) |
| dyfuzja numeryczna | *numerical diffusion* | [6](06-transformacja-fali.md) |
| dział wodny | *divide* | [1](01-zlewnia.md) |
| faza ostańcowa | *monadnock phase* | [1](01-zlewnia.md) |
| gęstość sieci rzecznej | *drainage density* | [1](01-zlewnia.md) |
| głębokość normalna | *normal depth* | [6](06-transformacja-fali.md) |
| grupa hydrologiczna gleby (HSG) | *hydrologic soil group* | [3](03-opad-efektywny.md) |
| harmoniki | *harmonics* | [9](09-rezim-i-zmiennosc.md) |
| hietogram | *hyetograph* | [2](02-opad.md) |
| hietogram projektowy | *design hyetograph* (specyfikacja `block_hyetograph`) | [2](02-opad.md) |
| hydrogram jednostkowy | *unit hydrograph* (UH) | [5](05-hydrogram-jednostkowy.md) |
| izochrony | *isochrones* | [5](05-hydrogram-jednostkowy.md) |
| izohiety | *isohyets* | [2](02-opad.md) |
| kaskada zbiorników liniowych | *cascade of linear reservoirs* (specyfikacja `linear_reservoir_cascade`) | [6](06-transformacja-fali.md) |
| kompleks glebowo-roślinny | *hydrologic soil-cover complex* | [3](03-opad-efektywny.md) |
| kroki drogi | *distance steps* | [6](06-transformacja-fali.md) |
| krytyczny czas trwania deszczu | *critical storm duration* | [4](04-czas-koncentracji.md) |
| krzywa czas–powierzchnia | *time–area curve* | [5](05-hydrogram-jednostkowy.md) |
| krzywa główna recesji | *master recession curve* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| krzywa hipsograficzna (hipsometryczna) | *hypsometric curve* | [1](01-zlewnia.md) |
| krzywa natężenia przepływu (krzywa przepływu, krzywa konsumcyjna) | *rating curve*, *stage–discharge relation* | [9](09-rezim-i-zmiennosc.md) |
| krzywa S | *S-curve*, *S-hydrograph* | [5](05-hydrogram-jednostkowy.md) |
| krzywa sum czasów trwania przepływów wraz z wyższymi | *flow duration curve* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| krzywa sumowa (objętość skumulowana) | *cumulative volume* | [9](09-rezim-i-zmiennosc.md) |
| krzywa wysokość–czas trwania (DDF) | *depth–duration–frequency* | [2](02-opad.md) |
| liczba CN (numer krzywej odpływu) | *runoff curve number* | [3](03-opad-efektywny.md) |
| liczba Couranta | *Courant number* | [6](06-transformacja-fali.md) |
| łączenie zdarzeń (niżówek) | *pooling* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| magnituda Shreve'a | *magnitude* | [1](01-zlewnia.md) |
| metoda maksimów rocznych (AMP) | *annual maximum precipitation* | [2](02-opad.md) |
| metoda prędkości (NRCS) | *velocity method* | [4](04-czas-koncentracji.md) |
| metoda progowa | *threshold level method* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| metoda przewyższeń (POT) | *peaks over threshold* | [2](02-opad.md) |
| metoda Pulsa | *level pool routing*, *modified Puls* | [6](06-transformacja-fali.md) |
| metoda SCS-CN | *Soil Conservation Service Curve Number* | [3](03-opad-efektywny.md) |
| metody hydrologiczne (transformacji fali) | *hydrologic routing* | [6](06-transformacja-fali.md) |
| minimum roczne | *annual minimum* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| niżówka | *low-flow event*, *streamflow drought* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| objętość odpływu | *runoff volume* | [9](09-rezim-i-zmiennosc.md) |
| obwód zlewni | *perimeter* | [1](01-zlewnia.md) |
| odcinki (sieci rzecznej) | *links*, *segments* | [1](01-zlewnia.md) |
| odpływ bezpośredni | *direct runoff* | [3](03-opad-efektywny.md) |
| odwrotne odległości (IDW) | *inverse distance weighting* | [2](02-opad.md) |
| okres powtarzalności | *return period* | [2](02-opad.md) |
| opad efektywny | *effective rainfall*, *rainfall excess* | [3](03-opad-efektywny.md), [5](05-hydrogram-jednostkowy.md) |
| opad maksymalny prawdopodobny (PMP) | *probable maximum precipitation* | [2](02-opad.md) |
| opad obszarowy | *areal precipitation* (specyfikacja `areal_mean_precipitation`) | [2](02-opad.md) |
| opóźnienie (przesunięcie) fali | *translation* | [6](06-transformacja-fali.md) |
| pododcinki | *subreaches* | [6](06-transformacja-fali.md) |
| poprawka małych spadków | *low-slope adjustment* | [4](04-czas-koncentracji.md) |
| prawdopodobieństwo nieprzewyższenia | *non-exceedance* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| prawdopodobieństwo przewyższenia | *exceedance probability* | [2](02-opad.md) |
| prędkość fali | *celerity* | [6](06-transformacja-fali.md) |
| przekrój zamykający | *outlet* | [1](01-zlewnia.md), [4](04-czas-koncentracji.md) |
| przepływ korytem | *channel flow* | [4](04-czas-koncentracji.md) |
| przepływ kulminacyjny | *peak discharge* | [5](05-hydrogram-jednostkowy.md) |
| przepływ podstawowy | *baseflow* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| przepływ szybki | *quickflow* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| przepływ średni niski (SNQ) | *mean annual minimum flow* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| przepływy charakterystyczne | *characteristic discharges* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| przesunięcie w czasie | *lag* | [6](06-transformacja-fali.md) |
| przewodność hydrauliczna nasycona (współczynnik filtracji) | *saturated hydraulic conductivity* | [3](03-opad-efektywny.md) |
| punkt najdalszy hydraulicznie | *hydraulically most distant point* | [4](04-czas-koncentracji.md) |
| retencja | *storage* | [6](06-transformacja-fali.md) |
| retencja klinowa | *wedge storage* | [6](06-transformacja-fali.md) |
| retencja potencjalna | *potential maximum retention* | [3](03-opad-efektywny.md) |
| retencja pryzmowa | *prism storage* | [6](06-transformacja-fali.md) |
| retencja rzeczywista | *actual retention* | [3](03-opad-efektywny.md) |
| reżim rzeczny | *river regime* | [9](09-rezim-i-zmiennosc.md) |
| rok hydrologiczny | *hydrological year* | [9](09-rezim-i-zmiennosc.md) |
| rząd Strahlera | *stream order* | [1](01-zlewnia.md) |
| siatkowa liczba Reynoldsa | *grid Reynolds number* | [6](06-transformacja-fali.md) |
| spadek wyrównany | *equal-area slope* | [1](01-zlewnia.md), [5](05-hydrogram-jednostkowy.md) |
| splot dyskretny | *discrete convolution* | [5](05-hydrogram-jednostkowy.md) |
| spłaszczenie (tłumienie) fali | *attenuation* | [6](06-transformacja-fali.md) |
| spływ po stoku | *overland flow*, *sheet flow* | [4](04-czas-koncentracji.md) |
| stała recesji | *recession constant* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| stała retencji | *storage constant* | [5](05-hydrogram-jednostkowy.md), [6](06-transformacja-fali.md) |
| stan hydrologiczny (pokrycia terenu) | *hydrologic condition* | [3](03-opad-efektywny.md) |
| stan przepływu zerowego | *gauge height of zero flow* | [9](09-rezim-i-zmiennosc.md) |
| stan wody | *water level*, *stage* | [9](09-rezim-i-zmiennosc.md) |
| standaryzowany wskaźnik opadu (SPI) | *standardized precipitation index* | [A](A-oznaczenia.md) |
| statystyka kołowa | *circular statistics* | [9](09-rezim-i-zmiennosc.md) |
| straty początkowe | *initial abstraction* | [3](03-opad-efektywny.md) |
| sygnatura hydrologiczna | *hydrological signature* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| syntetyczny hydrogram jednostkowy | *synthetic unit hydrograph* | [5](05-hydrogram-jednostkowy.md) |
| szerokość zwierciadła | *top width* | [6](06-transformacja-fali.md) |
| średnia szerokość zlewni | *mean width* | [1](01-zlewnia.md) |
| transformacja fali wezbraniowej (trasowanie fali) | *flood routing* | [6](06-transformacja-fali.md) |
| translacja | *translation* | [5](05-hydrogram-jednostkowy.md), [6](06-transformacja-fali.md) |
| uogólniony rozkład wartości ekstremalnych (GEV) | *generalized extreme value* | [A](A-oznaczenia.md) |
| uziarnienie | *soil texture* | [3](03-opad-efektywny.md) |
| walidacja | *validation* | [D](D-weryfikacja.md) |
| warunki odpływu poprzedzające (ARC) | *antecedent runoff condition* | [3](03-opad-efektywny.md) |
| warunki wilgotnościowe poprzedzające (AMC) | *antecedent moisture condition* | [3](03-opad-efektywny.md) |
| ważony odpływ | *weighted runoff* | [3](03-opad-efektywny.md) |
| weryfikacja | *verification* | [D](D-weryfikacja.md) |
| węzły (sieci rzecznej) | *nodes* | [1](01-zlewnia.md) |
| wieloboki Thiessena (wieloboki równego opadu) | *Thiessen polygons* | [2](02-opad.md) |
| wskaźnik bifurkacji | *bifurcation ratio* | [1](01-zlewnia.md) |
| wskaźnik częstości cieków | *stream frequency* | [1](01-zlewnia.md) |
| wskaźnik długości cieków | *length ratio* | [1](01-zlewnia.md) |
| wskaźnik formy (Hortona) | *form factor* | [1](01-zlewnia.md) |
| wskaźnik kolistości (Millera) | *circularity ratio* | [1](01-zlewnia.md) |
| wskaźnik lemniskaty (Chorleya) | *lemniscate ratio* | [1](01-zlewnia.md) |
| wskaźnik Meltona | *Melton ruggedness ratio* | [1](01-zlewnia.md) |
| wskaźnik odpływu podziemnego (BFI) | *baseflow index* | [A](A-oznaczenia.md) |
| wskaźnik Pike'a i Wilsona | *elevation-relief ratio* | [1](01-zlewnia.md) |
| wskaźnik przepływu podstawowego (BFI) | *baseflow index* | [8](08-przeplywy-charakterystyczne-nizowki.md) |
| wskaźnik rzeźby (Schumma) | *relief ratio* | [1](01-zlewnia.md) |
| wskaźnik sezonowości (SI) | *seasonality index* | [9](09-rezim-i-zmiennosc.md) |
| wskaźnik wydłużenia (Schumma) | *elongation ratio* | [1](01-zlewnia.md) |
| wskaźnik zwartości (Graveliusa), wskaźnik rozwinięcia działu wodnego | *compactness coefficient* | [1](01-zlewnia.md) |
| współczynnik N Kerby'ego | *retardance coefficient* | [4](04-czas-koncentracji.md) |
| współczynnik odpływu | *runoff coefficient* | [3](03-opad-efektywny.md) |
| współczynnik oporu powierzchni (dla spływu) | *retardance factor* | [4](04-czas-koncentracji.md) |
| współczynnik Pardégo | *Pardé coefficient* | [9](09-rezim-i-zmiennosc.md) |
| współczynnik redukcji obszarowej (ARF) | *areal reduction factor* | [2](02-opad.md) |
| współczynnik spływu C (metody wymiernej) | *runoff coefficient* | [4](04-czas-koncentracji.md) |
| współczynnik strat początkowych | *initial abstraction ratio* | [3](03-opad-efektywny.md) |
| współczynnik szczytu (PRF) | *peak rate factor* | [5](05-hydrogram-jednostkowy.md) |
| współczynnik wagowy | *weighting factor* | [6](06-transformacja-fali.md) |
| współczynnik wyprzedzenia burzy | *storm advancement coefficient* | [2](02-opad.md) |
| wytłumienie | *attenuation* | [5](05-hydrogram-jednostkowy.md) |
| wzory grupy A | *Tier A* | [D](D-weryfikacja.md) |
| wzory grupy B | *Tier B* | [D](D-weryfikacja.md) |
| zakres fizyczny | *physical range* | [4](04-czas-koncentracji.md) |
| zakres stosowania | *applicability range* | [4](04-czas-koncentracji.md) |
| zakres typowy | *typical range* | [4](04-czas-koncentracji.md) |
| zbiornik liniowy | *linear reservoir* | [5](05-hydrogram-jednostkowy.md) |
| zero wodowskazu | *gauge datum* | [9](09-rezim-i-zmiennosc.md) |
| zlewnia | *catchment*, *watershed*, *drainage basin* | [1](01-zlewnia.md) |
| zlewnia niekontrolowana | *ungauged catchment* | [5](05-hydrogram-jednostkowy.md), [12](12-studia-przypadkow.md) |
