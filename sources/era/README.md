# ERA in agronomy-data

[ERA, Evidence for Resilient Agriculture](https://doi.org/10.7910/DVN/C3YBNN) compiles the results of published agricultural studies, mostly from Africa. For each study it records how a treatment performed against its control, for one outcome at a time, with the practices compared, the product, the site and its environment. ERA is compiled by Todd S. Rosenstock, Peter R. Steward and colleagues at the Alliance of Bioversity International and CIAT and partner institutions, with support from the CGIAR Excellence in Agronomy initiative (now CGIAR Sustainable Farming).

This folder redistributes ERA version 2.0 for maniva. agronomy-data did not produce these data. Credit goes to the ERA authors, the license is ERA's (CC BY 4.0), and agronomy-data is only the access route.

## What the data are

One row is one comparison. `MeanC` is the control mean and `MeanT` the treatment mean, as reported in the paper, with `yi`, the log response ratio log(MeanT/MeanC). These are study-level means taken from published tables, figures and text, not plot records. `Code` identifies the study, `CID` and `TID` the control and treatment within it, and `DataLoc` where in the paper the values were found.

[`AVAILABLE-DATA.md`](../../AVAILABLE-DATA.md) summarises the coverage. [`catalogue/fields.csv`](catalogue/fields.csv) is ERA's own description of every column.

## What we changed

No value. The build changes the file format only, and adds two columns.

The compiled table on Dataverse (`01a. ERA_Compiled_2025.csv`, MD5 `783736f0394a1ce7a3f4f13be96f136e`) cannot be read as it stands. It went through a spreadsheet set to a semicolon locale before publication. Each line of the original R export became one quoted cell, was split again at any semicolon inside a text field, padded to 15 cells and written back with semicolons. [`build.py`](build.py) reverses this.

| Step | Rows | How it is checked |
|---|---:|---|
| Lines read as cp1252 instead of UTF-8 | 775 | Each line decodes on its own |
| Rows rejoined at a semicolon inside a text field | 18,234 | The row comes back with exactly 139 columns |
| Rows where two quote marks dropped by the spreadsheet were put back | 8 | The same, and every number parses |
| Line breaks inside a text field, restored as one newline | 32 | The row's pieces join to 139 columns |
| Rows that could not be rebuilt | 0 | The build stops if there is one |

Every number in the Parquet file equals the number written in the source text, checked for all 198,310 rows. Column types follow the R export, where text is always quoted. A column is text when any value was quoted, numeric otherwise, a date when it holds only ISO dates, and logical for TRUE/FALSE. So codes such as `Outcode` keep their spelling. [`catalogue/column_types.csv`](catalogue/column_types.csv) lists the type of each column. Empty text stays as an empty string, as in the source, and `NA` becomes a missing value.

The added columns are `dataset_id` (`era-v2.0`) and `license` (`CC-BY-4.0`), on every row, as in every agronomy-data table.

The small tables (field descriptions, practice, outcome and product codes, bibliography, search terms) are copied as UTF-8 CSV with the same rows and columns, dropping only the unnamed row-number column of the bibliography. `EU_Codes.csv` is renamed `product_codes.csv`, because EU stands for experimental unit, which is the product.

A later Dataverse version may read directly. If it does, `build.py` stops at the checksum and must be updated for the new files.

## Files

| File | What it holds |
|---|---|
| `data/era_compiled.parquet` | 198,310 observations, the 139 ERA columns plus `dataset_id` and `license` |
| `catalogue/studies.csv` | One row per study (2,916) with first author, year, journal, DOI, countries, products, practices, outcomes, settings, years, extraction round and observation count. Written from the data and the bibliography |
| `catalogue/fields.csv` | ERA's description of each column |
| `catalogue/column_types.csv` | Type of each column in the Parquet file |
| `catalogue/practice_codes.csv` | Practices, their themes and definitions |
| `catalogue/outcome_codes.csv` | Outcomes, their pillars and definitions, with `Sign` (`p` higher is better, `n` lower is better) and `Negative Values` |
| `catalogue/product_codes.csv` | Products (ERA's experimental units) and their hierarchy |
| `catalogue/bibliography.csv` | ERA's bibliography, first author, year, journal and DOI |
| `catalogue/search_terms.csv` | The literature searches ERA ran |
| `catalogue/manifest.json` | Source checksums, build date and the counts above |

ERA's four vignettes and the summary of its R pipeline are PDFs on [Dataverse](https://doi.org/10.7910/DVN/C3YBNN) and are not copied here. The ERA team's R packages, ERAg and ERAgON, are described there too.

## Links to tricot trials and RHoMIS households

[`build-links.py`](build-links.py) links every ERA site to the on-farm trial sites of tricot and to the RHoMIS households, by place, using the `trial_id` and `site_id` of tricot-data-raw and only trials released or ready for release. Links are kept within reach of the same community, not a place one or two hours away, under three criteria. A tricot trial site within 1 km (about 0.009 degree) of the ERA site, one within 5 km (about 0.045 degree), and the ERA site, a tricot trial site and RHoMIS households in the same 0.1 degree cell (about 11 km), the finest place RHoMIS publishes. ERA sites placed within more than 5 km (`Buffer`) meet no criterion. [`links/era-crops.csv`](links/era-crops.csv) matches ERA products to tricot and RHoMIS crop names for the "same crop" counts. The output tables are described in the [era-data skill](../../skills/era-data/SKILL.md), and [`readme-summary.py`](readme-summary.py) draws the map in the README from them.

## Rebuild

Download the dataset from Dataverse in original format, unzip it, then run these.

```
uv run sources/era/build.py --input path/to/dataverse_files
uv run sources/era/available.py
uv run sources/era/build-links.py --tricot ../tricot-data-raw/docs/trial-xy.csv --rhomis ../socioeconomic-data/data
uv run sources/era/readme-summary.py
```

## Credit

Cite the dataset and the data paper (see [DATA-LICENSES.md](../../DATA-LICENSES.md)), and the studies your result rests on. The loader in [`skills/era-data`](../../skills/era-data/SKILL.md) writes all three into a citations file.
