# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pandas>=2.2", "pyarrow>=16", "scipy"]
# ///
"""Link every ERA site to on-farm trial sites of tricot and to RHoMIS households, by place.

    uv run sources/era/build-links.py --tricot ../tricot-data-raw/docs/trial-xy.csv \\
        --rhomis ../socioeconomic-data/data

An ERA site is one `Site.Key` of the ERA table, with ERA's `Latitude`, `Longitude` and
`Buffer` (the radius in metres within which ERA places the site). Links are kept within reach
of the same community, under three criteria, each reported on its own.

  1 km     a tricot trial site within 1 km (about 0.009 degree) of the ERA site
  5 km     a tricot trial site within 5 km (about 0.045 degree) of the ERA site
  cell     the ERA site, a tricot trial site and RHoMIS households in the same 0.1 degree cell
           (about 11 km north to south, and 11 km times the cosine of the latitude east to west).
           RHoMIS publishes household locations only as these cells.

The 1 km criterion is part of the 5 km one, but the cell criterion is not nested in either: a
tricot site in the same cell can be up to about 15 km away, and a site 1 km away can sit across
a cell edge. Distances are great-circle distances, given in km and in degrees of arc
(km / 111.195). tricot-data-raw rounds coordinates to two decimals (about 1 km), which limits
the 1 km criterion to that precision.

tricot trial sites come from tricot-data-raw, by trial_id and site_id, and only trials released
or ready for release (status `release` in trial-xy.csv) are used; trials pending the data
producer's approval and embargoed trials are left out. An ERA site whose Buffer is larger than
5 km meets no criterion, because its place is less certain than the linking radius.

"Same crop" uses sources/era/links/era-crops.csv, which maps ERA products to tricot and
RHoMIS crop names.

Writes, in sources/era/links/,
  era_sites.parquet          one row per ERA site, with the three criteria and their counts
  era_tricot_sites.parquet   one row per ERA site and tricot trial site within 5 km or in the
                             same 0.1 degree cell, with the distance in km and degrees
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
OUT = HERE / "links"
SHARED = HERE.parents[1] / "links"  # cross-layer link tables in the shared maniva format
EARTH = 6371.0088
NEAR_KM, LOCAL_KM = 1, 5
CELL_DEG = 0.1
SEARCH_KM = 16  # farther than any two points of one 0.1 degree cell
KM_PER_DEG = EARTH * np.pi / 180  # 111.195 km per degree of arc
MIN_HOUSEHOLDS = 30
MAX_BUFFER_KM = 5


def cell_of(lat, lon):
    """The 0.1 degree cell of a point, as RHoMIS publishes household locations."""
    return (np.round(np.asarray(lat, float), 1).astype(str) + " "
            + np.round(np.asarray(lon, float), 1).astype(str))


def xyz(lat, lon):
    la, lo = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]


def chord(km):
    return 2 * np.sin(km / EARTH / 2)


def pairs_within(P, Q, km):
    """Index pairs (i in P, j in Q) within km on the great circle, with their distance."""
    near = cKDTree(Q).query_ball_point(P, chord(km))
    i = np.repeat(np.arange(len(P)), [len(v) for v in near])
    j = np.fromiter((x for v in near for x in v), int, count=len(i))
    d = 2 * EARTH * np.arcsin(np.clip(np.linalg.norm(P[i] - Q[j], axis=1) / 2, 0, 1))
    return i, j, d


def join_unique(s):
    return "; ".join(sorted({v for v in s.dropna().astype(str) if v}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tricot", required=True, help="docs/trial-xy.csv of tricot-data-raw")
    ap.add_argument("--rhomis", required=True, help="data/ folder of socioeconomic-data")
    a = ap.parse_args()

    era = pd.read_parquet(HERE / "data" / "era_compiled.parquet",
                          columns=["Code", "Site.Key", "Latitude", "Longitude", "Buffer",
                                   "ISO.3166.1.alpha.3", "Product.Simple"])
    xw = pd.read_csv(OUT / "era-crops.csv", keep_default_na=False)
    tri_of = {r.era_product: set(filter(None, r.tricot_crop.split(";"))) for r in xw.itertuples()}
    rho_of = {r.era_product: set(filter(None, r.rhomis_crop.split(";"))) for r in xw.itertuples()}

    # ---- ERA sites
    e = era.dropna(subset=["Site.Key", "Latitude", "Longitude"])
    prod = e[["Site.Key", "Product.Simple"]].dropna()
    prod = prod.assign(p=prod["Product.Simple"].str.split("-")).explode("p")
    prod["p"] = prod["p"].str.strip()
    site_products = prod.groupby("Site.Key")["p"].agg(lambda s: sorted(set(s) - {""}))
    g = e.groupby("Site.Key")
    sites = pd.DataFrame({
        "latitude": g["Latitude"].first(), "longitude": g["Longitude"].first(),
        "buffer_km": (g["Buffer"].first() / 1000).round(3),
        "iso3": g["ISO.3166.1.alpha.3"].agg(join_unique), "studies": g["Code"].nunique(),
        "observations": g.size(),
    }).reset_index()
    sites["products"] = sites["Site.Key"].map(site_products).map(lambda x: "; ".join(x) if isinstance(x, list) else "")
    tcrops = sites["Site.Key"].map(site_products).map(
        lambda x: set().union(*[tri_of.get(p, set()) for p in x]) if isinstance(x, list) else set())
    rcrops = sites["Site.Key"].map(site_products).map(
        lambda x: set().union(*[rho_of.get(p, set()) for p in x]) if isinstance(x, list) else set())
    sites["linkable"] = sites["buffer_km"].isna() | (sites["buffer_km"] <= MAX_BUFFER_KM)
    S = xyz(sites.latitude, sites.longitude)
    L = np.flatnonzero(sites.linkable.values)

    # ---- tricot trial sites
    t = pd.read_csv(a.tricot, dtype={"trial_id": str, "site_id": str})
    n_all = t.trial_id.nunique()
    t = t[(t.status == "release")].dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
    i, j, d = pairs_within(S[L], xyz(t.latitude, t.longitude), SEARCH_KM)
    i = L[i]
    site_cell_all = cell_of(sites.latitude, sites.longitude)
    tp = pd.DataFrame({"s": i, "Site.Key": sites["Site.Key"].values[i], "trial_id": t.trial_id.values[j],
                       "site_id": t.site_id.values[j], "tricot_crop": t.crop_name.values[j], "iso3": t.country.values[j],
                       "trial_type": t.data_type.values[j], "km": d.round(2), "deg": (d / KM_PER_DEG).round(4)})
    tp["within_1km"] = tp.km <= NEAR_KM
    tp["within_5km"] = tp.km <= LOCAL_KM
    tp["same_cell"] = site_cell_all[i] == cell_of(t.latitude.values[j], t.longitude.values[j])
    tp = tp[tp.within_5km | tp.same_cell].reset_index(drop=True)
    tp["same_crop"] = [c in tcrops.iat[s] for s, c in zip(tp.s, tp.tricot_crop)]
    for name, m in (("1km", tp.within_1km), ("5km", tp.within_5km), ("cell", tp.same_cell)):
        g5 = tp[m].groupby("s")
        sites[f"tricot_sites_{name}"] = g5.size()
        sites[f"tricot_trials_{name}"] = g5.trial_id.nunique()
        sites[f"tricot_sites_same_crop_{name}"] = tp[m & tp.same_crop].groupby("s").size()
    sites["tricot_crops_5km"] = tp[tp.within_5km].groupby("s").tricot_crop.agg(join_unique)
    nearest = tp.groupby("s").km.min()
    sites["nearest_tricot_km"] = nearest
    sites["nearest_tricot_deg"] = (nearest / KM_PER_DEG).round(4)

    # ---- RHoMIS households of the 0.1 degree cell that holds the ERA site
    rdir = Path(a.rhomis)
    hh = pd.read_parquet(rdir / "rhomis_households.parquet",
                         columns=["id_unique", "id_proj", "year", "cell_lat", "cell_lon"]).dropna(subset=["cell_lat", "cell_lon"])
    cr = pd.read_parquet(rdir / "rhomis_crops.parquet", columns=["id_unique", "crop"])
    hh["cell"] = cell_of(hh.cell_lat, hh.cell_lon)
    sites["rhomis_cell_lat"] = np.round(sites.latitude.astype(float), 1)
    sites["rhomis_cell_lon"] = np.round(sites.longitude.astype(float), 1)
    site_cell = pd.Series(site_cell_all, index=sites.index).where(sites.linkable)
    per_cell = hh.groupby("cell").agg(rhomis_households=("id_unique", "size"), rhomis_projects=("id_proj", "nunique"),
                                      rhomis_first_year=("year", "min"), rhomis_last_year=("year", "max"))
    for c in per_cell.columns:
        sites[c] = site_cell.map(per_cell[c])
    grow = cr.merge(hh[["id_unique", "cell"]], on="id_unique").groupby(["cell", "crop"]).id_unique.agg(set)
    same = []
    for i, k in enumerate(site_cell):
        ids = set()
        if isinstance(k, str):
            for c in rcrops.iat[i]:
                ids |= grow.get((k, c), set())
        same.append(len(ids))
    sites["rhomis_households_same_crop"] = same

    # ---- the three criteria
    counts = [f"tricot_{k}_{n}" for n in ("1km", "5km", "cell") for k in ("sites", "trials", "sites_same_crop")]
    for c in counts + ["rhomis_households", "rhomis_households_same_crop"]:
        sites[c] = sites[c].fillna(0).astype(int)
    for c in ("rhomis_projects", "rhomis_first_year", "rhomis_last_year"):
        sites[c] = sites[c].astype("Int64")
    sites["enough_households"] = sites.rhomis_households >= MIN_HOUSEHOLDS
    sites = sites.rename(columns={"linkable": "location_within_5km"})
    sites["tricot_1km"] = sites.tricot_sites_1km > 0
    sites["tricot_5km"] = sites.tricot_sites_5km > 0
    sites["tricot_rhomis_cell"] = (sites.tricot_sites_cell > 0) & (sites.rhomis_households > 0)
    cols = ["Site.Key", "latitude", "longitude", "buffer_km", "location_within_5km", "iso3", "studies", "observations",
            "products", "tricot_1km", "tricot_5km", "tricot_rhomis_cell", *counts, "tricot_crops_5km",
            "nearest_tricot_km", "nearest_tricot_deg", "rhomis_cell_lat", "rhomis_cell_lon", "rhomis_households",
            "enough_households", "rhomis_households_same_crop", "rhomis_projects", "rhomis_first_year", "rhomis_last_year"]
    OUT.mkdir(exist_ok=True)
    sites[cols].sort_values("Site.Key").to_parquet(OUT / "era_sites.parquet", index=False, compression="zstd")
    tp.drop(columns="s").sort_values(["Site.Key", "km", "trial_id", "site_id"]).to_parquet(
        OUT / "era_tricot_sites.parquet", index=False, compression="zstd")
    old = OUT / "era_rhomis_cells.parquet"
    if old.exists():
        old.unlink()
    for f in ("era_sites", "era_tricot_sites"):  # a CSV beside every Parquet table
        pd.read_parquet(OUT / f"{f}.parquet").to_csv(OUT / f"{f}.csv", index=False)

    # cross-layer link tables, shared maniva format (see LINKS.md)
    SHARED.mkdir(exist_ok=True)
    b = lambda x: x.map({True: "true", False: "false"})
    et = pd.DataFrame({
        "from_layer": "agronomy-data", "from_source": "era", "from_id": tp["Site.Key"],
        "to_layer": "tricot-data", "to_source": "tricot", "to_id": tp.site_id, "to_trial_id": tp.trial_id,
        "by_id": "", "within_1km": b(tp.within_1km), "within_5km": b(tp.within_5km), "same_cell": b(tp.same_cell),
        "km": tp.km, "deg": tp.deg, "same_crop": b(tp.same_crop), "crop": tp.tricot_crop, "iso3": tp.iso3, "households": "",
    }).sort_values(["from_id", "km", "to_id"])
    et.to_csv(SHARED / "era-tricot.csv", index=False)
    rs = sites[sites.rhomis_households > 0]
    er = pd.DataFrame({
        "from_layer": "agronomy-data", "from_source": "era", "from_id": rs["Site.Key"],
        "to_layer": "socioeconomic-data", "to_source": "rhomis",
        "to_id": rs.rhomis_cell_lat.map("{:.1f}".format) + " " + rs.rhomis_cell_lon.map("{:.1f}".format), "to_trial_id": "",
        "by_id": "", "within_1km": "", "within_5km": "", "same_cell": "true", "km": "", "deg": "",
        "same_crop": b(rs.rhomis_households_same_crop > 0), "crop": "", "iso3": rs.iso3, "households": rs.rhomis_households,
    }).sort_values("from_id")
    er.to_csv(SHARED / "era-rhomis.csv", index=False)

    print(f"tricot trials {t.trial_id.nunique()} of {n_all} used, {len(t):,} sites with coordinates")
    for c in ("location_within_5km", "tricot_1km", "tricot_5km", "tricot_rhomis_cell"):
        print(c, int(sites[c].sum()))
    print("rhomis households in the cell", int((sites.rhomis_households > 0).sum()))
    print(f"pairs tricot {len(tp):,}")
    for f in sorted(OUT.glob("*.parquet")):
        print(f.name, round(f.stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
