import pytest

from csv_to_db_py.main import main, parse_args


def test_parse_args_with_config_and_input():
    args = parse_args(["--config", "c.json", "x.csv"])
    assert args.config == "c.json"
    assert args.input_path == "x.csv"


def test_parse_args_defaults():
    args = parse_args([])
    assert args.input_path is None
    assert args.config == "mainConfig.json"
    assert args.log_level == "info"
    assert args.sheet is None
    assert args.sheet_index is None
    assert args.sheets is None
    assert args.sheet_indices is None
    assert args.all_sheets is False
    assert args.table is None


def test_parse_args_sheet_name_and_index():
    assert parse_args(["--sheet", "Feuil1"]).sheet == "Feuil1"
    assert parse_args(["--sheet", "2"]).sheet == "2"
    assert parse_args(["--sheet-index", "2"]).sheet_index == 2


def test_parse_args_multi_sheet_flags_repeatable():
    args = parse_args(["--sheets", "2024", "--sheets", "2025"])
    assert args.sheets == ["2024", "2025"]
    args = parse_args(["--sheet-indices", "1", "--sheet-indices", "2"])
    assert args.sheet_indices == [1, 2]


def test_parse_args_all_sheets_flag():
    assert parse_args(["--all-sheets"]).all_sheets is True


def test_parse_args_table_flag():
    assert parse_args(["--table", "ventes"]).table == "ventes"


def test_parse_args_sheet_flags_are_exclusive():
    with pytest.raises(SystemExit):
        parse_args(["--sheet", "Feuil1", "--sheet-index", "2"])
    with pytest.raises(SystemExit):
        parse_args(["--sheets", "a", "--sheet-index", "2"])
    with pytest.raises(SystemExit):
        parse_args(["--sheet", "Feuil1", "--all-sheets"])


def test_parse_args_invalid_log_level():
    with pytest.raises(SystemExit):
        parse_args(["--log-level", "nope"])


def test_main_sheet_indices_feed_multi_sheet_mode(monkeypatch):
    captured = {}

    def fake_load_config(path):
        return "cfg"

    def fake_load_csv_to_db(cfg, input_path, sheet, sheets, all_sheets, table):
        captured.update(
            cfg=cfg,
            input_path=input_path,
            sheet=sheet,
            sheets=sheets,
            all_sheets=all_sheets,
            table=table,
        )

    monkeypatch.setattr("csv_to_db_py.main.load_config", fake_load_config)
    monkeypatch.setattr("csv_to_db_py.main.load_csv_to_db", fake_load_csv_to_db)

    main(["x.xlsx", "--sheet-indices", "1", "--sheet-indices", "3"])

    assert captured == {
        "cfg": "cfg",
        "input_path": "x.xlsx",
        "sheet": None,
        "sheets": [1, 3],
        "all_sheets": False,
        "table": None,
    }
