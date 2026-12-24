"""Group ``stats``: hydrological statistics of a series.

Characteristic values, runoff volumes, the flow regime, baseflow, low-flow frequency
and sequences. The operations are in :mod:`hydrolog.operations.stats`.

The general statistics of a series are Statystyk's (``statystyk series …``,
``statystyk aggregate …``; Nogat ECO-108): Hydrolog 0.15.0 removed the aliases it kept
of them through 0.14.x (``stats flood-frequency``...).
"""

from __future__ import annotations

from szkarpawa import Command, Option, RangeCheck

from hydrolog.catalog.groups._attribution import ATTRIBUTION
from hydrolog.catalog.groups._series import (
    DATED_ONE_OF,
    DATED_OPTIONS,
    HALF_YEAR_FILE,
    HALF_YEAR_ONE_OF,
    HALF_YEARS,
    MIN_YEAR_DAYS_OPTION,
    PERIOD_OPTIONS,
)

_FIXTURES = "tests/fixtures"
_DAILY_FLOWS = f"{_FIXTURES}/daily_flows_3y.csv"
_STATION_DAILY = f"{_FIXTURES}/station_daily.csv"
_STATION_HALF_YEARS = f"{_FIXTURES}/station_half_years.csv"
# A synthetic station of 15 complete hydrological years (2009-2023): its daily
# discharge and its half-years, for the low-flow fit (maximum likelihood needs years).
_DAILY_FLOWS_15Y = f"{_FIXTURES}/daily_flows_15y.csv"
_HALF_YEARS_15Y = f"{_FIXTURES}/station_half_years_15y.csv"

# Errors of the commands that read a dated daily series.
_STATION_ERRORS = (
    "validation_error",
    "not_found",
    "data_error",
    "calculation_error",
    "forbidden",
)

_RETURN_PERIODS = Option(
    name="return_periods",
    type="number_list",
    description_pl=(
        "Okresy powtarzalności T [lata], każdy większy od 1; domyślnie 2, 5, 10, 20, "
        "50, 100, 500, 1000."
    ),
    description=(
        "Return periods T [years], each greater than 1; default 2, 5, 10, 20, 50, "
        "100, 500, 1000."
    ),
    default=(2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 500.0, 1000.0),
    exclusive_minimum=1,
)

# The levels of the `intervals` of the frequency commands (ECO-091): one or a list.
_CONFIDENCE_LEVEL = Option(
    name="confidence_level",
    type="number_or_list",
    description_pl=(
        "Poziom ufności przedziałów kwantyli (`intervals`), z przedziału otwartego "
        "(0, 1), np. 0,95, albo lista różnych poziomów, np. 0,95 i 0,68 (wyniki w tej "
        "kolejności)."
    ),
    description=(
        "Confidence level of the quantiles' `intervals`, in the open interval (0, 1), "
        "e.g. 0.95, or a list of distinct levels, e.g. [0.95, 0.68] (results in that "
        "order)."
    ),
    default=0.95,
    exclusive_minimum=0,
    exclusive_maximum=1,
)

# The variable of IMGW-PIB's half-year file in the frequency commands.
_HALF_YEAR_PARAMETER = Option(
    name="parameter",
    type="choice",
    description_pl=(
        "Zmienna półroczy (`half_year_file` albo `half_years`): wskazuje ich kolumny; "
        "szeregu dobowego ani wartości nie zmienia."
    ),
    description=(
        "The variable of the half-years (`half_year_file` or `half_years`): it picks "
        "their columns; it does not change a daily series or values."
    ),
    choices=("Q", "H"),
    meanings={
        "Q": "Discharge: the columns Q_min, Q_max.",
        "H": "Stage: the columns H_min, H_max.",
    },
    meanings_pl={
        "Q": "Przepływ: kolumny Q_min, Q_max.",
        "H": "Stan wody: kolumny H_min, H_max.",
    },
    default="Q",
)

