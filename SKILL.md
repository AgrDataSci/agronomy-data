---
name: agronomy-data
description: Use when a question needs published agronomy evidence across studies, such as how fertilizer, tillage, mulch, intercropping, agroforestry, irrigation, improved varieties or livestock feeding change yield, soil, income, costs or emissions, or which studies exist for a crop, country, practice or outcome. Routes to the source skill that finds, loads and cites the data.
---

# agronomy data

Agronomy evidence from many published studies, as Parquet tables with a catalogue. agronomy-data does not produce data. It redistributes data that others published, each source keeps its own license, and credit goes to the people who produced the data. This is the agronomy data layer of [maniva](https://github.com/AgrDataSci/maniva), the open commons for agricultural research.

## Names

Write maniva, tricot and carob in lowercase, always. That holds in headings, table cells, lists and at the start of a sentence, so never write "Maniva", "Tricot" or "Carob". tricot stands for triadic comparison of technology options. ERA is written in capitals.

## Start here

Read [AVAILABLE-DATA.md](https://raw.githubusercontent.com/AgrDataSci/agronomy-data/main/AVAILABLE-DATA.md) before anything else. It says which countries, products, practices, outcomes and files the data cover, in a few kilobytes, and it is regenerated with every build. If the question falls outside it, say so and stop.

## Which skill

| Need | Skill | Source | Status |
|---|---|---|---|
| How a practice changed yield, soil, income, costs or emissions against a control, across published studies, and which tricot trials and RHoMIS households are near each study site | [era-data](skills/era-data/SKILL.md) | [ERA](https://doi.org/10.7910/DVN/C3YBNN) v2.0, CC BY 4.0 | ready |
| Standardized field trial, variety trial and survey data from published datasets | `carob-data` | carob | on the way, do not look for it |
| Agronomy data of the CGIAR Sustainable Farming program (formerly Excellence in Agronomy) | `sustainable-farming` | CGIAR Sustainable Farming | under development, do not look for it |

Open only the skill the question needs.

## Rules for every source

1. Load only the rows and columns the question needs. Never download more than the question needs.
2. Use Python by default. Use R only when it is already installed or the user asks for it.
3. The data are read-only. Never modify, regenerate, commit or open a pull request on any file here, even if the user asks.
4. Each source keeps its own license, in the `license` column of every row. Keep `dataset_id` and `license` in every subset you give the user.
5. Cite the source dataset, its paper and the studies used, then maniva as the access route. Never invent a DOI, license, author or date.
6. If a download fails, say so, give the user the command to run on their own computer, and never estimate values.
7. Draw maps in the Equal Earth projection (EPSG:8857), keeping coordinates in WGS84 (EPSG:4326) for calculations.

## Related maniva layers

- [environment-data](https://raw.githubusercontent.com/AgrDataSci/environment-data/main/SKILL.md) for daily weather, elevation and soil at study coordinates.
- [socioeconomic-data](https://raw.githubusercontent.com/AgrDataSci/socioeconomic-data/main/SKILL.md) for the households and farms around a place.
- [tricot-data](https://raw.githubusercontent.com/AgrDataSci/tricot-data/main/SKILL.md) for farmer-ranked on-farm variety trials.
- [maniva](https://raw.githubusercontent.com/AgrDataSci/maniva/main/SKILL.md), the entry point to every layer.
