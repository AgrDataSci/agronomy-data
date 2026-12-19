# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib", "numpy", "pandas>=2.2", "pyarrow>=16"]
# ///
"""Draws docs/coverage-map.png and rewrites the "At a glance" block of README.md from the ERA
tables and the links, so the map and the numbers always match the data.

    uv run sources/era/readme-summary.py

Run it after sources/era/build-links.py. The map is in the Equal Earth projection (EPSG:8857),
computed here from its published formula. Country outlines are Natural Earth 1:50m (public
domain), kept in raw/ after the first run."""

import json
import urllib.request
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BORDERS = ROOT / "raw" / "ne_50m_countries.geojson"
BORDERS_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
# One colour per product across maniva maps (Okabe-Ito): RHoMIS blue #0072b2, ERA sky blue, tricot vermillion.
SKYBLUE, VERMILLION, BLACK, YELLOW = "#56b4e9", "#d55e00", "#000000", "#f0e442"
# Okabe-Ito colours, each with its own shape. Every pair of marker colours stays at least 30 CAM02-UCS units apart
# under simulated deuteranopia, protanopia and tritanopia. Sky blue for ERA keeps it apart from RHoMIS blue in other
# maniva maps (at least 22 units under every simulation).


def eqearth(lon, lat):
    """Equal Earth forward projection, unit sphere (Savric, Patterson and Jenny 2018)."""
    a1, a2, a3, a4, m = 1.340264, -0.081106, 0.000893, 0.003796, np.sqrt(3) / 2
    lam, phi = np.radians(np.asarray(lon, float)), np.radians(np.asarray(lat, float))
    t = np.arcsin(m * np.sin(phi))
    x = lam * np.cos(t) / (m * (a1 + 3 * a2 * t**2 + t**6 * (7 * a3 + 9 * a4 * t**2)))
    return x, t * (a1 + a2 * t**2 + t**6 * (a3 + a4 * t**2))


def n(x):
    return f"{int(x):,}"


