# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas>=2.2", "pyarrow>=16", "requests>=2.31"]
# ///
"""Find and load ERA observations from agronomy-data.

ERA, Evidence for Resilient Agriculture (v2.0, https://doi.org/10.7910/DVN/C3YBNN,
CC BY 4.0) compiles treatment and control comparisons from published studies.
This script filters the observations, keeps only the columns asked for, and
writes the data with a citations file next to it.

    # list what matches, write nothing
    uv run get_data.py --country Kenya Tanzania --product Maize --practice "Inorganic Fertilizer" --list

    # get the data
    uv run get_data.py --country Kenya --product Maize --practice "Inorganic Fertilizer" \\
        --outcome "Product Yield" \\
        --columns Code Country Site.Type Latitude Longitude M.Year T.Descrip C.Descrip Units MeanC MeanT yi \\
        --out maize_fert.parquet

Writes maize_fert.parquet (or .csv) and maize_fert.citations.md. Every row keeps
`dataset_id`, `license` and `Code`, the ERA study code.

While the repository is private, set GITHUB_TOKEN to a token with read access.
"""

import argparse
import io
import os
import re
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import requests

REPO = "AgrDataSci/agronomy-data"
DATA = "sources/era/data/era_compiled.parquet"
STUDIES = "sources/era/catalogue/studies.csv"
USER_AGENT = "agronomy-data era get_data.py (maniva)"

ERA_DATASET = (
    "Rosenstock TS, Steward PR, Joshi N, Lamanna C, Namoi N, Akinleye A, Atieno E, Bell P, Champalle C, English W, "
    "Eyrich A-S, Gitau A, Kagwiria D, Kamau H, Madalinska A, Manda L, Mumo EM, Ombewa BVA, Poultouchidou A, Richards M, "
    "Shuck J, Ström H (2024). Evidence for Resilient Agriculture Dataset. Version 2. Harvard Dataverse. "
    "https://doi.org/10.7910/DVN/C3YBNN. Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). "
    "Redistributed in agronomy-data as Parquet, with the file format and text encoding repaired and the columns "
    "dataset_id and license added. No values were changed."
)
ERA_PAPER = (
    "Rosenstock TS, Steward P, Joshi N, Lamanna C, Namoi N, Muller L, Akinleye AO, Atieno E, Bell P, Champalle C, "
    "English W, Eyrich A, Gitau A, Kagwiria D, Kamau H, Madalinska A, Manda L, McFatridge S, Mumo E, Nduah A, Ombewa B, "
    "Poultouchidou A, Rioux J, Richards M, Shuck J, Ström H, Tully K (2024). Effects of changing farming practices in "
    "African agriculture. Scientific Data 11, 958. https://doi.org/10.1038/s41597-024-03805-z"
)
MANIVA = ("de Sousa K, Laporte MA, Youngberg B, Cremaschi A, Chase R, Rouard M, Guignon V, van Etten J (2026). "
          "maniva. An open commons for agricultural research. https://doi.org/10.5281/zenodo.24011051")

FILTER_COLS = ["Code", "Country", "ISO.3166.1.alpha.3", "Product.Simple", "PrName", "SubPrName", "Theme",
               "Out.Pillar", "Out.Ind", "Out.SubInd", "Site.Type", "M.Year.Start", "T.Descrip", "C.Descrip"]
ALWAYS = ["dataset_id", "license", "Code"]


def session():
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        s.headers["Authorization"] = f"Bearer {tok}"
    return s


def local(rel):
    for p in Path(__file__).resolve().parents:
        f = p / rel
        if f.exists():
            return f
    return None


def fetch(s, rel, ref, cache):
    """Local checkout first, then raw GitHub, then the GitHub API (private repository)."""
    f = local(rel)
    if f:
        return f
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / f"{ref}-{Path(rel).name}"
    if out.exists():
        return out
    r = s.get(f"https://raw.githubusercontent.com/{REPO}/{ref}/{rel}", timeout=600)
    if r.status_code == 404 and "Authorization" in s.headers:
        r = s.get(f"https://api.github.com/repos/{REPO}/contents/{rel}?ref={ref}",
                  headers={"Accept": "application/vnd.github.raw"}, timeout=600)
    if r.status_code != 200:
        sys.exit(f"Could not download {rel} ({r.status_code}). If the repository is still private, set GITHUB_TOKEN.")
    out.write_bytes(r.content)
    return out


def parts(col, sep):
    """Lower-case value lists of an ERA cell. ERA joins products and practices with '-',
    and the countries of multi-country studies with '..'."""
    c = col.fillna("").str.lower()
    if sep == "..":
        c = c.str.replace("..", ".", regex=False)
        return c.str.split(".")
    return c.str.split(sep)


def has_any(col, values, sep=None):
    if not values:
        return pd.Series(True, index=col.index)
    want = {v.lower() for v in values}
    if sep is None:
        return col.fillna("").str.lower().isin(want)
    return parts(col, sep).map(lambda xs: any(x.strip() in want for x in xs))


