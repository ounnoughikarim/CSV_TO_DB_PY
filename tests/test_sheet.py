import polars as pl

from csv_to_db_py.utils import cleaned_csv


def _capture_read_excel(monkeypatch):
    calls = {}

    def fake_read_excel(path, **kwargs):
        calls.update(kwargs)
        return pl.DataFrame({"a": [1]})

    monkeypatch.setattr(cleaned_csv.pl, "read_excel", fake_read_excel)
    return calls


def test_xlsx_reads_first_sheet_by_default(monkeypatch, tmp_path):
    calls = _capture_read_excel(monkeypatch)
    cleaned_csv.get_dataframe_cleaned_new(str(tmp_path / "data.xlsx"))
    assert calls == {}


def test_xlsx_sheet_by_name(monkeypatch, tmp_path):
    calls = _capture_read_excel(monkeypatch)
    cleaned_csv.get_dataframe_cleaned_new(str(tmp_path / "data.xlsx"), sheet="Second")
    assert calls == {"sheet_name": "Second"}


def test_xlsx_numeric_string_is_a_sheet_name(monkeypatch, tmp_path):
    calls = _capture_read_excel(monkeypatch)
    cleaned_csv.get_dataframe_cleaned_new(str(tmp_path / "data.xlsx"), sheet="2")
    assert calls == {"sheet_name": "2"}


def test_xlsx_sheet_by_index(monkeypatch, tmp_path):
    calls = _capture_read_excel(monkeypatch)
    cleaned_csv.get_dataframe_cleaned_new(str(tmp_path / "data.xlsx"), sheet=2)
    assert calls == {"sheet_id": 2}
