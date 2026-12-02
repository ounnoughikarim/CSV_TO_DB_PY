import pytest

from csv_to_db_py.main import parse_args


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


def test_parse_args_sheet_name_and_index():
    assert parse_args(["--sheet", "Feuil1"]).sheet == "Feuil1"
    assert parse_args(["--sheet", "2"]).sheet == "2"
    assert parse_args(["--sheet-index", "2"]).sheet_index == 2


def test_parse_args_sheet_and_sheet_index_are_exclusive():
    with pytest.raises(SystemExit):
        parse_args(["--sheet", "Feuil1", "--sheet-index", "2"])


def test_parse_args_invalid_log_level():
    with pytest.raises(SystemExit):
        parse_args(["--log-level", "nope"])
