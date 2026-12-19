"""Checks for the filters of skills/era-data/scripts/get_data.py.
Run with: uv run --with pytest --with pandas --with pyarrow --with requests pytest tests"""

import sys
from argparse import Namespace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "era-data" / "scripts"))

import pandas as pd  # noqa: E402
from get_data import select  # noqa: E402

D = pd.DataFrame({
    "Code": ["a", "b", "c", "d", "e"],
    "Country": ["Kenya", "Kenya..Tanzania", "Ivory Coast", "Brazil", None],
    "ISO.3166.1.alpha.3": ["KEN", "KEN..TZA", "CIV", "BRA", None],
    "Product.Simple": ["Maize", "Cowpea-Maize", "Pea", "Pigeon Pea", "Maize"],
    "PrName": ["Inorganic Fertilizer", "Intercropping-Inorganic Fertilizer", "Mulch", "Reduced Tillage", "Mulch"],
    "SubPrName": ["", "", "", "", ""],
    "Theme": ["Nutrient Management", "Crop Management-Nutrient Management", "Soil Management", "Soil Management", None],
    "Out.Pillar": ["Productivity", "Productivity", "Resilience", "Productivity", "Mitigation"],
    "Out.Ind": ["Product Yield", "Product Yield", "Soil Quality", "Non-Product Yield", "Emissions"],
    "Out.SubInd": ["Crop Yield", "Crop Yield", "Soil Organic Carbon", "Crop Residue Yield", "Nitrous Oxide Emissions"],
    "Site.Type": ["Farm", "Researcher Managed & On-farm", "Station", "Farm..Station", "Lab"],
    "M.Year.Start": [2001, 2010, 1990, 99999, None],
    "T.Descrip": ["60 kg N", "maize-cowpea with N", "grass mulch", "no till", "biochar"],
    "C.Descrip": ["0 kg N", "sole maize", "no mulch", "plough", "none"],
})


def args(**kw):
    base = dict(country=[], product=[], practice=[], subpractice=[], theme=[], outcome=[], pillar=[],
                setting=[], study=[], search=[], year_from=None, year_to=None)
    base.update(kw)
    return Namespace(**base)


def ids(**kw):
    return sorted(D.loc[select(D, args(**kw)), "Code"])


def test_country_by_name_iso_and_multi_country_rows():
    assert ids(country=["Kenya"]) == ["a", "b"]
    assert ids(country=["TZA"]) == ["b"]
    assert ids(country=["ivory coast"]) == ["c"]


def test_products_and_practices_match_whole_names_split_on_hyphen():
    assert ids(product=["Pea"]) == ["c"]          # not "Pigeon Pea"
    assert ids(product=["Maize"]) == ["a", "b", "e"]
    assert ids(practice=["Inorganic Fertilizer"]) == ["a", "b"]
    assert ids(theme=["Nutrient Management"]) == ["a", "b"]


def test_outcomes_are_not_split():
    assert ids(outcome=["Product Yield"]) == ["a", "b"]
    assert ids(outcome=["Non-Product Yield"]) == ["d"]
    assert ids(outcome=["Crop Yield"]) == ["a", "b"]


def test_setting_search_and_years():
    assert ids(setting=["farm"]) == ["a", "b", "d"]
    assert ids(search=["mulch"]) == ["c"]
    assert ids(year_from=2000, year_to=2050) == ["a", "b"]   # 99999 is not a year
    assert ids(pillar=["Mitigation"]) == ["e"]
