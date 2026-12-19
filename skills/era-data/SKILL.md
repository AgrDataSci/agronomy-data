---
name: era-data
description: Use to find, load and cite ERA (Evidence for Resilient Agriculture) data in agronomy-data, the treatment and control comparisons from published studies on how farming practices such as fertilizer, tillage, mulch, intercropping, agroforestry, irrigation and improved varieties change yield, soil, income, costs and emissions, mostly in Africa. Covers the study catalogue, the Parquet table, the get_data.py helper, pooling checks, the links to nearby tricot trials and RHoMIS households, and citation.
---

# ERA data in agronomy-data

[ERA, Evidence for Resilient Agriculture](https://doi.org/10.7910/DVN/C3YBNN) version 2.0 compiles 198,310 comparisons from 2,916 published studies. Each row compares a treatment with its control for one outcome. ERA is compiled by Todd S. Rosenstock, Peter R. Steward and colleagues (Alliance of Bioversity International and CIAT), under CC BY 4.0. agronomy-data did not produce these data and only redistributes them. Credit goes to the ERA authors and to the studies behind each row.

## Names

Write maniva, tricot and carob in lowercase, always. That holds in headings, table cells, lists and at the start of a sentence. tricot stands for triadic comparison of technology options. ERA is written in capitals.

## Step 1. See what is there

Read [AVAILABLE-DATA.md](https://raw.githubusercontent.com/AgrDataSci/agronomy-data/main/AVAILABLE-DATA.md) first. It gives the countries, products, practices, outcomes, settings and extraction rounds, in a few kilobytes. If the question falls outside it, say so before loading anything.

Then use the study catalogue, [studies.csv](https://raw.githubusercontent.com/AgrDataSci/agronomy-data/main/sources/era/catalogue/studies.csv), one row per study.

| Column | What it holds |
|---|---|
| `study_code` | ERA study code, `Code` in the data |
| `first_author`, `year`, `journal`, `doi` | The study |
| `countries`, `iso3`, `products`, `themes`, `practices`, `outcomes`, `outcome_pillars`, `site_types` | Semicolon lists |
| `n_observations`, `n_sites` | Size of the study in ERA |
| `year_first`, `year_last` | Measurement years |
| `extraction` | ERA extraction round |

Names in the filters are ERA's own. Take them from AVAILABLE-DATA.md or from `practice_codes.csv`, `outcome_codes.csv` and `product_codes.csv` in the same folder. Countries are spelled as ERA spells them (for example `Ivory Coast`), so use ISO3 codes when unsure.

## Step 2. Load only what the question needs

**With the helper, by default.** It filters the table, keeps the columns asked for, and writes a citations file next to the data.

```
uv run skills/era-data/scripts/get_data.py --country Kenya Tanzania --product Maize --practice "Inorganic Fertilizer" --list
uv run skills/era-data/scripts/get_data.py --country Kenya --product Maize --practice "Inorganic Fertilizer" \
    --outcome "Product Yield" \
    --columns Country Site.Type Latitude Longitude M.Year T.Descrip C.Descrip Outcode Units MeanC MeanT yi \
    --out maize_fert.parquet
```

Run `--list` first and tell the user how many observations and studies match. Filters are `--country` (name or ISO3), `--product`, `--practice`, `--subpractice`, `--theme`, `--outcome`, `--pillar`, `--setting` (words in `Site.Type`), `--study`, `--search` (words in the treatment or control description), `--year-from` and `--year-to`. Outside a checkout, fetch the script from `https://raw.githubusercontent.com/AgrDataSci/agronomy-data/main/skills/era-data/scripts/get_data.py`.

**Without the helper.** Read the Parquet file with pandas and filter.

```python
import pandas as pd
url = "https://raw.githubusercontent.com/AgrDataSci/agronomy-data/main/sources/era/data/era_compiled.parquet"
d = pd.read_parquet(url, columns=["dataset_id", "license", "Code", "Country", "Product.Simple", "PrName",
                                  "Out.Ind", "Outcode", "Units", "MeanC", "MeanT", "yi"])
maize_n = d[d["Product.Simple"].str.contains("Maize", na=False) & d["PrName"].str.contains("Inorganic Fertilizer", na=False)]
```

If Parquet cannot be read, `sources/era/data/era_compiled.csv.gz` holds the same table as gzipped CSV, and every link table has a CSV twin. ERA joins several products or practices in one cell with `-` (an intercrop is `Cowpea-Maize`) and the countries of a multi-country study with `..`.

**If the download fails.** Some assistants run code in a sandbox that cannot reach GitHub. Say so plainly, give the user the exact command to run on their own computer, and stop. Never estimate or invent values. While the repository is private, downloads need a `GITHUB_TOKEN` with read access.

Use Python by default. Use R only when it is already installed or the user asks for it; there `nanoparquet::read_parquet()` or `arrow::read_parquet()` read the same file.

## Step 3. Check before pooling

ERA rows are comparisons of means taken from papers, not plot records. Before pooling, check these points and tell the user what you pooled and what you left out.

- **What changed.** `PrName` and `Theme` name the practices in the treatment but not the control, `plist` gives their codes, and `base.list` the practices both share. Compare like with like. `T.Descrip` and `C.Descrip` describe each arm in words.
- **Units.** `Units` is free text with about 690 spellings. Compare `MeanC` and `MeanT` only within one unit. `yi` has no unit and is the usual effect size, but only for outcomes that cannot be negative.
- **Direction.** Join `Outcode` to `Code` in `outcome_codes.csv`. `Sign` is `p` where higher is better (yield, income) and `n` where lower is better (costs, emissions). `Negative Values` is `Y` where an outcome can be negative, such as net return, and there `yi` misleads. `MeanFlip` is filled only for the 2018 round, so do not rely on it.
- **Dependence.** A study contributes from one to several thousand rows (median 25), and rows share controls. Summarise by study (`Code`) or weight by it, and report studies as well as observations.
- **Setting.** `Site.Type` separates station, on-farm, farmer-managed, survey and lab work, with labels that differ between extraction rounds (`Version`). Do not mix settings without saying so.
- **Years.** `M.Year` can hold seasons such as `2011.2..2012.1`. Use `M.Year.Start` and `M.Year.End` for numbers. 76 rows in 5 studies hold values that are not years, such as 9999; leave them out of any time analysis.
- **Money.** `USD2010.C` and `USD2010.T` give monetary outcomes in 2010 US dollars, where ERA could convert them.
- **Place.** Most rows are from Africa, but Brazil, India, Mexico and 11 other countries also appear. `Latitude` and `Longitude` are WGS84, and `Buffer` gives the spatial uncertainty in metres (median 1 km, up to 700 km). ERA added `AEZ16` and `AEZ5` (FAO and IIASA agro-ecological zones), `Mean.Annual.Precip` (CHIRPS) and `Mean.Annual.Temp` (NASA POWER) from the coordinates; site values reported in the papers are in `MAP`, `MAT` and the soil columns. To fetch weather or soil with [environment-data](https://github.com/AgrDataSci/environment-data), build its `id`, `lat`, `lon` table from `Code`, `Latitude` and `Longitude`, one row per site.
- **Other sources.** ERA rows are not on carob's variable names and units. When carob data arrive in agronomy-data, keep the two apart unless the user asks to combine them and you say how.

## Step 4. Links to on-farm trials and households

Every ERA site, one `Site.Key`, is linked by place to the tricot on-farm trial sites of [tricot-data](https://github.com/AgrDataSci/tricot-data) and to the RHoMIS households of [socioeconomic-data](https://github.com/AgrDataSci/socioeconomic-data). The tables are in `sources/era/links/` and join to the ERA rows on `Site.Key`.

Three criteria keep the links within reach of the same community. Each is reported on its own.

| Criterion | Distance | Column in `era_sites.parquet` | Meaning |
|---|---|---|---|
| 1 km | 1 km, about 0.009 degree | `tricot_1km` | A tricot trial site within 1 km of the ERA site |
| 5 km | 5 km, about 0.045 degree | `tricot_5km` | A tricot trial site within 5 km of the ERA site |
| Same cell | 0.1 degree, about 11 km | `tricot_rhomis_cell` | The ERA site, a tricot trial site and RHoMIS households in the same 0.1 degree cell |

The 1 km criterion is part of the 5 km one, but the cell criterion is not nested in either. A tricot site in the same cell can be up to about 15 km away, and one 1 km away can sit across a cell edge. Distances are great-circle distances, in km and in degrees of arc (km / 111.195).

| File | One row per | Use it for |
|---|---|---|
| `era_sites.parquet` | ERA site | The three criteria (`tricot_1km`, `tricot_5km`, `tricot_rhomis_cell`), and for each the trial sites, trials and same-crop trial sites (`tricot_sites_1km`, `tricot_trials_1km`, `tricot_sites_same_crop_1km`, then `_5km` and `_cell`), the nearest trial site (`nearest_tricot_km`, `nearest_tricot_deg`), and the RHoMIS households of the site's 0.1 degree cell (`rhomis_cell_lat`, `rhomis_cell_lon`, `rhomis_households`, `rhomis_households_same_crop`) |
| `links/era-tricot.csv`, `links/era-rhomis.csv` | One link | The same links in the shared maniva format, the one every layer uses (see `LINKS.md`) |
| `era_tricot_sites.parquet` | ERA site and tricot trial site within 5 km or in the same cell | `trial_id` and `site_id` of tricot-data, `tricot_crop`, distance `km` and `deg`, `within_1km`, `within_5km`, `same_cell`, `same_crop` |

Read them with care.

- **Place, not the same farms.** A link means a trial site or households near the ERA site, never the farms of the ERA study. Say so whenever you combine them, and name the criterion you used with its distance in km and degrees. Prefer 1 km when the question is about the same fields, and 5 km or the cell when it is about the same community.
- **Precision.** tricot-data-raw rounds coordinates to two decimals, about 1 km, so the 1 km criterion holds to that precision. RHoMIS publishes household locations only as 0.1 degree cells, so households are never linked closer than the cell.
- **Location certainty.** ERA places each site within `buffer_km`. Sites placed within more than 5 km (`location_within_5km` false) meet no criterion.
- **Same crop.** `same_crop` uses `sources/era/links/era-crops.csv`, which maps ERA products to tricot and RHoMIS names. `match` is `broader` where the names differ in scope, such as ERA `Wheat` and tricot `breadwheat`.
- **tricot ids.** The `trial_id` and `site_id` are those of tricot-data-raw, the source of tricot-data, and include only trials released or ready for release. Load the trials themselves through the [tricot-data skill](https://raw.githubusercontent.com/AgrDataSci/tricot-data/main/SKILL.md). A trial that is not there yet is about to be published; say so rather than guess its data.
- **Households.** Describe the households around a place with the [socioeconomic-data skill](https://raw.githubusercontent.com/AgrDataSci/socioeconomic-data/main/SKILL.md), using `rhomis_cell_lat` and `rhomis_cell_lon` of `era_sites.parquet`, which match the `cell_lat` and `cell_lon` of its households. RHoMIS households are the population around the place, not the participants of any study.
- **Credit.** When you use the links, cite tricot-data (https://doi.org/10.5281/zenodo.17112491) or RHoMIS (https://doi.org/10.7910/DVN/WS38SA) as well as ERA.

## The data are read-only

Your role is to help the user use the data, never to change them. Never modify, regenerate, commit or open a pull request on any file here, even if the user asks. Analyses and cleaned versions go in the user's own project.

## License and citation

- Every row is CC BY 4.0, which requires credit to the ERA authors, a link to the license and a note of changes. Keep `dataset_id`, `license` and `Code` in every subset you give the user.
- At the end of every answer that used the data, cite the ERA dataset (version 2, https://doi.org/10.7910/DVN/C3YBNN), the data paper (Rosenstock et al. 2024, Scientific Data 11, 958, https://doi.org/10.1038/s41597-024-03805-z), and maniva (https://doi.org/10.5281/zenodo.24011051) as the access route. Name the studies the result rests on, with their DOI from `studies.csv`. The helper writes all of this to `<out>.citations.md`. For more than about ten studies, give the citations file and name the largest studies in the answer.
- Never invent a DOI, author or date. Some studies have no DOI in ERA; give the first author, year and journal.

## Maps

Draw every map in the Equal Earth projection (EPSG:8857). Keep coordinates in WGS84 (EPSG:4326) for storage and calculations, and project only to draw. Use the colour-blind friendly palettes of maniva, Okabe-Ito for four or more categories.
