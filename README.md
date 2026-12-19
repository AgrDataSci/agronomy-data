<!-- badges: start -->
[![ProjStatus](https://www.repostatus.org/badges/latest/wip.svg)](https://www.repostatus.org/#wip)
[![Lifecycle](https://img.shields.io/badge/lifecycle-experimental-orange.svg)](https://lifecycle.r-lib.org/articles/stages.html#experimental)
[![Code license](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
[![Data license](https://img.shields.io/badge/data-CC%20BY%204.0-blue.svg)](DATA-LICENSES.md)
<!-- badges: end -->

<a href="https://github.com/AgrDataSci/maniva"><img src="docs/maniva-logo.svg" alt="Part of maniva" height="64" align="right"></a>

# Agronomy data for research. AI-ready access to published evidence on farming practices

> Kauê de Sousa, Marie-Angélique Laporte

What happened to yield, soil, income and emissions when farmers or researchers changed a practice, across thousands of published studies, ready for you or your AI assistant to use. agronomy-data does not produce data. It redistributes data that others published, credits the people who produced them, and keeps the license each source chose.

The first source is [ERA, Evidence for Resilient Agriculture](https://doi.org/10.7910/DVN/C3YBNN), compiled by Todd S. Rosenstock, Peter R. Steward and colleagues at the Alliance of Bioversity International and CIAT. It holds close to 200,000 treatment and control comparisons from 2,916 studies, mostly in Africa, on fertilizer, tillage, mulch, intercropping, agroforestry, water management, improved varieties, livestock feeding and more. carob data are on the way, and data of the CGIAR Sustainable Farming program (formerly Excellence in Agronomy) will follow.

This is the agronomy data layer of [maniva](https://github.com/AgrDataSci/maniva), the AgrDataSci open commons for agricultural research. It works on its own and with the other layers.

**AI assistants.** Read [`AGENTS.md`](AGENTS.md), then [`AVAILABLE-DATA.md`](AVAILABLE-DATA.md) and [`SKILL.md`](SKILL.md).

## Use it

You ask your AI assistant in your own words, and it finds the studies, loads the data and tells you which studies it used and how to cite them. You do not need to write or read any code. The [glossary](https://github.com/AgrDataSci/maniva/blob/main/GLOSSARY.md) explains words such as skill and layer.

1. Copy this link.
   ```text
   https://github.com/AgrDataSci/agronomy-data
   ```
2. Paste it into Claude or ChatGPT, on the website or the phone app.
3. Ask your question, for example "How much does mulching change maize yield in East Africa, and in how many studies?" The assistant answers with the size of the effect, the number of studies and observations behind it, and the citations.

maniva is tested with Claude and ChatGPT. Gemini and Copilot give weaker answers for now, and other assistants such as DeepSeek are untested. Tell us how it went through the [feedback form](https://forms.gle/iJqjqCWhWVify6mH6).

Before you ask, look at [what is available](AVAILABLE-DATA.md). The data are uneven. Maize and inorganic fertilizer studies make up a large share, and some countries have only a handful of studies.

| If you use | What happens |
|---|---|
| Claude or ChatGPT, on the website or the phone app | Paste the link. The assistant reads the instructions and loads the data it needs |
| An assistant installed on your computer for programming, such as Claude Code or Codex | The same, and it can run the helper script directly ([Install](#install)) |
| No AI assistant | Run the helper script in Python, or read the Parquet file in Python or R ([Install](#install)) |

**Status.** The repository is private while we prepare it, so the link works only for the team for now. agronomy-data uses the same kind of files as [tricot-data](https://github.com/AgrDataSci/tricot-data), which works in Claude and ChatGPT. We will test agronomy-data with both before it goes public.

---

*The rest of this page is for people who work with the files and code directly.*

## Sources

| Source | What it holds | License | Status |
|---|---|---|---|
| [ERA](sources/era/README.md) | Treatment and control comparisons from 2,916 published studies, version 2.0 | CC BY 4.0 | ready |
| carob | Standardized trial and survey data from published datasets | each dataset's own | on the way |
| [CGIAR Sustainable Farming](sources/sustainable-farming/README.md) | Agronomy data of the CGIAR Sustainable Farming program | to be decided | under development |

[`AVAILABLE-DATA.md`](AVAILABLE-DATA.md) summarises what the data cover, by country, product, practice, outcome, setting and extraction round, and lists the files. It is generated from the data at every build, so it always matches them.

## Files

| File | What it holds |
|---|---|
| [`AVAILABLE-DATA.md`](AVAILABLE-DATA.md) | What the data cover, for people and agents, regenerated at every build |
| [`sources/era/data/era_compiled.parquet`](sources/era/data/era_compiled.parquet) | The ERA observations, one comparison per row |
| [`sources/era/catalogue/studies.csv`](sources/era/catalogue/studies.csv) | One row per study with its first author, year, journal, DOI, countries, products, practices and outcomes |
| [`sources/era/catalogue/`](sources/era/catalogue) | ERA's field descriptions, code tables for practices, outcomes and products, bibliography and search terms |

Every row of the data carries `dataset_id` and `license`.

## Skills

| Skill | What it does | Status |
|---|---|---|
| [`era-data`](skills/era-data/SKILL.md) | Finds ERA studies by country, product, practice, outcome or setting, loads only the rows and columns needed, checks what can be pooled, and writes the citations | ready |
| `carob-data` | The same for carob data | on the way |
| `sustainable-farming` | The same for CGIAR Sustainable Farming data | under development |

## Install

Scripts need only [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (or `pip install uv`), which fetches Python and the packages on first run.

```
uv run skills/era-data/scripts/get_data.py --country Kenya --product Maize --practice Mulch --list
uv run skills/era-data/scripts/get_data.py --country Kenya --product Maize --practice Mulch \
    --outcome "Product Yield" --columns Country Site.Type Latitude Longitude Units MeanC MeanT yi \
    --out maize_mulch.parquet
```

The second command writes `maize_mulch.parquet` and `maize_mulch.citations.md`, which cites the ERA dataset, its data paper and every study used. While the repository is private, set `GITHUB_TOKEN` to a token with read access.

**Skills alone.** Link or copy `skills/era-data` into `~/.claude/skills/`, `~/.agents/skills/` or `~/.gemini/skills/`, or zip it to upload it to a chat app.

**R users.** Read the Parquet file with `nanoparquet::read_parquet()` or `arrow::read_parquet()`. The ERA team also maintains the R packages ERAg and ERAgON, described on [Dataverse](https://doi.org/10.7910/DVN/C3YBNN).

## How it is built

[`sources/era/build.py`](sources/era/build.py) rebuilds the tables from the files on Dataverse, after checking their checksums, and [`sources/era/available.py`](sources/era/available.py) writes `AVAILABLE-DATA.md`. The compiled table on Dataverse needs its file format repaired before it can be read. No value is changed, and [`sources/era/README.md`](sources/era/README.md) explains each step and how it is checked.

## Licenses

ERA is under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), and the `license` column on every row says so. CC BY requires credit to the ERA authors. When other sources join, each will keep its own license. Read [DATA-LICENSES.md](DATA-LICENSES.md) before you reuse or redistribute anything.

The code is under the [MIT license](LICENSE), with rights held by the International Plant Genetic Resources Institute (Bioversity International).

## Cite

Cite the ERA dataset and its data paper, and the studies your result rests on. agronomy-data is the access route and does not replace those citations. It has no DOI of its own on purpose, so that credit goes to the data authors.

> Rosenstock TS, Steward PR, Joshi N, Lamanna C, Namoi N, Akinleye A, Atieno E, Bell P, Champalle C, English W, Eyrich A-S, Gitau A, Kagwiria D, Kamau H, Madalinska A, Manda L, Mumo EM, Ombewa BVA, Poultouchidou A, Richards M, Shuck J, Ström H (2024). Evidence for Resilient Agriculture Dataset. Version 2. Harvard Dataverse. https://doi.org/10.7910/DVN/C3YBNN

> Rosenstock TS, Steward P, Joshi N, et al. (2024). Effects of changing farming practices in African agriculture. Scientific Data 11, 958. https://doi.org/10.1038/s41597-024-03805-z

To cite this repository, use [`CITATION.cff`](CITATION.cff). When you use agronomy-data through maniva, cite maniva too.

> de Sousa K, Laporte MA, Youngberg B, Cremaschi A, Chase R, Rouard M, Guignon V, van Etten J (2026). maniva. An open commons for agricultural research. https://doi.org/10.5281/zenodo.24011051
