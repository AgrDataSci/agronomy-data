# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pandas>=2.2", "pyarrow>=16", "scipy"]
# ///
"""Link every ERA site to on-farm trial sites of tricot and to RHoMIS households, by place.

    uv run sources/era/build-links.py --tricot ../tricot-data-raw/docs/trial-xy.csv \\
        --rhomis ../socioeconomic-data/data

An ERA site is one `Site.Key` of the ERA table, with ERA's `Latitude`, `Longitude` and
`Buffer` (the radius in metres within which ERA places the site). The rules follow
socioeconomic-data, so the two layers link the same way.

  tricot   trial sites of tricot-data-raw within 50 km, by trial_id and site_id. Only trials
           released or ready for release (status `release` in trial-xy.csv) are used; trials
           pending the data producer's approval and embargoed trials are left out.
  RHoMIS   households surveyed within 25 km, widened to 50 km when fewer than 30 are found,
           counted per 0.1 degree cell as socioeconomic-data publishes them.

An ERA site whose Buffer is larger than 50 km is not linked, because its place is less certain
than the linking radius. Distances are great-circle distances between ERA's coordinates and the
tricot site (rounded to two decimals in tricot-data-raw) or the centre of the RHoMIS cell.

"Same crop" uses sources/era/links/era-crops.csv, which maps ERA products to tricot and
RHoMIS crop names.

Writes, in sources/era/links/,
  era_sites.parquet          one row per ERA site, with its link group and counts
  era_tricot_sites.parquet   one row per ERA site and tricot trial site within 50 km
  era_rhomis_cells.parquet   one row per ERA site and RHoMIS cell within the radius
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
OUT = HERE / "links"
EARTH = 6371.0088
TRICOT_KM = 50
RADIUS, FALLBACK, MIN_HOUSEHOLDS = 25, 50, 30
MAX_BUFFER_KM = 50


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
    i, j, d = pairs_within(S[L], xyz(t.latitude, t.longitude), TRICOT_KM)
    i = L[i]
    tp = pd.DataFrame({"s": i, "Site.Key": sites["Site.Key"].values[i], "trial_id": t.trial_id.values[j],
                       "site_id": t.site_id.values[j], "tricot_crop": t.crop_name.values[j],
                       "trial_type": t.data_type.values[j], "km": d.round(1)})
    tp["same_crop"] = [c in tcrops.iat[s] for s, c in zip(tp.s, tp.tricot_crop)]
    by = tp.groupby("s")
    sites["tricot_trials"] = by.trial_id.nunique()
    sites["tricot_sites"] = by.size()
    sites["tricot_sites_25km"] = tp[tp.km <= 25].groupby("s").size()
    sites["tricot_sites_same_crop"] = tp[tp.same_crop].groupby("s").size()
    sites["tricot_crops"] = by.tricot_crop.agg(join_unique)
    sites["nearest_tricot_km"] = by.km.min()

    # ---- RHoMIS households, per 0.1 degree cell
    rdir = Path(a.rhomis)
    hh = pd.read_parquet(rdir / "rhomis_households.parquet",
                         columns=["id_unique", "id_proj", "year", "cell_lat", "cell_lon"]).dropna(subset=["cell_lat", "cell_lon"])
    cr = pd.read_parquet(rdir / "rhomis_crops.parquet", columns=["id_unique", "crop"])
    cells = hh.groupby(["cell_lat", "cell_lon"]).size().rename("households").reset_index()
    cells["cell"] = range(len(cells))
    hh = hh.merge(cells[["cell_lat", "cell_lon", "cell"]], on=["cell_lat", "cell_lon"])
    i, j, d = pairs_within(S[L], xyz(cells.cell_lat, cells.cell_lon), FALLBACK)
    i = L[i]
    rp = pd.DataFrame({"s": i, "cell": j, "km": d, "households": cells.households.values[j]})
    near = rp[rp.km <= RADIUS].groupby("s").households.sum().reindex(range(len(sites)), fill_value=0)
    radius = np.where(near >= MIN_HOUSEHOLDS, RADIUS, FALLBACK)
    rp = rp[rp.km <= radius[rp.s]]
    sites["rhomis_radius_km"] = pd.Series(radius).where(sites.index.isin(rp.s.unique()))
    sites["rhomis_households"] = rp.groupby("s").households.sum()
    # households that grow one of the site's products
    cell_of = hh.set_index("id_unique").cell
    crop_cells = cr.assign(cell=cr.id_unique.map(cell_of)).dropna(subset=["cell"])
    crop_cells["cell"] = crop_cells["cell"].astype(int)
    per = crop_cells.groupby(["cell", "crop"]).id_unique.nunique()
    long = rp[["s", "cell"]].merge(hh[["cell", "id_unique", "id_proj", "year"]], on="cell")
    meta = long.groupby("s").agg(rhomis_projects=("id_proj", "nunique"), rhomis_first_year=("year", "min"),
                                 rhomis_last_year=("year", "max"))
    sites = sites.join(meta)
    grow = crop_cells.merge(rp[["s", "cell"]], on="cell")
    grow = grow[[c in rcrops.iat[s] for s, c in zip(grow.s, grow.crop)]]
    sites["rhomis_households_same_crop"] = grow.groupby("s").id_unique.nunique()

    # ---- link groups
    for c in ("tricot_trials", "tricot_sites", "tricot_sites_25km", "tricot_sites_same_crop",
              "rhomis_households", "rhomis_households_same_crop"):
        sites[c] = sites[c].fillna(0).astype(int)
    for c in ("rhomis_radius_km", "rhomis_projects", "rhomis_first_year", "rhomis_last_year"):
        sites[c] = sites[c].astype("Int64")
    sites["enough_households"] = sites.rhomis_households >= MIN_HOUSEHOLDS
    has_t, has_r = sites.tricot_sites > 0, sites.rhomis_households > 0
    sites["link"] = np.select([~sites.linkable, has_t & has_r, has_t, has_r],
                              ["uncertain location", "tricot and rhomis", "tricot", "rhomis"], "none")
    cols = ["Site.Key", "latitude", "longitude", "buffer_km", "iso3", "studies", "observations", "products", "link",
            "tricot_trials", "tricot_sites", "tricot_sites_25km", "tricot_sites_same_crop", "tricot_crops",
            "nearest_tricot_km", "rhomis_radius_km", "rhomis_households", "enough_households",
            "rhomis_households_same_crop", "rhomis_projects", "rhomis_first_year", "rhomis_last_year"]
    OUT.mkdir(exist_ok=True)
    sites[cols].sort_values("Site.Key").to_parquet(OUT / "era_sites.parquet", index=False, compression="zstd")
    tp.drop(columns="s").sort_values(["Site.Key", "km", "trial_id", "site_id"]).to_parquet(
        OUT / "era_tricot_sites.parquet", index=False, compression="zstd")
    rc = rp.assign(**{"Site.Key": sites["Site.Key"].values[rp.s], "cell_lat": cells.cell_lat.values[rp.cell],
                      "cell_lon": cells.cell_lon.values[rp.cell], "km": rp.km.round(1)})
    rc[["Site.Key", "cell_lat", "cell_lon", "km", "households"]].sort_values(["Site.Key", "km"]).to_parquet(
        OUT / "era_rhomis_cells.parquet", index=False, compression="zstd")

    print(f"tricot trials {t.trial_id.nunique()} of {n_all} used, {len(t):,} sites with coordinates")
    print(sites.link.value_counts().to_string())
    print(f"pairs tricot {len(tp):,}, rhomis cells {len(rc):,}")
    for f in sorted(OUT.glob("*.parquet")):
        print(f.name, round(f.stat().st_size / 1e6, 2), "MB")


if __name__ == "__main__":
    main()
