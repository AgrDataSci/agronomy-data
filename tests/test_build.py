"""Checks for the repair steps of sources/era/build.py.
Run with: uv run --with pytest --with pandas --with pyarrow pytest tests"""

import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sources" / "era"))

from build import cells_of, decode, fields_with_quoting, restore_quotes  # noqa: E402


def spreadsheet_round_trip(original):
    """What a semicolon-locale spreadsheet does to one comma-separated line."""
    cells = next(csv.reader(io.StringIO(original, newline=""), delimiter=";"))
    cells += [""] * (15 - len(cells))
    out = io.StringIO()
    csv.writer(out, delimiter=";", quoting=csv.QUOTE_MINIMAL).writerow(cells)
    return out.getvalue().rstrip("\r\n")


def rebuild(line, width):
    """As build.py does, accept the plain rejoin or the quote repair only at the header's width."""
    cells = cells_of(line)
    for text in (";".join(cells), ";".join(restore_quotes(cells)[0])):
        try:
            got = fields_with_quoting(text)
        except ValueError:
            continue
        if len(got) == width:
            return got


def test_plain_line_comes_back_unchanged():
    original = '1,"KEN",2.5,NA,"a ""quoted"" word"'
    got = rebuild(spreadsheet_round_trip(original), 5)
    assert [v for v, _ in got] == ["1", "KEN", "2.5", "NA", 'a "quoted" word']
    assert [q for _, q in got] == [False, True, False, False, True]


def test_semicolon_inside_text_is_rejoined():
    original = '2,"N fert; split",40,NA'
    got = rebuild(spreadsheet_round_trip(original), 4)
    assert [v for v, _ in got] == ["2", "N fert; split", "40", "NA"]


def test_quote_marks_dropped_after_semicolon_are_restored():
    # The text field ends with a semicolon, so the next piece starts with its closing quote
    original = '3,"T0","intercrop;",NA,NA,"T5","next"'
    got = rebuild(spreadsheet_round_trip(original), 7)
    assert [v for v, _ in got] == ["3", "T0", "intercrop;", "NA", "NA", "T5", "next"]


def test_mixed_encodings():
    assert decode("µg".encode("utf-8")) == ("µg", False)
    assert decode("µg".encode("cp1252")) == ("µg", True)
