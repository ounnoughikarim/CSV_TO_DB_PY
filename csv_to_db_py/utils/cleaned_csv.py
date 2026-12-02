from collections import Counter
import fastexcel
import polars as pl
import re
from sqlalchemy import MetaData, Table
from sqlalchemy.exc import NoSuchTableError
from csv_to_db_py.config import PG_RESERVED
from csv_to_db_py.logger import logger

import csv


def detect_delimiter(file_path):
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        sample = f.read(2048)
        try:
            delimiter = csv.Sniffer().sniff(sample).delimiter
        except Exception:
            delimiter = ";"  # fallback si détection impossible : tu peux mettre "," si tu préfères
    return delimiter


def dialect_name(engine) -> str:
    dialect = getattr(engine, "dialect", None)
    return getattr(dialect, "name", "postgres")


def existing_columns(engine, table_name) -> list[str] | None:
    """Reflected column names of an existing table, or None if it does not exist.

    Reflects with quote=True so quoted lower/mixed-case names (e.g. Oracle) are found;
    SQLAlchemy's has_table denormalizes names and misses them.
    """
    try:
        table = Table(table_name, MetaData(), autoload_with=engine, quote=True)
    except NoSuchTableError:
        return None
    return [column.name for column in table.columns]


def quote_identifier(name: str, dialect: str = "postgres") -> str:
    if dialect == "mysql":
        return "`" + name.replace("`", "``") + "`"
    return '"' + name.replace('"', '""') + '"'


def normalize_column(name: str) -> str:
    reserved_word = Counter()
    name = name.strip().lower()  # lowercase + trim
    name = re.sub(r"[^0-9a-zA-Z_]+", "_", name)  # replace non-alphanum with "_"
    name = re.sub(r"_+", "_", name)  # collapse multiple "_"
    name = name.strip("_")  # remove leading/trailing "_"

    # si le nom est un mot réservé SQL → ajouter suffixe incrémental
    if name in PG_RESERVED:
        reserved_word[name] += 1
        name = f"{name}_{reserved_word[name]}"

    return name


def list_sheet_names(file_path) -> list[str]:
    """Sheet names of an xlsx workbook, in workbook order."""
    return list(fastexcel.read_excel(file_path).sheet_names)


def get_dataframe_cleaned_new(file_path, delimiter=None, sheet=None):
    # --- 1) Lecture du fichier selon l'extension ---
    if file_path.endswith(".xlsx"):
        print(f"Lecture Excel : {file_path}")
        # polars sheet_id is 1-based, like Excel
        if isinstance(sheet, int):
            df = pl.read_excel(file_path, sheet_id=sheet)
        elif sheet:
            df = pl.read_excel(file_path, sheet_name=sheet)
        else:
            df = pl.read_excel(file_path)

    elif file_path.endswith(".csv"):
        print(f"Lecture CSV : {file_path}")

        if delimiter is None:
            delimiter = detect_delimiter(file_path)
        print(f"Délimiteur utilisé pour {file_path}: '{delimiter}'")

        # Essayer UTF-8, sinon fallback Latin-1
        try:
            df = pl.read_csv(file_path, separator=delimiter, encoding="utf-8")
        except UnicodeDecodeError:
            print("[ENCODING] UTF-8 échoué, tentative avec Latin-1...")
            df = pl.read_csv(file_path, separator=delimiter, encoding="latin1")

    else:
        raise ValueError(f"Format non supporté : {file_path}")

    # --- 2) Nettoyage des colonnes ---
    new_columns = [
        col.replace(" ", "").replace(".", "").replace("/", "") for col in df.columns
    ]
    new_columns = normalize_and_dedup_columns(new_columns)
    df = df.rename(dict(zip(df.columns, new_columns)))

    print(df)
    return df


def apply_filter(df: pl.DataFrame, filter_config: dict) -> pl.DataFrame:
    filter_col = filter_config.get("column")
    filter_val = filter_config.get("value")
    if not filter_col or filter_val is None:
        return df
    normalized_col = normalize_column(filter_col)
    if normalized_col not in df.columns:
        logger.warning(
            f"Filtre ignoré : colonne '{filter_col}' absente après normalisation."
        )
        return df
    col = df[normalized_col]
    try:
        cast_val = pl.lit(filter_val).cast(col.dtype)
        return df.filter(col == cast_val)
    except Exception:
        logger.warning(
            f"Filtre ignoré : valeur '{filter_val}' non convertible pour la colonne '{filter_col}'."
        )
        return df


def normalize_and_dedup_columns(columns):
    seen = Counter()
    new_cols = []
    for col in columns:
        normed = normalize_column(col)  # ta fonction de normalisation
        seen[normed] += 1
        if seen[normed] == 1:
            new_cols.append(normed)
        else:
            new_cols.append(f"{normed}_{seen[normed]}")
    return new_cols
