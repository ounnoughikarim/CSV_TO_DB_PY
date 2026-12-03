import json

SUPPORTED_DB_TYPES = {"postgres", "mysql", "mssql", "oracle"}


def validate_config(cfg: dict) -> None:
    db_config = cfg.get("DATABASE_CONFIG")
    if not isinstance(db_config, dict):
        raise ValueError("config 'DATABASE_CONFIG' must be a dict")
    db_type = db_config.get("type")
    if db_type not in SUPPORTED_DB_TYPES:
        raise ValueError(
            f"config 'DATABASE_CONFIG.type' must be one of {', '.join(sorted(SUPPORTED_DB_TYPES))}, got {db_type!r}"
        )
    if "files_dir" not in cfg:
        raise ValueError("config is missing required key 'files_dir'")

    single = cfg.get("sheet") is not None
    multi = bool(cfg.get("sheets")) or bool(cfg.get("all_sheets"))
    if single and multi:
        raise ValueError(
            "config 'sheet' cannot be combined with 'sheets' or 'all_sheets'"
        )
    if cfg.get("sheets") and cfg.get("all_sheets"):
        raise ValueError("config 'sheets' and 'all_sheets' are mutually exclusive")
    sheets = cfg.get("sheets")
    if sheets is not None:
        if not isinstance(sheets, list) or not sheets:
            raise ValueError("config 'sheets' must be a non-empty list")
        if any(not isinstance(s, (str, int)) for s in sheets):
            raise ValueError(
                "config 'sheets' entries must be str (sheet name) or int "
                "(1-based index)"
            )
    if cfg.get("all_sheets") not in (None, True, False):
        raise ValueError("config 'all_sheets' must be a boolean")
    sheet_tables = cfg.get("sheet_tables")
    if sheet_tables is not None and (
        not isinstance(sheet_tables, dict)
        or any(
            not isinstance(k, str) or not isinstance(v, str)
            for k, v in sheet_tables.items()
        )
    ):
        raise ValueError(
            "config 'sheet_tables' must be a dict of str sheet names to str table names"
        )


def load_config(config_path: str) -> dict:
    with open(config_path, "r") as f:
        cfg = json.load(f)
    validate_config(cfg)
    return cfg


PG_RESERVED = {
    "insert",
    "delete",
    "update",
    "select",
    "drop",
    "and",
    "or",
    "from",
    "create",
    "join",
    "limit",
    "table",
    "order",
    "user",
    "not",
    "where",
    "group",
}
