import pytest

from csv_to_db_py import core


def _cfg(**overrides):
    cfg = {"DATABASE_CONFIG": {"type": "postgres"}, "table": "t"}
    cfg.update(overrides)
    return cfg


class FakeConnector:
    def connect(self):
        pass

    def get_engine(self):
        return None


def _plan(monkeypatch, files, **kw):
    monkeypatch.setattr(
        core, "list_sheet_names", lambda p: ["Ventes 2024", "2025", "Notes"]
    )
    return core.build_load_plan(
        files,
        _cfg(),
        sheet=kw.get("sheet"),
        sheets=kw.get("sheets"),
        all_sheets=kw.get("all_sheets", False),
    )


def test_legacy_single_file_uses_config_table(monkeypatch):
    plan = _plan(monkeypatch, ["/d/v.xlsx"], sheet="2")
    assert plan == [("/d/v.xlsx", "2", "t")]


def test_legacy_csv_single_file_uses_config_table(monkeypatch):
    plan = _plan(monkeypatch, ["/d/v.csv"])
    assert plan == [("/d/v.csv", None, "t")]


def test_legacy_folder_uses_filename_stems(monkeypatch):
    plan = _plan(monkeypatch, ["/d/a.csv", "/d/b.xlsx"])
    assert plan == [("/d/a.csv", None, "a"), ("/d/b.xlsx", None, "b")]


def test_multi_sheets_default_table_is_normalized_sheet_name(monkeypatch):
    plan = _plan(monkeypatch, ["/d/v.xlsx"], sheets=["Ventes 2024", "2025"])
    assert plan == [
        ("/d/v.xlsx", "Ventes 2024", "ventes_2024"),
        ("/d/v.xlsx", "2025", "2025"),
    ]


def test_multi_sheets_resolve_indices_and_mapping(monkeypatch):
    monkeypatch.setattr(
        core, "list_sheet_names", lambda p: ["Ventes 2024", "2025", "Notes"]
    )
    plan = core.build_load_plan(
        ["/d/v.xlsx"],
        _cfg(sheet_tables={"2025": "bilan"}),
        sheet=None,
        sheets=[1, 2],
        all_sheets=False,
    )
    assert plan == [
        ("/d/v.xlsx", "Ventes 2024", "ventes_2024"),
        ("/d/v.xlsx", "2025", "bilan"),
    ]


def test_all_sheets_selects_whole_workbook(monkeypatch):
    plan = _plan(monkeypatch, ["/d/v.xlsx"], all_sheets=True)
    assert [table for _, _, table in plan] == ["ventes_2024", "2025", "notes"]


def test_sheet_index_out_of_range_raises(monkeypatch):
    with pytest.raises(ValueError, match="hors limites"):
        _plan(monkeypatch, ["/d/v.xlsx"], sheets=[5])


def test_unknown_sheet_name_raises(monkeypatch):
    with pytest.raises(ValueError, match="Feuille 'Ventes 2024 ' absente"):
        _plan(monkeypatch, ["/d/v.xlsx"], sheets=["Ventes 2024 "])


def test_duplicate_target_tables_raise(monkeypatch):
    with pytest.raises(ValueError, match="'2025'"):
        _plan(monkeypatch, ["/d/a.xlsx", "/d/b.xlsx"], sheets=["2025"])


def test_load_csv_to_db_falls_back_to_config_sheets(monkeypatch, tmp_path):
    csv_file = tmp_path / "d.csv"
    csv_file.write_text("a\n1\n")
    cfg = _cfg(sheets=["x"])
    captured = {}

    def fake_plan(files, config, sheet, sheets, all_sheets):
        captured.update(sheet=sheet, sheets=sheets, all_sheets=all_sheets)
        raise RuntimeError("stop")

    monkeypatch.setattr(core, "get_connector", lambda c: FakeConnector())
    monkeypatch.setattr(core, "build_load_plan", fake_plan)
    with pytest.raises(RuntimeError):
        core.load_csv_to_db(cfg, input_path=str(csv_file))
    assert captured == {"sheet": None, "sheets": ["x"], "all_sheets": False}


def test_load_csv_to_db_uses_argument_over_config_sheets(monkeypatch, tmp_path):
    csv_file = tmp_path / "d.csv"
    csv_file.write_text("a\n1\n")
    cfg = _cfg(sheets=["x"])
    captured = {}

    def fake_plan(files, config, sheet, sheets, all_sheets):
        captured.update(sheets=sheets, all_sheets=all_sheets)
        raise RuntimeError("stop")

    monkeypatch.setattr(core, "get_connector", lambda c: FakeConnector())
    monkeypatch.setattr(core, "build_load_plan", fake_plan)
    with pytest.raises(RuntimeError):
        core.load_csv_to_db(cfg, input_path=str(csv_file), all_sheets=True)
    assert captured == {"sheets": None, "all_sheets": True}


def test_load_csv_to_db_cli_table_overrides_config_table(monkeypatch, tmp_path):
    csv_file = tmp_path / "d.csv"
    csv_file.write_text("a\n1\n")
    cfg = _cfg(table="cfg_table")
    captured = {}

    def fake_plan(files, config, sheet, sheets, all_sheets):
        captured["table"] = config["table"]
        raise RuntimeError("stop")

    monkeypatch.setattr(core, "get_connector", lambda c: FakeConnector())
    monkeypatch.setattr(core, "build_load_plan", fake_plan)
    with pytest.raises(RuntimeError):
        core.load_csv_to_db(cfg, input_path=str(csv_file), table="cli_table")
    assert captured == {"table": "cli_table"}