def table(df, right=()):
    head = "| " + " | ".join(df.columns) + " |"
    rule = "|" + "|".join("---:" if c in right else "---" for c in df.columns) + "|"
    return "\n".join([head, rule, *["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]])


def cells(lat, lon, weight=None, step=0.5):
    d = pd.DataFrame({"la": (np.asarray(lat) / step).round() * step, "lo": (np.asarray(lon) / step).round() * step,
                      "w": 1 if weight is None else np.asarray(weight)})
    return d.groupby(["la", "lo"]).w.sum().rename("n").reset_index()


def area(count):
    return 6 + 3.2 * np.sqrt(count)  # marker area in points squared


era = pd.read_parquet(HERE / "data" / "era_compiled.parquet", columns=["Code", "Site.Key", "Product.Simple"])
s = pd.read_parquet(HERE / "links" / "era_sites.parquet")
tp = pd.read_parquet(HERE / "links" / "era_tricot_sites.parquet")

# ---- map -----------------------------------------------------------------------------------
if not BORDERS.exists():
    BORDERS.parent.mkdir(exist_ok=True)
    urllib.request.urlretrieve(BORDERS_URL, BORDERS)
world = json.loads(BORDERS.read_text())
plt.rcParams.update({"font.family": "DejaVu Sans", "savefig.dpi": 200})
fig = plt.figure(figsize=(36 / 2.54, 20 / 2.54))
ax = fig.add_axes([0.01, 0.17, 0.98, 0.82])
lat = np.linspace(-90, 90, 361)
xr, yr = eqearth(np.full(361, 180.0), lat)
xl, yl = eqearth(np.full(361, -180.0), lat[::-1])
ring = np.column_stack([np.r_[xr, xl], np.r_[yr, yl]])
ax.add_patch(plt.Polygon(ring, closed=True, facecolor="white", edgecolor="#4d4d4d", linewidth=0.6, zorder=0))
for lon0 in range(-150, 181, 30):
    x, y = eqearth(np.full(181, lon0), np.linspace(-90, 90, 181))
    ax.plot(x, y, color="#d9d9d9", linewidth=0.3, zorder=1)
for lat0 in range(-60, 61, 30):
    x, y = eqearth(np.linspace(-180, 180, 361), np.full(361, lat0))
    ax.plot(x, y, color="#d9d9d9", linewidth=0.3, zorder=1)
polys = []
for f in world["features"]:
    g = f["geometry"]
    for poly in g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]:
        r = np.array(poly[0])
        polys.append(np.column_stack(eqearth(r[:, 0], r[:, 1])))
ax.add_collection(PolyCollection(polys, facecolor="#f7f7f7", edgecolor="#4d4d4d", linewidth=0.3, zorder=2))

c = cells(s.latitude, s.longitude, s.observations)
x, y = eqearth(c.lo, c.la)
ax.scatter(x, y, s=area(c.n), color=SKYBLUE, alpha=0.6, edgecolor="black", linewidth=0.25, zorder=3)
# the three criteria, drawn at the ERA site (tricot coordinates are not published here)
for col, marker, size, colour, edge, z in (("tricot_5km", "^", 40, BLACK, "white", 5), ("tricot_1km", "D", 34, VERMILLION, "black", 6),
                                          ("tricot_rhomis_cell", "s", 10, YELLOW, "black", 7)):
    c = cells(s.loc[s[col], "latitude"], s.loc[s[col], "longitude"])
    x, y = eqearth(c.lo, c.la)
    ax.scatter(x, y, s=size, marker=marker, facecolor=colour, edgecolor=edge, linewidth=0.5, zorder=z)
pad = 0.02
ax.set_xlim(ring[:, 0].min() - pad, ring[:, 0].max() + pad)
ax.set_ylim(ring[:, 1].min() - pad, ring[:, 1].max() + pad)
ax.set_aspect("equal")
ax.axis("off")
handles = [Line2D([], [], marker="o", linestyle="", markerfacecolor=SKYBLUE, alpha=0.6, markeredgecolor="black", markeredgewidth=0.4,
                  markersize=1.6 * np.sqrt(area(k)), label=f"{n(k)} ERA observations") for k in (10, 100, 1000)]
for col, marker, size, colour, label in (
        ("tricot_1km", "D", 8, VERMILLION, "tricot trial within 1 km (0.009°)"),
        ("tricot_5km", "^", 8, BLACK, "tricot trial within 5 km (0.045°)"),
        ("tricot_rhomis_cell", "s", 8, YELLOW, "tricot trial and RHoMIS households in the same 0.1° cell (about 11 km)")):
    handles.append(Line2D([], [], marker=marker, linestyle="", markerfacecolor=colour, markeredgecolor="black", markeredgewidth=0.6,
                          markersize=size, label=f"{label}, {n(s[col].sum())} ERA sites"))
fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.04), ncol=2, frameon=False, fontsize=12, handletextpad=0.5, columnspacing=1.8)
fig.text(0.5, 0.02, f"{n(len(era))} ERA observations at {n(len(s))} sites. Each mark is a cell of 0.5 degree. Equal Earth projection.",
         ha="center", fontsize=11, color="#4d4d4d")
(ROOT / "docs").mkdir(exist_ok=True)
fig.savefig(ROOT / "docs" / "coverage-map.png", facecolor="white")
plt.close(fig)

# ---- tables --------------------------------------------------------------------------------
e = era.merge(s, on="Site.Key", how="left")
crit = [
    ("tricot_1km", "1 km", "about 0.009°", "A tricot trial site within 1 km of the ERA site", "tricot_sites_1km", "tricot_trials_1km", "tricot_sites_same_crop_1km"),
    ("tricot_5km", "5 km", "about 0.045°", "A tricot trial site within 5 km of the ERA site", "tricot_sites_5km", "tricot_trials_5km", "tricot_sites_same_crop_5km"),
    ("tricot_rhomis_cell", "same 0.1° cell", "about 11 km", "The ERA site, a tricot trial site and RHoMIS households in the same 0.1 degree cell",
     "tricot_sites_cell", "tricot_trials_cell", "tricot_sites_same_crop_cell"),
]
rows = []
for col, dist, deg, how, nsites, ntrials, nsame in crit:
    g, ge = s[s[col]], e[e[col].fillna(False).astype(bool)]
    rows.append({"criterion": dist, "in degrees or km": deg, "how": how, "ERA sites": n(len(g)), "ERA studies": n(ge.Code.nunique()),
                 "ERA observations": n(len(ge)), "tricot trials": n(tp.loc[tp["Site.Key"].isin(g["Site.Key"]) & {"tricot_1km": tp.within_1km, "tricot_5km": tp.within_5km, "tricot_rhomis_cell": tp.same_cell}[col], "trial_id"].nunique()),
                 "ERA sites with a trial of the same crop": n((g[nsame] > 0).sum())})
