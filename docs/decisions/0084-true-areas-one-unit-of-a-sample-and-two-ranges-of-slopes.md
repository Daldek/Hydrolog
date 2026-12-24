# 0084. True areas of the soil groups, one unit of a soil sample, and two ranges of slopes

- Status: accepted
- Date: 2026-12-23
- Amends: [ADR-0052](0052-the-time-of-concentration-formulas-by-specs.md) (point 4: the slope of `faa` and the overland
  slope of `kerby_kirpich` were `unstated`) and
  [ADR-0066](0066-the-soil-texture-and-hsg-tables-as-data.md) (point 1: `soil texture` no longer takes any unit)

## Context

An independent check of the computations against their sources found every formula of these commands right, and four
places where a right formula could mislead:

- `soil hsg-stats` gave the area of a cell in the plane of a projected raster. In EPSG:2180 that is within 0.2 %
  of the true area; in EPSG:3857 at 51° N it is 2.5 times the true area. Only a docstring of the library said so.
- FAA's figure 7 draws its curves for slopes of 0.5 to 2.5 %, and table I gives the C of soils for slopes of 1 to 2 %.
  The spec said that the source states no range, so a slope of 8 %, or one typed in percent, gave no notice.
- `tc kerby` gave a notice for an overland slope above Kerby's 1 %, and `tc kerby-kirpich`, whose first part is the same
  formula on the same segment, gave none.
- `soil texture` compared any three amounts with their sum: clay in g/kg beside sand and silt in percent gave a class.

## Decision

1. **The areas of `soil hsg-stats` are true areas** on the ellipsoid of the raster's coordinate system, in every
   projection. In a geographic system one cell of each row is measured as a polygon on the ellipsoid, as before, now on
   the system's own ellipsoid. In a projected one the plane area is divided by the areal scale of the projection: the
   geodesic area of a square of 10 km around a node over its plane area, at nodes at most 10 km apart, bilinear between
   them (a square of 1 km until 2026-12-24: see the erratum). The areas are within 1e-5 of the true ones (1e-6 in the
   projections tested), and the cost does not grow with the number of cells but for one multiplication each. The raster
   is read in blocks of rows.
2. **A raster without a true area is refused** (`data_error`, `details.reason` `no_true_area`): a local or a geocentric
   system, a system of another celestial body, a raster reaching beyond the domain of its projection. A raster without
   a coordinate system was refused before.
3. **`faa` has the applicability range 0.005 to 0.025 m/m of its slope** (figure 7), and `kerby_kirpich` Kerby's range,
   up to 0.01 m/m, of its overland slope. A value outside gives `outside_applicability`; no result changes, and the
   `formula_version`s stay.
4. **`soil texture` takes percent or g/kg**: a sum not within 5 % of 100 or of 1000 is a `validation_error`
   (`details.reason` `texture_sum`, `details.sum`). The library functions and `soil hsg` still take any one unit, since
   the specs `usda_texture` and `usda_texture_codes` depend on shares only.
5. `computation_version` rises for `soil hsg-stats`, `soil texture`, `tc faa`, `tc kerby-kirpich` and `tc watershed` (2)
   and for `hydrograph generate` and `report generate` (3), whose notices follow the methods of tc.

## Consequences

- The areas in EPSG:2180 change by less than 0.2 %, in a UTM zone used beyond its edge by some 0.4 %, in EPSG:3857 by
  a factor. The shares of the groups change in the last digits only, unless the raster spans a large range of scale.
- Every watershed whose overland segment is steeper than 1 % gets a notice from Kerby–Kirpich, most of Poland's outside
  the lowlands: none of the six methods then lies wholly within the data of its source, which is the truth.
- A sample given as shares of one, or without one of its fractions, is refused; give percent.

## Alternatives considered

- **A notice instead of true areas:** it would leave the wrong number in the result.
- **PROJ's own areal scale (`Proj.get_factors`):** it is a point value of the same quantity, but defined for a projection
  only; the geodesic square also serves derived systems and needs no second definition.
- **Reprojecting to an equal-area system:** resampling changes the cells that are counted.
- **A tolerance of 1 % on the sum of a sample:** laboratory results rounded to whole percent, or without the last
  fraction's correction, miss it; 5 % still refuses a fraction of 6 % or more given in the other unit.

## Erratum (2026-12-24)

Point 1 measured the scale on a square of 1 km. The last digit of its corners' longitudes and latitudes is some 1e-9 m,
which moves its area by up to 1e-11 of itself: two machines gave areas that differed by 2e-12, more than the 1e-12 of
the reference corpus. On a square of 10 km the same digit moves the areas of the corpus by less than 1e-12. The areas
change by less than 1e-6 of themselves, within the accuracy point 1 states.
