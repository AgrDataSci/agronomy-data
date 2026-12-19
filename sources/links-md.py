# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas>=2.2"]
# ///
"""Write LINKS.md from the cross-layer link tables in links/.

    uv run <path to this script>

The same script lives in every maniva data layer that links to another one, so LINKS.md reads
the same everywhere. Each file in links/ is one CSV in the shared maniva link format, described
on the page itself. Run it after the link tables are rebuilt."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1] if Path(__file__).resolve().parent.name in ("script", "sources") else Path.cwd()
LINKS = ROOT / "links"

LAYER = {
    "tricot-data": "https://github.com/AgrDataSci/tricot-data",
    "agronomy-data": "https://github.com/AgrDataSci/agronomy-data",
    "socioeconomic-data": "https://github.com/AgrDataSci/socioeconomic-data",
}
OWNED = [
    ("agronomy-data", "era", "tricot-data", "tricot", "1 km, 5 km and the same 0.1° cell"),
    ("agronomy-data", "era", "socioeconomic-data", "rhomis", "the same 0.1° cell"),
    ("socioeconomic-data", "rhomis", "tricot-data", "tricot", "the same 0.1° cell"),
    ("socioeconomic-data", "tricot-linked", "tricot-data", "tricot", "household id (trial participants)"),
]
CRITERIA = [
    ("by_id", "Household id", "The household took part in the trial and was surveyed"),
    ("within_1km", "1 km", "Within 1 km, about 0.009 degree"),
    ("within_5km", "5 km", "Within 5 km, about 0.045 degree"),
    ("same_cell", "Same 0.1° cell", "In the same 0.1 degree cell, about 11 km"),
]
DIAGRAM = """```mermaid
flowchart LR
  T["tricot-data<br/>on-farm trials<br/>trial_id, site_id"]
  A["agronomy-data<br/>ERA studies<br/>Site.Key"]
  S["socioeconomic-data<br/>RHoMIS households<br/>0.1° cell, household id"]
  A -- "tricot site within 1 km or 5 km,<br/>or in the same 0.1° cell" --> T
  A -- "RHoMIS households in<br/>the same 0.1° cell" --> S
  S -- "same 0.1° cell, or the trial<br/>participant's own household" --> T
```"""


def n(x):
    return f"{int(x):,}"


def table(df, right=()):
    head = "| " + " | ".join(df.columns) + " |"
    rule = "|" + "|".join("---:" if c in right else "---" for c in df.columns) + "|"
    return "\n".join([head, rule, *["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]])


def truthy(s):
    return s.astype(str).str.lower().isin(["true", "1"])


def main():
    here = ROOT.name
    files = sorted(LINKS.glob("*.csv"))
    parts = [
        "# Links to other maniva layers",
        "",
        "*Written by `links-md.py` from the tables in [`links/`](links). Do not edit by hand.*",
        "",
        "maniva joins its data layers by place and, where people took part in both, by household. "
        "Every link table in every layer has the same columns, so a person or an AI assistant reading one "
        "layer finds the others. The rules are the same everywhere, so two layers never disagree on what is near.",
        "",
        DIAGRAM,
        "",
        "## The rules",
        "",
        table(pd.DataFrame([(lab, how) for _, lab, how in CRITERIA], columns=["criterion", "meaning"])),
        "",
        "Distances are great-circle distances, in km (`km`) and in degrees of arc (`deg`, km / 111.195). "
        "A 0.1° cell is about 11 km from north to south and a little less from east to west away from the equator. "
        "The 1 km criterion is part of the 5 km one, but the cell is not nested in either. Two points in one cell "
        "can be up to about 15 km apart, and two points 1 km apart can sit in neighbouring cells. RHoMIS publishes "
        "household locations only as 0.1° cells, so links to households are never closer than the cell. tricot-data "
        "rounds site coordinates to about 1 km. A link means near, never the same farm, except a household id link.",
        "",
        "## Who holds which link",
        "",
        "Each link is stored once, in the layer that derives it. tricot-data holds none. It is the anchor that the "
        "others point to, through `trial_id` and `site_id`.",
        "",
        table(pd.DataFrame([(f"[{f}]({LAYER[f]})" + (" (this repository)" if f == here else ""), fs, f"[{t}]({LAYER[t]})", ts, how)
                            for f, fs, t, ts, how in OWNED],
                           columns=["held in", "from", "to", "of", "criteria"])),
        "",
        "## The link tables here",
        "",
    ]
    if not files:
        parts.append("None yet.")
    for f in files:
        d = pd.read_csv(f, dtype=str, keep_default_na=False)
        crit = []
        for col, lab, _ in CRITERIA:
            if col in d and truthy(d[col]).any():
                m = truthy(d[col])
                crit.append({"criterion": lab, "links": n(m.sum()), "from": n(d.loc[m, "from_id"].nunique()),
                             "to": n(d.loc[m, "to_id"].nunique()),
                             "trials": n(d.loc[m, "to_trial_id"].replace("", pd.NA).dropna().nunique()) if d.to_trial_id.ne("").any() else "",
                             "same crop": n((m & truthy(d.get("same_crop", pd.Series("", index=d.index)))).sum())})
        fl, fs = d.from_layer.iat[0], d.from_source.iat[0]
        tl, tsrc = d.to_layer.iat[0], d.to_source.iat[0]
        parts += [f"### [`links/{f.name}`](links/{f.name})", "",
                  f"From {fs} in {fl} to {tsrc} in [{tl}]({LAYER.get(tl, '')}). {n(len(d))} rows.", "",
                  table(pd.DataFrame(crit), ["links", "from", "to", "trials", "same crop"]), ""]
        if "iso3" in d and d.iso3.ne("").any():
            top = d[d.iso3 != ""].groupby("iso3").agg(links=("to_id", "size"), sites=("to_id", "nunique")).sort_values("links", ascending=False).head(10).reset_index()
            top["links"], top["sites"] = top["links"].map(n), top["sites"].map(n)
            parts += ["Countries with the most links.", "", table(top.rename(columns={"iso3": "country", "sites": "distinct targets"}), ["links", "distinct targets"]), ""]
    parts += [
        "## Columns of every link table",
        "",
        table(pd.DataFrame([
            ("from_layer, from_source, from_id", "The record that links, its layer and source, and its key (an ERA `Site.Key`, a RHoMIS cell as `lat lon`, a household id)"),
            ("to_layer, to_source, to_id", "The record it links to. For tricot-data, `to_id` is the `site_id`"),
            ("to_trial_id", "For tricot-data, the `trial_id` of the site"),
            ("by_id, within_1km, within_5km, same_cell", "Which criteria the pair meets, `true` or `false`. Empty where a criterion does not apply"),
            ("km, deg", "Great-circle distance in km and degrees. Empty for links by cell or id, where no point distance exists"),
            ("same_crop", "Whether the two records concern the same crop, through the crop names of the layer"),
            ("crop, iso3", "Crop and country of the target"),
            ("households", "For RHoMIS cells, the number of households surveyed in the cell"),
        ], columns=["column", "meaning"])),
        "",
        "The CSV files are UTF-8, comma separated, with text in double quotes where needed. GitHub shows the smaller "
        "ones as a table in the browser.",
        "",
    ]
    (ROOT / "LINKS.md").write_text("\n".join(parts))
    print(f"Wrote LINKS.md from {len(files)} link tables")


if __name__ == "__main__":
    main()
