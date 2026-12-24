# 0088. Loam, silt loam and silt are hydrologic soil group C

- Status: accepted
- Date: 2026-12-24
- Closes: the open question of [ADR-0066](0066-the-soil-texture-and-hsg-tables-as-data.md) (which texture → HSG table)
- Amends: [ADR-0066](0066-the-soil-texture-and-hsg-tables-as-data.md) point 5 (the groups of three classes),
  [ADR-0086](0086-the-cover-table-of-bdot10k-as-shared-data.md) point 6 (the row is no longer a question)

## Context

The table `texture_hsg` mixed two sources. Eight classes followed TR-55 (USDA-SCS 1986, appendix A, for disturbed
profiles), three the typical textures of NEH 630 chapter 7 (USDA-NRCS 2009). On loam and silt loam the two disagree: TR-55
gives B, NEH 630 gives C. Silt followed silt loam. These are the soils of the Carpathian flysch, of the loess and of some
lowland tills.

By the least permeable layer of 0 to 100 cm of SoilGrids, loam is 13.6 % and silt loam 8.0 % of the area of Poland,
together about 22 %; silt has practically none.

## Decision

1. **Loam, silt loam and silt are group C.** No other class moves. The table is version 2 (`TEXTURE_HSG.formula_version`).
2. **The table has one source, NEH 630 chapter 7, table 7-1 (p. 7-4)**, for a soil deeper than 100 cm to a water
   impermeable layer and to a water table. The group follows from the saturated hydraulic conductivity: A above 10 µm/s,
   B above 4.0, C above 0.40, D up to 0.40. The conductivity of a class is that of Rawls, Brakensiek and Saxton (1982):

   | Class | cm/h | µm/s | Group | TR-55 |
   |---|---|---|---|---|
   | sand | 21.0 | 58 | A | A |
   | loamy sand | 6.11 | 17 | A | A |
   | sandy loam | 2.59 | 7.2 | B | A |
   | **loam** | 1.32 | 3.7 | **C** (was B) | B |
   | **silt loam** | 0.68 | 1.9 | **C** (was B) | B |
   | **silt** | none, as silt loam | | **C** (was B) | not listed |
   | sandy clay loam | 0.43 | 1.2 | C | C |
   | clay loam | 0.23 | 0.64 | C | D |
   | silty clay loam | 0.15 | 0.42 | C | D |
   | sandy clay | 0.12 | 0.33 | D | D |
   | silty clay | 0.09 | 0.25 | D | D |
   | clay | 0.06 | 0.17 | D | D |

   The textures that NEH 630 names as typical (p. 7-2) agree: group C has "loam, silt loam, sandy clay loam, clay loam,
   and silty clay loam". Loamy sand is the exception that [ADR-0086](0086-the-cover-table-of-bdot10k-as-shared-data.md)
   settled. HYSOGs250m (Ross et al. 2018) puts the same three classes in C, silt by name.
3. **The words follow the table** in `cn lookup`, `soil texture`, the guides and the handbook; a test compares
   `cn lookup` with the table, another the table with the limits above.

## What a texture alone cannot tell

NEH 630 (p. 7-2) allows group B for a loam, a silt loam or a silt that is well aggregated, of low bulk density or with more
than 35 % of rock fragments. A texture shows none of these, nor a layer that stops water, nor a water table. The table
gives the group of the texture; a soil known from the field gets its group from the user (`cn lookup --hsg`).

## The strongest case for group B, given up

- **Loess at large rains.** For the Rudawa (loess and karst) Wałęga et al. (2017) fitted observed curve numbers that
  fall with the rain to 62.7 (68.8 at 100 mm). The table gave 70.2 with B and gives 76.4 with C. Large rains are the
  design case, and there group C overstates the runoff.
- **Polish practice.** The methodology of KZGW (2017, p. 89) puts deep loess in group A and shallow loess in B.
- **The curve numbers' own time.** TR-55 pairs its numbers with a table that has these two textures in B.