grp = pd.DataFrame(rows)
no_xy = era["Site.Key"].isna() | ~era["Site.Key"].isin(s["Site.Key"])
tri = s[s.tricot_5km]
prod = era.assign(p=era["Product.Simple"].str.split("-")).explode("p").dropna(subset=["p"])
prod["p"] = prod["p"].str.strip()
xw = pd.read_csv(HERE / "links" / "era-crops.csv", keep_default_na=False)
tri_of = {r.era_product: set(filter(None, r.tricot_crop.split(";"))) for r in xw.itertuples()}
near_crops = tp[tp.within_5km].groupby("Site.Key").tricot_crop.agg(set)
prod = prod[prod.p.isin(tri_of) & prod["Site.Key"].isin(near_crops.index)]
prod = prod[[bool(tri_of[p] & near_crops[k]) for p, k in zip(prod.p, prod["Site.Key"])]]
top = (prod.groupby("p").agg(studies=("Code", "nunique"), observations=("Code", "size"))
       .sort_values("observations", ascending=False).head(10).reset_index())
top["tricot crop"] = top.p.map(xw.set_index("era_product").tricot_crop).str.replace(";", ", ")
top = top.rename(columns={"p": "ERA product", "studies": "ERA studies", "observations": "ERA observations"})
top["ERA studies"], top["ERA observations"] = top["ERA studies"].map(n), top["ERA observations"].map(n)
top = top[["ERA product", "tricot crop", "ERA studies", "ERA observations"]]

block = f"""<!-- summary:start -->
## At a glance

![World map in the Equal Earth projection. Sky blue circles show where the {n(len(era))} ERA observations come from, at {n(len(s))} sites, mostly in Africa, with larger circles for more observations. Vermillion diamonds mark ERA sites with a tricot trial within 1 km, black triangles those with one within 5 km, and yellow squares those that share a 0.1 degree cell with a tricot trial site and RHoMIS households. The linked sites lie mostly in West Africa, Ethiopia, Kenya, Uganda and Tanzania, with a few in Southern Africa, Madagascar and India.](docs/coverage-map.png)

**Where.** {n(len(era))} observations from {n(era.Code.nunique())} studies, at {n(len(s))} sites with coordinates. The sky blue circles are ERA.

**Linked to tricot trials and households.** Every ERA site is matched by place to the tricot trial sites of [tricot-data](https://github.com/AgrDataSci/tricot-data) and to the households of the [RHoMIS](https://doi.org/10.7910/DVN/WS38SA) survey in [socioeconomic-data](https://github.com/AgrDataSci/socioeconomic-data), under three criteria that keep the links within reach of the same community.

{table(grp, ["ERA sites", "ERA studies", "ERA observations", "tricot trials", "ERA sites with a trial of the same crop"])}

Distances are great-circle distances, in km and in degrees of arc (1° is about 111 km). A 0.1° cell is about 11 km from north to south and a little less from east to west away from the equator. The criteria are reported separately, because the cell is not nested in the distances: a tricot site in the same cell can be up to about 15 km away, and one 1 km away can sit across a cell edge. RHoMIS publishes household locations only as 0.1° cells, so households are never linked closer than that. {n((s.rhomis_households > 0).sum())} ERA sites have RHoMIS households in their cell, with or without a trial, and {n((s.rhomis_households_same_crop > 0).sum())} of them have households that grow one of the site's products. {n((~s.location_within_5km).sum())} ERA sites are placed by ERA within more than 5 km and meet no criterion, and {n(no_xy.sum())} observations have no site coordinates. The nearest tricot trial site is a median {tri.nearest_tricot_km.median():.1f} km ({tri.nearest_tricot_deg.median():.3f}°) from the ERA sites that have one within 5 km. The trial and site ids are those of tricot-data-raw, which tricot-data is about to publish.

**Same crop, side by side.** The ERA products with the most observations within 5 km of a tricot trial of the same crop.

{table(top, ["ERA studies", "ERA observations"])}

ERA gives the effect of a practice against a control; tricot gives how farmers ranked varieties nearby; RHoMIS gives who farms around the place. [`sources/era/links/`](sources/era/links) holds the links, and the [era-data skill](skills/era-data/SKILL.md) explains how to use them.
<!-- summary:end -->"""

readme_path = ROOT / "README.md"
readme = readme_path.read_text()
if "<!-- summary:start -->" in readme:
    a, b = readme.index("<!-- summary:start -->"), readme.index("<!-- summary:end -->") + len("<!-- summary:end -->")
    readme = readme[:a] + block + readme[b:]
else:
    mark = "\n---\n\n*The rest of this page"
    assert mark in readme
    readme = readme.replace(mark, "\n" + block + "\n" + mark, 1)
readme_path.write_text(readme)
print(block)
