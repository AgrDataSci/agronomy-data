# Links to other maniva layers

*Written by `links-md.py` from the tables in [`links/`](links). Do not edit by hand.*

maniva joins its data layers by place and, where people took part in both, by household. Every link table in every layer has the same columns, so a person or an AI assistant reading one layer finds the others. The rules are the same everywhere, so two layers never disagree on what is near.

```mermaid
flowchart LR
  T["tricot-data<br/>on-farm trials<br/>trial_id, site_id"]
  A["agronomy-data<br/>ERA studies<br/>Site.Key"]
  S["socioeconomic-data<br/>RHoMIS households<br/>0.1° cell, household id"]
  A -- "tricot site within 1 km or 5 km,<br/>or in the same 0.1° cell" --> T
  A -- "RHoMIS households in<br/>the same 0.1° cell" --> S
  S -- "same 0.1° cell, or the trial<br/>participant's own household" --> T
```

## The rules

| criterion | meaning |
|---|---|
| Household id | The household took part in the trial and was surveyed |
| 1 km | Within 1 km, about 0.009 degree |
| 5 km | Within 5 km, about 0.045 degree |
| Same 0.1° cell | In the same 0.1 degree cell, about 11 km |

Distances are great-circle distances, in km (`km`) and in degrees of arc (`deg`, km / 111.195). A 0.1° cell is about 11 km from north to south and a little less from east to west away from the equator. The 1 km criterion is part of the 5 km one, but the cell is not nested in either. Two points in one cell can be up to about 15 km apart, and two points 1 km apart can sit in neighbouring cells. RHoMIS publishes household locations only as 0.1° cells, so links to households are never closer than the cell. tricot-data rounds site coordinates to about 1 km. A link means near, never the same farm, except a household id link.

## Who holds which link

Each link is stored once, in the layer that derives it. tricot-data holds none. It is the anchor that the others point to, through `trial_id` and `site_id`.

| held in | from | to | of | criteria |
|---|---|---|---|---|
| [agronomy-data](https://github.com/AgrDataSci/agronomy-data) (this repository) | era | [tricot-data](https://github.com/AgrDataSci/tricot-data) | tricot | 1 km, 5 km and the same 0.1° cell |
| [agronomy-data](https://github.com/AgrDataSci/agronomy-data) (this repository) | era | [socioeconomic-data](https://github.com/AgrDataSci/socioeconomic-data) | rhomis | the same 0.1° cell |
| [socioeconomic-data](https://github.com/AgrDataSci/socioeconomic-data) | rhomis | [tricot-data](https://github.com/AgrDataSci/tricot-data) | tricot | the same 0.1° cell |
| [socioeconomic-data](https://github.com/AgrDataSci/socioeconomic-data) | tricot-linked | [tricot-data](https://github.com/AgrDataSci/tricot-data) | tricot | household id (trial participants) |

## The link tables here

### [`links/era-rhomis.csv`](links/era-rhomis.csv)

From era in agronomy-data to rhomis in [socioeconomic-data](https://github.com/AgrDataSci/socioeconomic-data). 206 rows.

| criterion | links | from | to | trials | same crop |
|---|---:|---:|---:|---:|---:|
| Same 0.1° cell | 206 | 206 | 133 |  | 149 |

Countries with the most links.

| country | links | distinct targets |
|---|---:|---:|
| KEN | 64 | 33 |
| TZA | 28 | 21 |
| RWA | 21 | 14 |
| UGA | 17 | 11 |
| GHA | 14 | 6 |
| BFA | 13 | 12 |
| ETH | 10 | 9 |
| NER | 9 | 5 |
| MWI | 7 | 3 |
| NGA | 7 | 5 |

### [`links/era-tricot.csv`](links/era-tricot.csv)

From era in agronomy-data to tricot in [tricot-data](https://github.com/AgrDataSci/tricot-data). 37,180 rows.

| criterion | links | from | to | trials | same crop |
|---|---:|---:|---:|---:|---:|
| 1 km | 3,874 | 121 | 2,567 | 112 | 878 |
| 5 km | 25,653 | 405 | 14,270 | 300 | 5,726 |
| Same 0.1° cell | 28,408 | 419 | 15,660 | 294 | 5,816 |

Countries with the most links.

| country | links | distinct targets |
|---|---:|---:|
| KEN | 10,278 | 3,944 |
| ETH | 8,651 | 5,431 |
| GHA | 5,885 | 1,832 |
| NGA | 3,033 | 1,503 |
| RWA | 1,638 | 1,088 |
| IND | 1,515 | 1,515 |
| MLI | 1,484 | 833 |
| BEN | 1,393 | 937 |
| UGA | 1,328 | 754 |
| TZA | 1,081 | 883 |

## Columns of every link table

| column | meaning |
|---|---|
| from_layer, from_source, from_id | The record that links, its layer and source, and its key (an ERA `Site.Key`, a RHoMIS cell as `lat lon`, a household id) |
| to_layer, to_source, to_id | The record it links to. For tricot-data, `to_id` is the `site_id` |
| to_trial_id | For tricot-data, the `trial_id` of the site |
| by_id, within_1km, within_5km, same_cell | Which criteria the pair meets, `true` or `false`. Empty where a criterion does not apply |
| km, deg | Great-circle distance in km and degrees. Empty for links by cell or id, where no point distance exists |
| same_crop | Whether the two records concern the same crop, through the crop names of the layer |
| crop, iso3 | Crop and country of the target |
| households | For RHoMIS cells, the number of households surveyed in the cell |

The CSV files are UTF-8, comma separated, with text in double quotes where needed. GitHub shows the smaller ones as a table in the browser.
