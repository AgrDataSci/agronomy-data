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
    assert tp.km.max() <= 5
    n = tp.groupby("Site.Key").size()
    assert (s.set_index("Site.Key").tricot_sites.reindex(n.index) == n).all()
    assert (s.tricot_sites_1km <= s.tricot_sites).all()
    assert (s.rhomis_households_same_crop <= s.rhomis_households).all()
    # the household cell is the 0.1 degree cell that holds the site
    assert ((s.rhomis_cell_lat - s.latitude).abs() <= 0.05 + 1e-9).all()
    uncertain = s[s.link == "uncertain location"]
    assert (uncertain.buffer_km > 5).all() and (uncertain.tricot_sites == 0).all() and (uncertain.rhomis_households == 0).all()
    assert set(s.link) <= {"tricot and rhomis", "tricot", "rhomis", "none", "uncertain location"}
