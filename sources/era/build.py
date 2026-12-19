# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas>=2.2", "pyarrow>=16"]
# ///
"""Build the ERA tables of agronomy-data from the Harvard Dataverse files.

ERA, Evidence for Resilient Agriculture, version 2.0
https://doi.org/10.7910/DVN/C3YBNN (CC BY 4.0)

Download the dataset from Dataverse ("Access Dataset", original format), unzip
it into one folder, then run

    uv run sources/era/build.py --input path/to/dataverse_files

It checks each file against the MD5 that Dataverse publishes, rebuilds the
compiled table as Parquet, writes the code tables and the bibliography as UTF-8
CSV, writes one row per study to catalogue/studies.csv, and records what it did
in catalogue/manifest.json. Then run sources/era/available.py.

What the rebuild does to the compiled table, and why
-----------------------------------------------------
`01a. ERA_Compiled_2025.csv` went through a spreadsheet set to a semicolon
locale before it was published. Each original line of the R export became one
quoted cell, was split again at any semicolon inside a text field, padded to 15
cells and written back with semicolons. Where a piece after such a semicolon
began with a quote mark, the spreadsheet read it as a quoted cell and dropped
two quote marks. A few text fields hold a line break, which spread their row
over several lines. 775 lines are cp1252 and the rest UTF-8.

The build reverses those steps and changes no value. A repaired row is accepted
only when it comes back with exactly the 139 columns of the header, and the
build stops if any row cannot be rebuilt that way. Column types follow the R
export, where text is always quoted. A column is text if any of its values was
quoted in the source, numbers otherwise, and TRUE/FALSE columns are logical.
So codes such as Outcode keep their exact spelling. Unquoted columns that hold
only ISO dates become dates; unquoted columns that hold other text stay text.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
DATASET_ID = "era-v2.0"
LICENSE = "CC-BY-4.0"
WIDTH = 139

# File name in the Dataverse download, MD5 published by Dataverse, name here
FILES = {
    "01a. ERA_Compiled_2025.csv": ("783736f0394a1ce7a3f4f13be96f136e", None),
    "02a. ERA_Bibliography.csv": ("d5d1b55154bbf4fc628cba719b33440c", "bibliography.csv"),
    "ERA_Compiled_Fields.csv": ("be93e725481a9d97e56dac51b2c7536a", "fields.csv"),
    "Practice_Codes.csv": ("7b141a20d793eacb68b718456d615dd8", "practice_codes.csv"),
    "Outcome_Codes.csv": ("1291541138929e19f5ed41e60083606f", "outcome_codes.csv"),
    "EU_Codes.csv": ("2519a9e370f0b4f7abd074f1536646b4", "product_codes.csv"),
    "ERA_Search_Terms.csv": ("ec80a016977bb33790bbc238047553fe", "search_terms.csv"),
}

ROW_START = re.compile(r'^"\d+,""')
FIELD = re.compile(r'"(?:[^"]|"")*"|[^,]*')
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

csv.field_size_limit(10**9)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode(b):
    """UTF-8 where valid, else cp1252. Returns the text and whether cp1252 was needed."""
    try:
        return b.decode("utf-8"), False
    except UnicodeDecodeError:
        return b.decode("cp1252"), True


def split_lines(b):
    return b.split(b"\r\n") if b"\r\n" in b else b.split(b"\n")


# ---------------------------------------------------------------- compiled table

def cells_of(line):
    cells = next(csv.reader(io.StringIO(line, newline=""), delimiter=";"))
    while cells and cells[-1] == "":
        cells.pop()
    return cells


def restore_quotes(cells):
    """Put back the two quote marks a spreadsheet drops when a piece starts with one.

    The original piece began with the closing quote of a text field that ended in
    a semicolon. The spreadsheet took that quote as opening a quoted cell, kept the
    text up to the next quote (the opening quote of the next text value) and dropped
    both. In what remains, the dropped opening quote sat at the start of the piece and
    the dropped second quote sat after the last comma ahead of the first remaining quote.
    """
    out, n = list(cells), 0
    for i in range(1, len(cells)):
        c = cells[i]
        if not c.startswith(","):
            continue
        q = c.find('"')
        head = c if q < 0 else c[:q]
        k = head.rfind(",")
        out[i] = '"' + c[: k + 1] + '"' + c[k + 1:]
        n += 1
    return out, n


def fields_with_quoting(text):
    """Split one CSV record into (value, was_quoted) pairs, line breaks inside quotes allowed."""
    out, pos = [], 0
    while True:
        m = FIELD.match(text, pos)
        tok = m.group(0)
        if tok.startswith('"'):
            out.append((tok[1:-1].replace('""', '"'), True))
        else:
            out.append((tok, False))
        pos = m.end()
        if pos >= len(text):
            break
        if text[pos] != ",":
            raise ValueError(f"unexpected character at {pos}: {text[pos:pos + 40]!r}")
        pos += 1
    return out


def rebuild_compiled(path):
    raw = split_lines(path.read_bytes())
    records, cur, cp1252 = [], None, 0
    for b in raw:
        line, was_cp = decode(b)
        cp1252 += was_cp
        if not line.strip(";").strip():
            continue
        if cur is None or ROW_START.match(line):
            cur = [line]
            records.append(cur)
        else:
            cur.append(line)

    log = {"lines_cp1252": cp1252, "rows_rejoined_at_semicolons": 0,
           "rows_with_quote_marks_restored": 0, "line_breaks_restored": 0}
    header, rows, quoted = None, [], None
    for rec in records:
        per_line = [cells_of(l) for l in rec]
        plain = "\n".join(";".join(c) for c in per_line)
        fixed_parts, n_fix = [], 0
        for c in per_line:
            f, n = restore_quotes(c)
            fixed_parts.append(";".join(f))
            n_fix += n
        got = None
        for text, repaired in ((plain, False), ("\n".join(fixed_parts), True)):
            try:
                fv = fields_with_quoting(text)
            except ValueError:
                continue
            if header is None or len(fv) == WIDTH:
                got, used_fix = fv, repaired
                break
        if got is None:
            sys.exit(f"Could not rebuild a row of the compiled table: {rec[0][:120]!r}")
        if header is None:
            header = [v for v, _ in got]
            header[0] = "row"
            if len(header) != WIDTH:
                sys.exit(f"Header has {len(header)} columns, expected {WIDTH}")
            quoted = [False] * WIDTH
            continue
        log["rows_rejoined_at_semicolons"] += any(len(c) > 1 for c in per_line)
        log["rows_with_quote_marks_restored"] += used_fix and n_fix > 0
        log["line_breaks_restored"] += len(rec) - 1
        rows.append([v for v, _ in got])
        for j, (_, q) in enumerate(got):
            if q:
                quoted[j] = True

    cols = list(zip(*rows))
    arrays, types = {}, {}
    for j, name in enumerate(header):
        vals = cols[j]
        if quoted[j]:
            arrays[name] = pa.array([None if v == "NA" else v for v in vals], pa.string())
            types[name] = "text"
            continue
        present = {v for v in vals if v not in ("NA", "")}
        if present <= {"TRUE", "FALSE"} and present:
            arrays[name] = pa.array([None if v in ("NA", "") else v == "TRUE" for v in vals], pa.bool_())
            types[name] = "logical"
            continue
        if present and all(ISO_DATE.fullmatch(v) for v in present):
            arrays[name] = pa.array([None if v in ("NA", "") else date.fromisoformat(v) for v in vals], pa.date32())
            types[name] = "date"
            continue
        num = pd.to_numeric(pd.Series(vals).replace({"NA": None, "": None}), errors="coerce")
        bad = pd.Series(vals)[num.isna() & ~pd.Series(vals).isin(["NA", ""])]
        if len(bad):
            # unquoted but not numbers (R writes dates and factors without quotes)
            arrays[name] = pa.array([None if v in ("NA", "") else v for v in vals], pa.string())
            types[name] = "text"
            log.setdefault("unquoted_text_columns", []).append(name)
            continue
        if num.dropna().mod(1).eq(0).all() and num.abs().max() < 2**53:
            arrays[name] = pa.array(num.astype("Int64"), pa.int64())
            types[name] = "integer"
        else:
            arrays[name] = pa.array(num, pa.float64())
            types[name] = "number"
    n = len(rows)
    table = pa.table({"dataset_id": pa.array([DATASET_ID] * n), "license": pa.array([LICENSE] * n), **arrays})
    log["rows"] = n
    log["columns"] = WIDTH
    return table, types, log


# ---------------------------------------------------------------- small tables

def read_small(path):
    lines, cp = [], 0
    for b in split_lines(path.read_bytes()):
        t, was_cp = decode(b)
        lines.append(t)
        cp += was_cp
    d = pd.read_csv(io.StringIO("\n".join(lines)), dtype=str, keep_default_na=False)
    d = d.loc[:, [c for c in d.columns if not (c.startswith("Unnamed:") and d[c].str.fullmatch(r"\d*").all())]]
    return d, cp


def join_unique(s, sep="; "):
    vals = sorted({v for v in s.dropna().astype(str) if v and v != "NA"})
    return sep.join(vals)


def studies_catalogue(table, bib):
    d = table.select(["Code", "Country", "ISO.3166.1.alpha.3", "Site.Type", "Site.Key", "Product.Simple",
                      "Theme", "PrName", "Out.Pillar", "Out.Ind", "M.Year.Start", "M.Year.End",
                      "Version", "Latitude", "Longitude"]).to_pandas()
    split = lambda s: s.dropna().str.split("-").explode()
    g = d.groupby("Code", sort=True)
    cat = pd.DataFrame({
        "study_code": list(g.groups),
        "n_observations": g.size().values,
        "n_sites": g["Site.Key"].nunique().values,
        "countries": g["Country"].agg(join_unique).values,
        "iso3": g["ISO.3166.1.alpha.3"].agg(join_unique).values,
        "site_types": g["Site.Type"].agg(join_unique).values,
        "products": g["Product.Simple"].agg(join_unique).values,
        "themes": g["Theme"].apply(lambda s: join_unique(split(s))).values,
        "practices": g["PrName"].apply(lambda s: join_unique(split(s))).values,
        "outcome_pillars": g["Out.Pillar"].agg(join_unique).values,
        "outcomes": g["Out.Ind"].agg(join_unique).values,
        "year_first": g["M.Year.Start"].min().values,
        "year_last": g[["M.Year.Start", "M.Year.End"]].max().max(axis=1).values,
        "extraction": g["Version"].agg(join_unique).values,
        "has_coordinates": g[["Latitude", "Longitude"]].apply(lambda x: x.notna().all(axis=1).any()).values,
    })
    b = bib.rename(columns={"Code": "study_code", "Author": "first_author", "Date": "year",
                            "Journal": "journal", "DOI": "doi"})
    b = b.drop_duplicates("study_code")
    cat = b[["study_code", "first_author", "year", "journal", "doi"]].merge(cat, on="study_code", how="right")
    for c in ("year_first", "year_last"):
        cat[c] = pd.to_numeric(cat[c], errors="coerce").astype("Int64")
    return cat


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="folder with the unzipped Dataverse files")
    a = ap.parse_args()
    src = Path(a.input)

    checks = {}
    for name, (want, _) in FILES.items():
        p = src / name
        if not p.exists():
            sys.exit(f"Missing {name} in {src}")
        got = md5(p)
        if got != want:
            sys.exit(f"{name} has MD5 {got}, Dataverse publishes {want}. Download the original files again.")
        checks[name] = got
    print("All source files match the Dataverse MD5 checksums.")

    table, types, log = rebuild_compiled(src / "01a. ERA_Compiled_2025.csv")
    out = HERE / "data" / "era_compiled.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, out, compression="zstd", compression_level=9)
    # the same table as gzipped CSV, for people who do not use Parquet (the plain CSV is too big for GitHub)
    table.to_pandas().to_csv(out.with_suffix(".csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})
    print(f"Wrote {out.relative_to(HERE.parents[1])} ({table.num_rows:,} rows, {out.stat().st_size / 1e6:.1f} MB)")

    catdir = HERE / "catalogue"
    catdir.mkdir(exist_ok=True)
    small_log = {}
    for name, (_, target) in FILES.items():
        if target is None:
            continue
        d, cp = read_small(src / name)
        d.to_csv(catdir / target, index=False)
        small_log[target] = {"source": name, "rows": len(d), "lines_cp1252": cp}
        if target == "bibliography.csv":
            bib = d
    pd.DataFrame({"column": list(types), "type": list(types.values())}).to_csv(catdir / "column_types.csv", index=False)

    cat = studies_catalogue(table, bib)
    cat.to_csv(catdir / "studies.csv", index=False)
    print(f"Wrote catalogue/studies.csv ({len(cat):,} studies)")

    manifest = {
        "dataset_id": DATASET_ID,
        "title": "Evidence for Resilient Agriculture Dataset",
        "version": "2.0",
        "doi": "10.7910/DVN/C3YBNN",
        "license": LICENSE,
        "source_md5": checks,
        "built": date.today().isoformat(),
        "compiled_table": {**log, "file": "sources/era/data/era_compiled.parquet",
                           "bytes": out.stat().st_size},
        "studies": len(cat),
        "small_tables": small_log,
    }
    (catdir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(log))


if __name__ == "__main__":
    main()
