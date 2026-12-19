"""Checks for sources/era/build-links.py and the link tables it wrote.
Run with: uv run --with pytest --with pandas --with pyarrow --with numpy --with scipy pytest tests"""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_links", ROOT / "sources" / "era" / "build-links.py")
bl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bl)
LINKS = ROOT / "sources" / "era" / "links"


def test_distances_on_the_great_circle():
    # one degree of latitude is about 111.2 km
    i, j, d = bl.pairs_within(bl.xyz([0.0], [36.0]), bl.xyz([1.0, 0.5, 3.0], [36.0, 36.0, 36.0]), 120)
    got = dict(zip(j, d))
    assert set(got) == {0, 1}
    assert abs(got[0] - 111.2) < 0.2 and abs(got[1] - 55.6) < 0.2


def test_link_tables_agree():
    s = pd.read_parquet(LINKS / "era_sites.parquet")
    tp = pd.read_parquet(LINKS / "era_tricot_sites.parquet")
    assert s["Site.Key"].is_unique
    assert (tp.within_5km | tp.same_cell).all() and tp[~tp.same_cell].km.max() <= 5 and tp.km.max() < 16
    assert (tp.km[tp.within_1km] <= 1).all() and ((tp.deg * 111.195 - tp.km).abs() < 0.02).all()
    n = tp[tp.within_5km].groupby("Site.Key").size()
    assert (s.set_index("Site.Key").tricot_sites_5km.reindex(n.index) == n).all()
    assert (s.tricot_sites_1km <= s.tricot_sites_5km).all()
    assert (s.tricot_1km <= s.tricot_5km).all()
    assert (s.tricot_rhomis_cell == ((s.tricot_sites_cell > 0) & (s.rhomis_households > 0))).all()
    assert (s.rhomis_households_same_crop <= s.rhomis_households).all()
    # the household cell is the 0.1 degree cell that holds the site
    assert ((s.rhomis_cell_lat - s.latitude).abs() <= 0.05 + 1e-9).all()
    uncertain = s[~s.location_within_5km]
    assert (uncertain.buffer_km > 5).all()
    assert not uncertain[["tricot_1km", "tricot_5km", "tricot_rhomis_cell"]].any().any() and (uncertain.rhomis_households == 0).all()
