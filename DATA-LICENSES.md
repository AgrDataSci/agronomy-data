# Data licenses

agronomy-data does not produce data. It redistributes data that others published, and each source keeps the license its authors chose. This file explains what that means for you.

## Which licenses

| Source | License | What you may do | What you must do |
|---|---|---|---|
| ERA, Evidence for Resilient Agriculture, version 2.0 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Anything, for any purpose, including commercial use and redistribution | Credit the ERA authors, link the license, name the source and say that the data were changed |

The license comes from the ERA record on Harvard Dataverse ([doi:10.7910/DVN/C3YBNN](https://doi.org/10.7910/DVN/C3YBNN)), whose terms of use state CC BY 4.0 and ask users to cite the data. The `license` column of every row gives the SPDX identifier, `CC-BY-4.0`.

The link tables in `sources/era/links/` hold ERA site keys and coordinates (CC BY 4.0, from ERA), the trial and site ids of tricot-data (CC0 1.0), and counts of RHoMIS households per cell (RHoMIS, CC0 1.0, doi:10.7910/DVN/WS38SA). No tricot coordinate and no household record is copied here.

When carob data join, each carob dataset will keep its own license, and this file will list them.

## How to credit ERA

Cite the dataset.

> Rosenstock TS, Steward PR, Joshi N, Lamanna C, Namoi N, Akinleye A, Atieno E, Bell P, Champalle C, English W, Eyrich A-S, Gitau A, Kagwiria D, Kamau H, Madalinska A, Manda L, Mumo EM, Ombewa BVA, Poultouchidou A, Richards M, Shuck J, Ström H (2024). Evidence for Resilient Agriculture Dataset. Version 2. Harvard Dataverse. https://doi.org/10.7910/DVN/C3YBNN

Cite the data paper that describes it.

> Rosenstock TS, Steward P, Joshi N, Lamanna C, Namoi N, Muller L, Akinleye AO, Atieno E, Bell P, Champalle C, English W, Eyrich A, Gitau A, Kagwiria D, Kamau H, Madalinska A, Manda L, McFatridge S, Mumo E, Nduah A, Ombewa B, Poultouchidou A, Rioux J, Richards M, Shuck J, Ström H, Tully K (2024). Effects of changing farming practices in African agriculture. Scientific Data 11, 958. https://doi.org/10.1038/s41597-024-03805-z

ERA extracted its observations from published studies. Good scientific practice is to cite the studies your result rests on too. Their first author, year, journal and DOI are in `sources/era/catalogue/studies.csv`, and the helper script lists them for any subset.

## Changes made to the data

The compiled table on Dataverse was saved through a spreadsheet that split rows at semicolons and changed text encodings, so it cannot be read as published. agronomy-data repaired the file format, converted the text to UTF-8, wrote the table as Parquet and added the `dataset_id` and `license` columns. No value was edited. [`sources/era/README.md`](sources/era/README.md) lists every step and how it was checked. State these changes when you redistribute the data, as CC BY requires.

## Disclaimer

The ERA record states that the data are provided "as is", without warranty, and that users should check the data against the related publications. That applies here too.

## If you redistribute

Keep the `dataset_id`, `license` and `Code` columns with any subset you share, give the ERA citation, and say that the data were changed as above.

## Code

The code in this repository (`sources/*/build.py`, `sources/*/available.py`, `skills/*/scripts/`, tests) is under the [MIT license](LICENSE).

## Mistakes

If you find a value here that differs from the ERA files on Dataverse, open an issue. Errors in the values themselves belong to ERA, through the contact on its Dataverse record.
