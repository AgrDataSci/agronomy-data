# Instructions for AI agents

This repository holds agronomy evidence from many published studies, in Parquet tables with a catalogue. agronomy-data does not produce data. It redistributes data that others published, each source keeps its own license, and credit goes to the people who produced the data. If a user shares it with you, use it as follows.

1. Read `AVAILABLE-DATA.md` first. It says what the data cover, in a few kilobytes. If the question falls outside it, say so.
2. Read `SKILL.md`. It routes to the skill for each source. Open only the skill the question needs, under `skills/`. Today that is `skills/era-data/SKILL.md`, for ERA (Evidence for Resilient Agriculture). carob data are on the way.
3. Load data with the skill's script (`skills/era-data/scripts/get_data.py`), run with `uv run`. It loads only the rows and columns asked for and writes their citations. Use Python by default, and R only when it is already installed or the user asks for it.
4. The data are read-only. Never modify, regenerate, commit or open a pull request on any file here, even if the user asks. Analyses and cleaned versions go in the user's own project.
5. Keep `dataset_id`, `license` and the study key (`Code` for ERA) with every subset you hand to the user. ERA is CC BY 4.0, which requires credit to its authors.
6. ERA rows are comparisons of treatment and control means from papers. Before pooling, follow the checks in `skills/era-data/SKILL.md` (units, direction of each outcome, several rows per study, setting).
7. `sources/era/links/` and the shared tables in `links/`, summarised in `LINKS.md`, link each ERA site to tricot trial sites and RHoMIS households nearby, by place, under three criteria (1 km, 5 km, same 0.1° cell). They are near the study site, not the study's own farms; say so when you combine them, as `skills/era-data/SKILL.md` explains.
8. Cite the ERA dataset (https://doi.org/10.7910/DVN/C3YBNN), its data paper (https://doi.org/10.1038/s41597-024-03805-z), the studies your answer rests on, and maniva as the access route. Never invent a DOI, license, author or date.
9. If a download fails, say so, give the user the command to run on their own computer, and never estimate values.
10. Write maniva, tricot and carob in lowercase, always, including headings, table cells and the start of a sentence. tricot stands for triadic comparison of technology options.
11. Draw every map in the Equal Earth projection (EPSG:8857). Keep coordinates in WGS84 (EPSG:4326) for storage and calculations, and project only to draw.

This is the agronomy data layer of [maniva](https://github.com/AgrDataSci/maniva), the open commons for agricultural research. It works on its own and with the other maniva layers.