Group C was taken for three reasons. The table has one source for all classes, where each part of a mixture had to be
defended by itself. On flysch group B is far too dry: the mean observed curve number is about 81 in the Lubieńka and the
Skawica (Kohnová et al. 2020), where B gives 63.5 and 58.5 and C 73.7 and 70.6; in the Kamienica the observed number
approaches 83.4 at large rains (Wałęga et al. 2017), where B gives 56.7 and C 70.8. And the error of B is on the
unsafe side of a design flood.

Observed events of three or more loess catchments whose curve number at large rains lies nearer to B would reopen this
decision.

## Consequences

- **Results change** on loam, silt loam and silt. The curve number rises by 8 to 15 on fields, meadows and forest
  (forest in good condition 55 → 70, small grain 75 → 83) and by less on built-up land. Whole catchments, BDOT10k and
  SoilGrids:

  | Catchment | Soils | CN before | CN after | Direct runoff of 100 mm before | after |
  |---|---|---|---|---|---|
  | Lubieńka, 48 km² | flysch | 63.5 | 73.7 | 23 mm | 39 mm |
  | Kamienica to Łabowa, 65 km² | flysch | 56.7 | 70.8 | 15 mm | 34 mm |
  | Mleczka, 138 km² | loess | 64.1 | 74.5 | 24 mm | 40 mm |
  | Rudawa, 283 km² | loess, karst | 70.2 | 76.4 | 33 mm | 44 mm |
  | Rypienica, 96 km² | sandy loam | 67.6 | 67.6 | 29 mm | 29 mm |

- `computation_version` rises: `soil texture` 3, `soil hsg` 2. `soil hsg-stats` and `cn lookup` compute as before.
- Soil rasters and curve numbers made with version 1 are to be made again; the two versions do not mix in one study.
  Kartograf's copy of the table takes version 2 and computes its stored rasters again.
- Kartograf 0.8.2 stays the frozen oracle, now of version 1 and of the conductivities.

## Alternatives considered

- **Keep B:** the smaller change, better on loess at large rains, worse on flysch, and two sources in one table.
- **TR-55's appendix A for every class:** one source too, but for disturbed profiles. Sandy loam, 57 % of Poland, would
  become A, and the curve number of the Rypienica would fall from 67.6 to 50.4.
- **A conductivity computed for each cell** from clay, sand and organic matter (Saxton and Rawls 2006): another formula
  with more inputs, and groups that no longer follow from the texture class.

## Sources

- Kohnová, S., Rutkowska, A., Banasik, K. and Hlavčová, K. (2020). The L-moment based regional approach to curve numbers
  for Slovak and Polish Carpathian catchments. Journal of Hydrology and Hydromechanics 68(2): 170-179.
  <https://doi.org/10.2478/johh-2020-0004>
- KZGW (2017). Aktualizacja metodyki obliczania przepływów i opadów maksymalnych, appendix 2, p. 89.
- Rawls, W. J., Brakensiek, D. L. and Saxton, K. E. (1982). Transactions of the ASAE 25(5): 1316-1320, 1328, quoted
  through secondary sources.
- Ross, C. W. et al. (2018). HYSOGs250m, ORNL DAAC. <https://doi.org/10.3334/ORNLDAAC/1566>, table 1.
- USDA-NRCS (2009). NEH 630, chapter 7. <https://www.hydrocad.net/neh/630ch7.pdf>; the edition of June 2025 (210-H-630,
  subpart C) keeps the limits and the textures.
- USDA-SCS (1986). TR-55, appendix A. <https://www.hydrocad.net/pdf/TR-55%20Manual.pdf>
- Wałęga, A., Młyński, D. and Wachulec, K. (2017). The use of asymptotic functions for determining empirical values of CN
  parameter in selected catchments of variable land cover. Studia Geotechnica et Mechanica 39(4), eqs. 15 and 17.
  <https://doi.org/10.1515/sgem-2017-0041>