def select(d, a):
    m = pd.Series(True, index=d.index)
    if a.country:
        m &= has_any(d["Country"], a.country, "..") | has_any(d["ISO.3166.1.alpha.3"], a.country, "..")
    m &= has_any(d["Product.Simple"], a.product, "-")
    m &= has_any(d["PrName"], a.practice, "-")
    m &= has_any(d["SubPrName"], a.subpractice, "-")
    m &= has_any(d["Theme"], a.theme, "-")
    if a.outcome:
        m &= has_any(d["Out.Ind"], a.outcome) | has_any(d["Out.SubInd"], a.outcome)
    m &= has_any(d["Out.Pillar"], a.pillar)
    if a.setting:
        pat = "|".join(re.escape(x.lower()) for x in a.setting)
        m &= d["Site.Type"].fillna("").str.lower().str.contains(pat, regex=True)
    if a.study:
        m &= d["Code"].isin(a.study)
    if a.search:
        text = (d["T.Descrip"].fillna("") + " " + d["C.Descrip"].fillna("")).str.lower()
        for w in a.search:
            m &= text.str.contains(re.escape(w.lower()), regex=True)
    y = pd.to_numeric(d["M.Year.Start"], errors="coerce")
    if a.year_from:
        m &= y >= a.year_from
    if a.year_to:
        m &= y <= a.year_to
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--country", nargs="*", default=[], help="country names as in ERA (e.g. Kenya 'Ivory Coast') or ISO3 codes")
    ap.add_argument("--product", nargs="*", default=[], help="products from Product.Simple, e.g. Maize 'Common Bean'")
    ap.add_argument("--practice", nargs="*", default=[], help="practices from PrName, e.g. 'Inorganic Fertilizer' Mulch")
    ap.add_argument("--subpractice", nargs="*", default=[], help="subpractices from SubPrName")
    ap.add_argument("--theme", nargs="*", default=[], help="practice themes, e.g. 'Soil Management'")
    ap.add_argument("--outcome", nargs="*", default=[], help="outcomes from Out.Ind or Out.SubInd, e.g. 'Product Yield'")
    ap.add_argument("--pillar", nargs="*", default=[], help="Productivity, Resilience or Mitigation")
    ap.add_argument("--setting", nargs="*", default=[], help="words in Site.Type, e.g. farm station")
    ap.add_argument("--study", nargs="*", default=[], help="ERA study codes (Code)")
    ap.add_argument("--search", nargs="*", default=[], help="words that must appear in the treatment or control description")
    ap.add_argument("--year-from", type=int, help="first measurement year (M.Year.Start)")
    ap.add_argument("--year-to", type=int, help="last measurement year (M.Year.Start)")
    ap.add_argument("--columns", nargs="*", default=[], help="columns to keep; dataset_id, license and Code are always kept")
    ap.add_argument("--list", action="store_true", help="only list what matches")
    ap.add_argument("--out", help="output file, .parquet or .csv")
    ap.add_argument("--ref", default="main", help="branch or tag to read from GitHub (default main)")
    ap.add_argument("--cache", default=str(Path.home() / ".cache" / "agronomy-data"))
    a = ap.parse_args()

    s = session()
    path = fetch(s, DATA, a.ref, Path(a.cache))
    d = pq.read_table(path, columns=FILTER_COLS).to_pandas()
    m = select(d, a)
    hit = d[m]
    if hit.empty:
        sys.exit("Nothing matches. Check spellings against AVAILABLE-DATA.md or the code tables in sources/era/catalogue/.")
    countries = parts(hit["Country"], "..").explode().str.strip()
    print(f"{len(hit):,} observations match, from {hit['Code'].nunique():,} studies in "
          f"{countries[countries != ''].nunique()} countries.")

    if a.list or not a.out:
        top = hit.groupby("Code").agg(observations=("Code", "size"), country=("Country", "first"),
                                     products=("Product.Simple", lambda x: "; ".join(sorted(set(x.dropna()))[:3])),
                                     outcomes=("Out.Ind", lambda x: "; ".join(sorted(set(x.dropna()))[:3])))
        top = top.sort_values("observations", ascending=False)
        print(top.head(40).to_string())
        if not a.out:
            print("\nAdd --out FILE to write the data.")
        return

    schema = pq.read_schema(path).names
    missing = [c for c in a.columns if c not in schema]
    if missing:
        print(f"Columns not in the table, skipped: {', '.join(missing)}")
    want = ALWAYS + [c for c in a.columns if c in schema and c not in ALWAYS] if a.columns else None
    t = pq.read_table(path, columns=want)
    out = t.to_pandas().loc[m.values].reset_index(drop=True)

    o = Path(a.out)
    out.to_csv(o, index=False) if o.suffix == ".csv" else out.to_parquet(o, index=False)

    cat = pd.read_csv(fetch(s, STUDIES, a.ref, Path(a.cache)), dtype=str, keep_default_na=False)
    used = cat[cat["study_code"].isin(out["Code"].unique())].copy()
    used["n"] = used["study_code"].map(out["Code"].value_counts())
    used = used.sort_values(["first_author", "year"])
    lines = [f"# Citations for {o.name}\n",
             f"{len(out):,} observations from {len(used):,} studies, all under CC BY 4.0 (column `license`).\n",
             "## Dataset\n", f"- {ERA_DATASET}",
             "\n## Data paper\n", f"- {ERA_PAPER}",
             "\n## Studies behind the observations\n",
             "ERA extracted these observations from the studies below. Cite those your result rests on.\n"]
    for r in used.itertuples():
        doi = f" https://doi.org/{r.doi}" if r.doi and not r.doi.startswith("http") else (f" {r.doi}" if r.doi else "")
        lines.append(f"- {r.first_author} ({r.year}). {r.journal}.{doi} ERA code {r.study_code}, {r.n} observations.")
    lines += ["\n## Access\n", f"- agronomy-data (https://github.com/{REPO}), the agronomy data layer of maniva. {MANIVA}"]
    cite = o.with_suffix("").as_posix() + ".citations.md"
    Path(cite).write_text("\n".join(lines) + "\n")
    print(f"\nWrote {o} ({len(out):,} rows, {out.shape[1]} columns) and {cite}")


if __name__ == "__main__":
    main()
