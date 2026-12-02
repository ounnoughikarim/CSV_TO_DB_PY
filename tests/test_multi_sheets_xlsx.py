"""End-to-end tests reading a real multi-sheet .xlsx file.

Uses tests/sample_multi_sheets.xlsx (generated with xlsxwriter):
- "Ventes 2024": id, Client NOM, Montant  (3 rows)
- "2025":        id, Montant              (2 rows)
- "Notes":       note                     (1 row)
"""

import os

from csv_to_db_py import core
from csv_to_db_py.utils import cleaned_csv

SAMPLE = os.path.join(os.path.dirname(__file__), "sample_multi_sheets.xlsx")


def _cfg(**overrides):
    cfg = {"DATABASE_CONFIG": {"type": "postgres"}, "table": "t"}
    cfg.update(overrides)
    return cfg


def test_list_sheet_names_returns_workbook_order():
    assert cleaned_csv.list_sheet_names(SAMPLE) == ["Ventes 2024", "2025", "Notes"]


def test_default_read_uses_first_sheet():
    df = cleaned_csv.get_dataframe_cleaned_new(SAMPLE)
    assert list(df.columns) == ["id", "clientnom", "montant"]
    assert df.shape == (3, 3)


def test_read_sheet_by_index():
    df = cleaned_csv.get_dataframe_cleaned_new(SAMPLE, sheet=2)
    assert list(df.columns) == ["id", "montant"]
    assert df.shape == (2, 2)


def test_read_sheet_by_name():
    df = cleaned_csv.get_dataframe_cleaned_new(SAMPLE, sheet="2025")
    assert list(df.columns) == ["id", "montant"]
    assert df.shape == (2, 2)


def test_read_sheet_notes():
    df = cleaned_csv.get_dataframe_cleaned_new(SAMPLE, sheet="Notes")
    assert list(df.columns) == ["note"]
    assert df.to_dicts() == [{"note": "only sheet"}]


def test_build_load_plan_selected_sheets():
    plan = core.build_load_plan(
        [SAMPLE], _cfg(), sheet=None, sheets=["Ventes 2024", "2025"], all_sheets=False
    )
    assert plan == [
        (SAMPLE, "Ventes 2024", "ventes_2024"),
        (SAMPLE, "2025", "2025"),
    ]


def test_build_load_plan_all_sheets():
    plan = core.build_load_plan(
        [SAMPLE], _cfg(), sheet=None, sheets=None, all_sheets=True
    )
    assert [(file, sheet) for file, sheet, _ in plan] == [
        (SAMPLE, "Ventes 2024"),
        (SAMPLE, "2025"),
        (SAMPLE, "Notes"),
    ]
    assert [table for _, _, table in plan] == ["ventes_2024", "2025", "notes"]


class FakeConnector:
    def connect(self):
        pass

    def get_engine(self):
        return None


def test_load_csv_to_db_reads_each_sheet_in_order(monkeypatch):
    loaded = []

    def fake_load(eng, df, table_name, config):
        loaded.append((table_name, list(df.columns), df.shape[0]))

    monkeypatch.setattr(core, "get_connector", lambda cfg: FakeConnector())
    monkeypatch.setattr(core, "load_dataframe", fake_load)

    core.load_csv_to_db(
        _cfg(), input_path=SAMPLE, sheets=["Ventes 2024", "Notes"], all_sheets=False
    )

    assert loaded == [
        ("ventes_2024", ["id", "clientnom", "montant"], 3),
        ("notes", ["note"], 1),
    ]


def test_load_csv_to_db_all_sheets_reads_whole_workbook(monkeypatch):
    loaded = []

    def fake_load(eng, df, table_name, config):
        loaded.append((table_name, list(df.columns), df.shape[0]))

    monkeypatch.setattr(core, "get_connector", lambda cfg: FakeConnector())
    monkeypatch.setattr(core, "load_dataframe", fake_load)

    core.load_csv_to_db(_cfg(), input_path=SAMPLE, all_sheets=True)

    assert loaded == [
        ("ventes_2024", ["id", "clientnom", "montant"], 3),
        ("2025", ["id", "montant"], 2),
        ("notes", ["note"], 1),
    ]