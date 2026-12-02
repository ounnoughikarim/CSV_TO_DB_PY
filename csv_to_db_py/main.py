import argparse
import sys

from csv_to_db_py.config import load_config
from csv_to_db_py.core import load_csv_to_db
from csv_to_db_py.logger import set_logger


def parse_args(argv) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="csv-to-db",
        description="Load CSV/XLSX files into a database table",
    )
    parser.add_argument("input_path", nargs="?", default=None)
    parser.add_argument("--config", default="mainConfig.json")
    parser.add_argument(
        "--table",
        default=None,
        help="Target table name (overrides config 'table')",
    )
    parser.add_argument(
        "--log-level",
        default="info",
        choices=["debug", "info", "warning", "error"],
    )
    sheet_group = parser.add_mutually_exclusive_group()
    sheet_group.add_argument(
        "--sheet",
        default=None,
        help="XLSX sheet name (overrides config 'sheet')",
    )
    sheet_group.add_argument(
        "--sheet-index",
        type=int,
        default=None,
        help="XLSX sheet 1-based index (overrides config 'sheet')",
    )
    sheet_group.add_argument(
        "--sheets",
        action="append",
        metavar="NAME",
        default=None,
        help="XLSX sheet to import, one table per sheet (repeatable)",
    )
    sheet_group.add_argument(
        "--sheet-indices",
        action="append",
        type=int,
        metavar="N",
        default=None,
        help="XLSX 1-based sheet index to import, one table per sheet (repeatable)",
    )
    sheet_group.add_argument(
        "--all-sheets",
        action="store_true",
        default=False,
        help="Import every XLSX sheet, one table per sheet",
    )
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    set_logger(args.log_level)
    cfg = load_config(args.config)
    if args.sheet is not None:
        sheet, sheets, all_sheets = args.sheet, None, False
    elif args.sheet_index is not None:
        sheet, sheets, all_sheets = args.sheet_index, None, False
    else:
        sheet = None
        sheets = args.sheets if args.sheets is not None else args.sheet_indices
        all_sheets = args.all_sheets
    load_csv_to_db(
        cfg,
        args.input_path,
        sheet=sheet,
        sheets=sheets,
        all_sheets=all_sheets,
        table=args.table,
    )


if __name__ == "__main__":
    main()
