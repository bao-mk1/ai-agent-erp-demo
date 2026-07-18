"""Ket noi DuckDB dung chung: 1 connection toan cuc + lock (du cho demo 1 user).

DuckDB khoa file theo process, nen moi truy cap DB trong app phai di qua
module nay. Script seed (scripts/seed_bravo.py) chay khi server tat.
"""
import threading

import duckdb

from app.config import DB_PATH

_lock = threading.Lock()
_con: duckdb.DuckDBPyConnection | None = None


def get_con() -> duckdb.DuckDBPyConnection:
    global _con
    if _con is None:
        _con = duckdb.connect(str(DB_PATH))
    return _con


def query_df(sql: str, params=None):
    """Chay SELECT tra ve pandas DataFrame (thread-safe)."""
    with _lock:
        con = get_con()
        return con.execute(sql, params or []).df()


def execute(sql: str, params=None):
    """Chay statement ghi (INSERT/DELETE/...) — chi dung cho ETL noi bo."""
    with _lock:
        con = get_con()
        return con.execute(sql, params or [])


def register_df(name: str, df):
    """Dang ky DataFrame tam de INSERT ... SELECT * FROM <name>."""
    with _lock:
        get_con().register(name, df)
