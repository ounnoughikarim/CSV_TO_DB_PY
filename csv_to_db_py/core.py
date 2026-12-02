import logging
import os

import polars as pl

from csv_to_db_py.db_connectors import postgres, mysql, mssql, oracle
from csv_to_db_py.db_connectors.base import BaseDBConnector
from csv_to_db_py.logger import logger
from csv_to_db_py.utils.table_creator import create_table_from_csv
from csv_to_db_py.utils.csv_loader import (
    postgrestype_dict,
    overwrite_table_with_csv_data,
    convert_datetime_columns,
)
from csv_to_db_py.utils.cleaned_csv import (
    apply_filter,
    get_dataframe_cleaned_new,
    list_sheet_names,
    normalize_column,
)


def get_connector(db_config: dict) -> BaseDBConnector:
    db_type = db_config["type"]
    if db_type == "postgres":
        return postgres.PostgresConnector(db_config)
    elif db_type == "mysql":
        return mysql.MySQLConnector(db_config)
    elif db_type == "mssql":
        return mssql.MSSQLConnector(db_config)
    elif db_type == "oracle":
        return oracle.OracleConnector(db_config)
    else:
        raise ValueError("Base de données non supportée")


def _file_stem(file_path: str) -> str:
    return os.path.splitext(os.path.basename(file_path))[0]


def _selected_sheets(file_path: str, sheets: list, all_sheets: bool) -> list[str]:
    all_names = list_sheet_names(file_path)
    if all_sheets:
        return all_names
    selected = []
    for selector in sheets:
        if isinstance(selector, int):
            if not 1 <= selector <= len(all_names):
                raise ValueError(
                    f"Index de feuille {selector} hors limites pour "
                    f"{_file_stem(file_path)} ({len(all_names)} feuilles)"
                )
            selected.append(all_names[selector - 1])
        else:
            if selector not in all_names:
                raise ValueError(
                    f"Feuille '{selector}' absente de {_file_stem(file_path)} "
                    f"({', '.join(all_names)})"
                )
            selected.append(selector)
    return selected


def _check_duplicate_tables(plan: list[tuple]) -> None:
    seen = set()
    for _, _, table in plan:
        if table in seen:
            raise ValueError(
                f"Plusieurs chargements ciblent la table '{table}' — utilisez "
                "'sheet_tables' pour la renommer ou lancez des exécutions séparées"
            )
        seen.add(table)


def build_load_plan(
    files: list[str],
    config: dict,
    sheet: str | int | None,
    sheets: list | None,
    all_sheets: bool,
) -> list[tuple[str, str | int | None, str]]:
    """Plan each (file, sheet selector, table) load before any DB connection.

    The sheet selector is what get_dataframe_cleaned_new receives: None for
    CSV, the configured value in legacy single-sheet mode, or a sheet name in
    multi-sheet mode. Raising on duplicate target tables here prevents a
    silent TRUNCATE of an earlier load halfway through the run.
    """
    multi = all_sheets or bool(sheets)
    single_file = len(files) == 1
    if (multi or not single_file) and config.get("table"):
        logger.warning(
            "'table' est ignoré quand le run couvre plusieurs feuilles ou "
            "plusieurs fichiers"
        )
    sheet_tables = config.get("sheet_tables", {})
    plan = []
    for file_path in files:
        if not file_path.endswith(".xlsx"):
            table = config["table"] if single_file else _file_stem(file_path)
            plan.append((file_path, None, table))
        elif not multi:
            table = config["table"] if single_file else _file_stem(file_path)
            plan.append((file_path, sheet, table))
        else:
            for name in _selected_sheets(file_path, sheets, all_sheets):
                table = sheet_tables.get(name) or normalize_column(name)
                plan.append((file_path, name, table))
    _check_duplicate_tables(plan)
    return plan


def load_dataframe(engine, df: pl.DataFrame, table_name: str, config: dict) -> None:
    filter_config = config.get("FILTER", {})
    df = apply_filter(df, filter_config)
    if filter_config.get("column") and filter_config.get("value") is not None:
        logging.info(
            f"Filtre appliqué : {filter_config.get('column')} = {filter_config.get('value')} ({len(df)} lignes restantes)"
        )

    print(df.columns)
    # ponytail: strptime runs on the whole file; polars is fast, re-sample only if it proves too slow
    df = convert_datetime_columns(
        df, threshold=config.get("datetime_detection_threshold", 1.0)
    )
    types_dict = postgrestype_dict(df, dialect=engine.dialect.name)
    print(types_dict)

    create_table_from_csv(engine, df, table_name, types_dict)
    print(f"Table {table_name} créée")
    # Drop rows where all values are null (polars equivalent)
    df = df.filter(~pl.all_horizontal(pl.all().is_null()))
    overwrite_table_with_csv_data(
        engine, df, table_name, batch_size=config.get("batch_size", 10000)
    )


def load_csv_to_db(
    config: dict,
    input_path: str | None = None,
    sheet: str | int | None = None,
    sheets: list | None = None,
    all_sheets: bool = False,
    table: str | None = None,
) -> None:
    if input_path is None:
        input_path = config["files_dir"]
    if table:
        config = {**config, "table": table}
    if sheet is None and sheets is None and not all_sheets:
        sheets = config.get("sheets")
        all_sheets = config.get("all_sheets", False)
        sheet = config.get("sheet")

    # Détection du(s) fichier(s) CSV ou XLSX
    if os.path.isfile(input_path) and (
        input_path.endswith(".csv") or input_path.endswith(".xlsx")
    ):
        files = [input_path]

    elif os.path.isdir(input_path):
        files = [
            os.path.join(input_path, f)
            for f in os.listdir(input_path)
            if f.endswith(".csv") or f.endswith(".xlsx")
        ]

    else:
        raise ValueError(
            "Le chemin fourni n'est ni un fichier CSV/XLSX existant ni un dossier valide"
        )

    plan = build_load_plan(files, config, sheet, sheets, all_sheets)
    print(f"Fichiers trouvés : {files}")
    connector = get_connector(config["DATABASE_CONFIG"])
    connector.connect()
    engine = connector.get_engine()

    for file_path, sheet_sel, table_name in plan:
        print(f"Traitement du fichier : {file_path} (feuille : {sheet_sel})")
        df = get_dataframe_cleaned_new(
            file_path, delimiter=config.get("delimiter"), sheet=sheet_sel
        )
        load_dataframe(engine, df, table_name, config)
        print(f"Données du fichier {file_path} chargées dans la table {table_name}")