COMMANDS: tuple[Command, ...] = (
    Command(
        name="stats characteristic",
        operation_id="hydrolog_stats_characteristic",
        summary_pl=(
            "Oblicz wartości charakterystyczne I i II stopnia (WQ…NQ, WWQ…NNQ, WWW…NNW)"
        ),
        summary=(
            "Compute first- and second-degree characteristic values (WQ…NQ, WWQ…NNQ)"
        ),
        description_pl=(
            "I stopień: minimum, średnia i maksimum każdego roku hydrologicznego "
            "(XI–X) i półrocza; II stopień: ich największa, średnia, mediana i "
            "najmniejsza w okresie (WWQ…NNQ, WWW…NNW). Szereg dobowy daje ekstrema "
            "wartości dobowych, łagodniejsze od publikowanych przez IMGW-PIB, i pomija "
            "lata ucięte i zbyt niepełne. Kwantyle wezbrań: "
            "`statystyk series frequency`."
        ),
        description=(
            "First degree: min, mean and max of each hydrological year (Nov–Oct) and "
            "half-year; second degree: their highest, mean, median and lowest over the "
            "period (WWQ…NNQ, WWW…NNW). A daily series gives extremes of daily values, "
            "milder than IMGW-PIB's, of years that count. Flood quantiles: "
            "`statystyk series frequency`."
        ),
        result_schema="hydrolog-stats-characteristic/1",
        cardinality="bounded",
        rules=(
            "Give a daily series with dates, or `half_year_file` for IMGW-PIB's "
            "values.",
            "The period is the whole record unless `first_year`/`last_year` are given.",
            "Read `notices` and `labels`; results are in the series' unit.",
        ),
        rules_pl=(
            "Podaj szereg dobowy z datami albo `half_year_file` dla wartości IMGW-PIB.",
            "Okres to całe wielolecie, chyba że podasz `first_year`/`last_year`.",
            "Czytaj `notices` i `labels`; wyniki są w jednostce szeregu.",
        ),
        errors=_STATION_ERRORS,
        example_results=(
            {
                "wwx": 122.34,
                "swx": 78.632,
                "snx": 1.014,
                "period_years": 5,
                "parameter": "Q",
                "incomplete_years": [2021, 2022],
                "cut_years": [],
                "partial_year_extremes": [],
            },
            {
                "wwx": 24.93,
                "swx": 20.0133,
                "nwx": 13.99,
                "period_years": 3,
                "parameter": "Q",
            },
            {
                "wwx": 329.0,
                "swx": 260.25,
                "nnx": 45.0,
                "period_years": 4,
                "first_year": 2020,
                "last_year": 2023,
                "labels": {"wwx": "WWW", "snx": "SNW"},
                "incomplete_years": [2021, 2022],
                "years": [
                    {
                        "year": 2020,
                        "annual": {
                            "max": 329.0,
                            "max_date": "2020-06-24",
                            "days_with_data": 366,
                        },
                    }
                ],
            },
            {
                "source": "half_years",
                "wwx": 132.13,
                "swx": 84.924,
                "snx": 1.014,
                "nnx": 0.52,
                "period_years": 5,
                "years": [
                    {
                        "year": 2019,
                        "annual": {
                            "max": 72.18,
                            "max_date": "2019-05-22",
                            "mean": 5.51,
                        },
                    }
                ],
            },
        ),
        function="hydrolog.operations.stats_characteristic",
        options=(
            *DATED_OPTIONS,
            HALF_YEAR_FILE,
            HALF_YEARS,
            Option(
                name="parameter",
                type="choice",
                description_pl=(
                    "Zmienna szeregu: nazywa wartości (`labels`) i wskazuje kolumny "
                    "`half_year_file` albo `half_years`."
                ),
                description=(
                    "The variable of the series: it names the values (`labels`) and "
                    "picks the columns of `half_year_file` or `half_years`."
                ),
                choices=("Q", "H", "T"),
                meanings={
                    "Q": "Discharge (WQ…NQ, WWQ…NNQ).",
                    "H": "Stage (WW…NW, WWW…NNW).",
                    "T": "Water temperature (WT…NT, WWT…NNT).",
                },
                meanings_pl={
                    "Q": "Przepływ (WQ…NQ, WWQ…NNQ).",
                    "H": "Stan wody (WW…NW, WWW…NNW).",
                    "T": "Temperatura wody (WT…NT, WWT…NNT).",
                },
                default="Q",
            ),
            *PERIOD_OPTIONS,
            MIN_YEAR_DAYS_OPTION,
            ATTRIBUTION,
        ),
        one_of=(*DATED_ONE_OF, *HALF_YEAR_ONE_OF),
        examples=(
            {
                "input_file": _STATION_DAILY,
                "value_column": "Q",
                "date_column": "date",
                "parameter": "Q",
            },
            {
                "input_file": _DAILY_FLOWS,
                "value_column": "Q",
                "date_column": "date",
            },
            {
                "input_file": _STATION_DAILY,
                "value_column": "H",
                "date_column": "date",
                "parameter": "H",
                "first_year": 2020,
                "last_year": 2023,
            },
            {"half_year_file": _STATION_HALF_YEARS, "parameter": "Q"},
        ),
        computation_version=4,
    ),
    Command(
        name="stats runoff-volume",
        operation_id="hydrolog_stats_runoff_volume",
        summary_pl=(
            "Oblicz roczne i miesięczne objętości odpływu oraz krzywą sumową roku"
        ),
        summary=(
            "Compute annual and monthly runoff volumes and the cumulative volume of a "
            "year"
        ),
        description_pl=(
            "Objętość V = ΣQ·86 400 s [m³] każdego roku hydrologicznego (XI–X) i jego "
            "miesięcy, ich średnie z pełnych lat i miesięcy okresu oraz objętość "
            "narastająca jednego roku obok średniej. Wymaga dobowych przepływów w m³/s "
            "z datami; dzień bez danych nic nie dodaje i czyni rok niepełnym."
        ),
        description=(
            "Volumes V = ΣQ·86,400 s [m³] of each hydrological year (Nov–Oct) and its "
            "months, their means over the complete years and months of the period, and "
            "the cumulative volume of one year beside the mean one. Needs daily "
            "discharge in m³/s with dates; a day without a value adds nothing and "
            "makes its year incomplete."
        ),
        result_schema="hydrolog-stats-runoff-volume/1",
        cardinality="bounded",
        rules=(
            "Give daily discharge with dates; `Q [l/s]` is converted to m³/s, a "
            "column without a unit taken as m³/s.",
            "Means use complete years and months only; volumes are in m³.",
        ),
        rules_pl=(
            "Podaj dobowe przepływy z datami; `Q [l/s]` jest przeliczane na m³/s, "
            "kolumna bez jednostki brana jako m³/s.",
            "Średnie liczą tylko pełne lata i miesiące; objętości są w m³.",
        ),
        errors=_STATION_ERRORS,
        example_results=(
            {
                "n_complete_years": 3,
                "mean_annual_volume_m3": 181315872.0,
                "cumulative_year": 2022,
                "years": [
                    {
                        "year": 2019,
                        "volume_m3": 173741760.0,
                        "complete": True,
                        "months": [{"month": 11, "volume_m3": 5818176.0}],
                    }
                ],
            },
        ),
        function="hydrolog.operations.stats_runoff_volume",
        options=(
            *DATED_OPTIONS,
            *PERIOD_OPTIONS,
            Option(
                name="cumulative_year",
                type="integer",
                description_pl=(
                    "Rok hydrologiczny krzywej sumowej; domyślnie ostatni pełny rok "
                    "okresu."
                ),
                description=(
                    "Hydrological year of the cumulative volume; by default the last "
                    "complete year of the period."
                ),
                minimum=1,
            ),
            ATTRIBUTION,
        ),
        one_of=DATED_ONE_OF,
        examples=(
            {
                "input_file": _STATION_DAILY,
                "value_column": "Q",
                "date_column": "date",
                "cumulative_year": 2022,
            },
        ),
        computation_version=3,
    ),
    Command(
        name="stats regime",
        operation_id="hydrolog_stats_regime",
        summary_pl=(
            "Oblicz reżim odpływu: współczynniki Pardégo, typ reżimu Dynowskiej i "
            "sezonowość"
        ),
        summary=(
            "Compute the flow regime: Pardé coefficients, Dynowska's regime type and "
            "seasonality"
        ),
        description_pl=(
            "Średni przepływ każdego miesiąca (XI–X) przez średni przepływ roczny "
            "(współczynniki Pardégo), typ reżimu Dynowskiej (1997) 1–5 wg kryteriów "
            "Wrzesińskiego (2018), udział marca i kwietnia w objętości rocznej i "
            "wskaźnik sezonowości Walsha i Lawlera (1981). Wymaga dobowych "
            "przepływów z datami i wartości w każdym miesiącu; statystyki miesięczne: "
            "`statystyk aggregate monthly`."
        ),
        description=(
            "Mean flow of each month (Nov–Oct) over the mean annual flow (Pardé's "
            "coefficients), Dynowska's (1997) regime type 1–5 by Wrzesiński's (2018) "
            "criteria, the March–April share of the annual volume and Walsh and "
            "Lawler's (1981) seasonality index. Needs daily discharge with dates and "
            "values in every month; for monthly statistics use `statystyk aggregate "
            "monthly`."
        ),
        result_schema="hydrolog-stats-regime/1",
        rules=(
            "Give daily discharge in m³/s with dates.",
            "`regime_type.code`: 1–3 nival (weak, moderate, strong), 4 nival-pluvial, "
            "5 pluvio-nival.",
        ),
        rules_pl=(
            "Podaj dobowe przepływy w m³/s z datami.",
            "`regime_type.code`: 1–3 niwalny (słabo, średnio, silnie wykształcony), 4 "
            "niwalno-pluwialny, 5 pluwialno-niwalny.",
        ),
        errors=_STATION_ERRORS,
        example_results=(
            {
                "first_year": 2019,
                "last_year": 2023,
                "period_years": 5,
                "months": [11, 12, 1],
                "annual_mean": 5.60134,
                "parde": [0.399357, 0.604441, 0.962386],
                "regime_type": {
                    "code": 4,
                    "criteria": {
                        "spring_month": 3,
                        "spring_coefficient": 1.88309,
                        "summer_month": 6,
                        "summer_coefficient": 1.4504,
                    },
                },
                "spring_share": 0.281121,
                "seasonality_index": 0.48876,
            },
        ),
        function="hydrolog.operations.stats_regime",
        options=(*DATED_OPTIONS, *PERIOD_OPTIONS, MIN_YEAR_DAYS_OPTION, ATTRIBUTION),
        one_of=DATED_ONE_OF,
        examples=(
            {
                "input_file": _STATION_DAILY,
                "value_column": "Q",
                "date_column": "date",
            },
        ),
        computation_version=4,
    ),
    Command(
        name="stats baseflow",
        operation_id="hydrolog_stats_baseflow",
        summary_pl=(
            "Wydziel przepływ podziemny filtrem Lyne'a i Hollicka: wskaźnik BFI i "
            "stała recesji"
        ),
        summary=(
            "Separate baseflow with the Lyne–Hollick filter: baseflow index and "
            "recession constant"
        ),
        description_pl=(
            "Filtr cyfrowy Lyne'a i Hollicka (3 przejścia, odbicie 30 dni na końcach; "
            "Nathan i McMahon 1990, Ladson i in. 2013) na każdym ciągłym odcinku co "
            "najmniej 60 dni przepływów dobowych: wskaźnik BFI = ΣQb/ΣQ okresu i lat z "
            "300 dniami, stała recesji k przepływu całkowitego (mediana Q(t+1)/Q(t) "
            "spadków od 5 dni, z odpływem po szczycie; nie krzywa recesji WMO) i "
            "dobowy przepływ podziemny jednego roku."
        ),
        description=(
            "Lyne and Hollick's digital filter (3 passes, 30 days reflected at each "
            "end; Nathan and McMahon 1990, Ladson et al. 2013) on each gapless span "
            "of 60 or more days of daily discharge: the baseflow index BFI = ΣQb/ΣQ "
            "of the period and of each year with 300 days, the recession constant k "
            "of the total flow (median Q(t+1)/Q(t) on 5+ day falls, quickflow "
            "included; not WMO's recession curve) and the daily baseflow of a year."
        ),
        result_schema="hydrolog-stats-baseflow/1",
        cardinality="bounded",
        rules=(
            "Give daily discharge in m³/s with dates.",
            "`series_year` defaults to the last complete year.",
        ),
        rules_pl=(
            "Podaj dobowe przepływy w m³/s z datami.",
            "`series_year` to domyślnie ostatni pełny rok.",
        ),
        errors=_STATION_ERRORS,
        typical_ranges=(RangeCheck("lyne_hollick", "alpha", ("alpha",)),),
        example_results=(
            {
                "alpha": 0.925,
                "bfi": 0.659483,
                "n_values": 1811,
                "n_spans": 3,
                "years": [{"year": 2019, "bfi": 0.644608, "n_values": 365}],
                "recession": {"k": 0.901895, "n_segments": 17},
                "series_year": 2023,
                "series_dates": ["2022-11-01"],
            },
        ),
        function="hydrolog.operations.stats_baseflow",
        options=(
            *DATED_OPTIONS,
            *PERIOD_OPTIONS,
            Option(
                name="alpha",
                type="number",
                description_pl=(
                    "Parametr filtru α z przedziału otwartego (0, 1); 0,925 dla "
                    "przepływów dobowych (Nathan i McMahon 1990)."
                ),
                description=(
                    "Filter parameter α, in the open interval (0, 1); 0.925 for daily "
                    "flows (Nathan and McMahon 1990)."
                ),
                default=0.925,
                exclusive_minimum=0,
                exclusive_maximum=1,
            ),
            Option(
                name="passes",
                type="integer",
                description_pl=(
                    "Liczba przejść filtru, nieparzysta, co najmniej 3 (naprzód, "
                    "wstecz, naprzód)."
                ),
                description=(
                    "Number of passes of the filter, odd, at least 3 (forward, "
                    "backward, forward)."
                ),
                default=3,
                minimum=3,
            ),
            Option(
                name="series_year",
                type="integer",
                description_pl=(
                    "Rok hydrologiczny dobowego przepływu podziemnego w wyniku; "
                    "domyślnie ostatni pełny rok okresu."
                ),
                description=(
                    "Hydrological year of the daily baseflow in the result; by "
                    "default the last complete year of the period."
                ),
                minimum=1,
            ),
            ATTRIBUTION,
        ),
        one_of=DATED_ONE_OF,
        examples=(
            {
                "input_file": _STATION_DAILY,
                "value_column": "Q",
                "date_column": "date",
            },
        ),
        computation_version=3,
    ),
    Command(
        name="stats low-flow",
        operation_id="hydrolog_stats_low_flow",
        summary_pl=(
            "Oblicz kwantyle niżówek dla okresów powtarzalności z minimów rocznych"
        ),
        summary=("Compute low-flow quantiles for return periods from annual minima"),
        description_pl=(
            "Dopasowuje rozkład Fishera–Tippetta (GEV dla minimów) do minimów "
            "rocznych i podaje kwantyle niskich przepływów (osiągane lub niższe raz"
            " na T lat) z przedziałami ufności (`intervals`). Do częstości niżówek; "
            "wezbrania: `statystyk series frequency`, zdarzenia suszy: "
            "`stats low-flow-sequences`."
        ),
        description=(
            "Fits the Fisher–Tippett (GEV for minima) distribution to annual minima"
            " and gives low-flow quantiles (flow reached or undercut once in T "
            "years) with `intervals`. Use for low-flow frequency; floods: "
            "`statystyk series frequency`; drought events: "
            "`stats low-flow-sequences`."
        ),
        result_schema="hydrolog-stats-low-flow/1",
        cardinality="bounded",
        rules=(
            "Give a daily series with dates or `half_year_file`.",
            (
                "Check `notices`: years left out or with missing days, samples under "
                "10 years, `negative_quantiles`, `interval_not_computed` (null)."
            ),
            "At least 4 years that count (`min_year_days`) are required.",
        ),
        rules_pl=(
            "Podaj szereg dobowy z datami albo `half_year_file`.",
            (
                "Sprawdź `notices`: lata pominięte i z brakami, próby krótsze niż 10 "
                "lat, `negative_quantiles` i `interval_not_computed` (null)."
            ),
            "Wymagane są co najmniej 4 lata, które się liczą (`min_year_days`).",
        ),
        errors=(
            "validation_error",
            "not_found",
            "data_error",
            "calculation_error",
            "forbidden",
        ),
        example_results=(
            {
                "n_years": 15,
                "hydrological_years": list(range(2009, 2024)),
                "incomplete_years": [],
                "source": "daily",
            },
            {
                "n_years": 15,
                "hydrological_years": list(range(2009, 2024)),
                "source": "half_years",
                "fisher_tippett": {
                    "intervals": [
                        {"confidence_level": 0.95, "ci_method": "delta"},
                        {"confidence_level": 0.68, "ci_method": "delta"},
                    ]
                },
            },
        ),
        function="hydrolog.operations.stats_low_flow",
        options=(
            *DATED_OPTIONS,
            HALF_YEAR_FILE,
            HALF_YEARS,
            _HALF_YEAR_PARAMETER,
            _RETURN_PERIODS,
            *PERIOD_OPTIONS,
            MIN_YEAR_DAYS_OPTION,
            _CONFIDENCE_LEVEL,
            ATTRIBUTION,
        ),
        one_of=(*DATED_ONE_OF, *HALF_YEAR_ONE_OF),
        examples=(
            {
                "input_file": _DAILY_FLOWS_15Y,
                "value_column": "Q",
                "date_column": "date",
                "return_periods": [2, 10, 50],
            },
            {
                "half_year_file": _HALF_YEARS_15Y,
                "return_periods": [2, 10],
                "confidence_level": [0.95, 0.68],
            },
        ),
        computation_version=5,
    ),
    Command(
        name="stats low-flow-sequences",
        operation_id="hydrolog_stats_low_flow_sequences",
        summary_pl=("Wykryj ciągi niżówkowe (susze) poniżej progu"),
        summary=("Detect low-flow (drought) sequences below a threshold"),
        description_pl=(
            "Metoda poziomu progowego: ciągi dób poniżej progu (podanego, SNQ okresu "
            "albo przepływu przekraczanego przez p % dni), łączone przez krótkie "
            "przerwy, z datami, czasem trwania, minimum, średnią, niedoborem i "
            "podsumowaniem lat hydrologicznych. Luki w danych są dozwolone. Częstość "
            "minimów rocznych: `stats low-flow`."
        ),
        description=(
            "Threshold level method: runs of days below the threshold (given, SNQ of "
            "the period, or the flow exceeded on p % of days), merged across short "
            "gaps, with dates, duration, minimum, mean, deficit and a summary per "
            "hydrological year. Gaps in the record are allowed. For annual minima "
            "frequency use `stats low-flow`."
        ),
        result_schema="hydrolog-stats-low-flow-sequences/1",
        cardinality="bounded",
        rules=(
            "Give `threshold` (unit of the series) or another `threshold_method`.",
            "Results are in `unit` (Q in m³/s); deficits in `unit` × day, for Q also "
            "in m³.",
            "A sequence counts in the year in which it starts.",
        ),
        rules_pl=(
            "Podaj `threshold` (w jednostce szeregu) albo inną `threshold_method`.",
            "Wyniki są w `unit` (Q w m³/s); niedobory w `unit` × doba, dla Q także "
            "w m³.",
            "Ciąg liczy się w roku, w którym się zaczyna.",
        ),
        errors=_STATION_ERRORS,
        example_results=(
            {
                "threshold": 2.2,
                "n_days": 1096,
                "n_events": 7,
                "total_deficit": 23.78,
                "max_duration_days": 48,
            },
            {
                "threshold_method": "mean_annual_minimum",
                "threshold": 1.014,
                "n_events": 2,
                "total_deficit": 42.75,
                "total_deficit_volume_m3": 3693600.0,
                "max_duration_days": 67,
                "n_missing_days": 15,
                "sequences": [
                    {
                        "start_date": "2019-08-20",
                        "end_date": "2019-10-13",
                        "duration_days": 55,
                        "deficit_volume_m3": 1613952.0,
                    }
                ],
            },
        ),
        function="hydrolog.operations.stats_low_flow_sequences",
        options=(
            *DATED_OPTIONS,
            Option(
                name="threshold",
                type="number",
                description_pl=(
                    "Próg niżówkowy w jednostce szeregu (np. m³/s), dodatni; dni z "
                    "wartością poniżej progu tworzą niżówkę. Tylko z "
                    "`threshold_method` value."
                ),
                description=(
                    "Low-flow threshold in the unit of the series (e.g. m³/s), "
                    "positive; days with a value below it make up a low-flow event. "
                    "Only with `threshold_method` value."
                ),
                exclusive_minimum=0,
            ),
            Option(
                name="threshold_method",
                type="choice",
                description_pl="Skąd pochodzi próg.",
                description="Where the threshold comes from.",
                choices=("value", "mean_annual_minimum", "exceedance"),
                meanings={
                    "value": "The given `threshold`.",
                    "mean_annual_minimum": "SNQ (SNW): mean of the annual minima.",
                    "exceedance": "The flow exceeded on `exceedance_percent` % of "
                    "days.",
                },
                meanings_pl={
                    "value": "Podany `threshold`.",
                    "mean_annual_minimum": "SNQ (SNW): średnia z minimów rocznych.",
                    "exceedance": "Przepływ przekraczany przez `exceedance_percent` % "
                    "dni.",
                },
                default="value",
            ),
            Option(
                name="exceedance_percent",
                type="number",
                description_pl=(
                    "Tylko dla `threshold_method` exceedance: procent dni "
                    "przekroczenia z przedziału (0, 100), 70 daje Q70, 90 daje Q90; "
                    "domyślnie 70."
                ),
                description=(
                    "Only for `threshold_method` exceedance: the exceedance percentage "
                    "in (0, 100), 70 gives Q70, 90 gives Q90; default 70."
                ),
                exclusive_minimum=0,
                exclusive_maximum=100,
                unit="%",
            ),
            Option(
                name="parameter",
                type="choice",
                description_pl="Zmienna szeregu.",
                description="The variable of the series.",
                choices=("Q", "H"),
                meanings={
                    "Q": "Discharge in m³/s: the deficits are also volumes in m³.",
                    "H": "Stage: low-stage periods, without volumes.",
                },
                meanings_pl={
                    "Q": "Przepływ w m³/s: niedobory także jako objętości w m³.",
                    "H": "Stan wody: okresy niskich stanów, bez objętości.",
                },
                default="Q",
            ),
            Option(
                name="min_duration_days",
                type="integer",
                description_pl=(
                    "Najkrótszy raportowany ciąg niżówkowy w dobach, co najmniej 1."
                ),
                description=(
                    "Shortest low-flow sequence reported, in days, at least 1."
                ),
                default=5,
                minimum=1,
                unit="d",
            ),
            Option(
                name="max_gap_days",
                type="integer",
                description_pl=(
                    "Przerwy krótsze niż ta liczba dób (bez danych albo powyżej progu) "
                    "między dwoma ciągami poniżej progu łączą je w jeden ciąg; 0 "
                    "wyłącza łączenie."
                ),
                description=(
                    "Gaps shorter than this number of days (without a value or above "
                    "the threshold) between two runs below the threshold merge them "
                    "into one sequence; 0 disables merging."
                ),
                default=4,
                minimum=0,
                unit="d",
            ),
            *PERIOD_OPTIONS,
            MIN_YEAR_DAYS_OPTION,
            ATTRIBUTION,
        ),
        one_of=DATED_ONE_OF,
        examples=(
            {
                "input_file": _DAILY_FLOWS,
                "value_column": "Q",
                "date_column": "date",
                "threshold": 2.2,
                "min_duration_days": 5,
                "max_gap_days": 4,
            },
            {
                "input_file": _STATION_DAILY,
                "value_column": "Q",
                "date_column": "date",
                "threshold_method": "mean_annual_minimum",
            },
        ),
        computation_version=4,
    ),
)
