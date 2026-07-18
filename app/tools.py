import datetime as dt
import math
import re
from typing import Any

from app.db import query_df
from app.schema_docs import SCHEMA_DOCS


TABLES = [
    "bravo_sales",
    "tk_checklist",
    "tk_checklist_nguoi",
    "tk_tong_hop",
    "tk_nhan_su",
    "dm_uploads",
]

_BLOCKED = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|ATTACH|COPY|PRAGMA|INSTALL|"
    r"LOAD|EXPORT|CALL|SET|MERGE|TRUNCATE|GRANT)\b",
    re.IGNORECASE,
)


def get_schema() -> str:
    """Trả schema, dữ liệu mẫu và tài liệu nghiệp vụ của data lake."""
    sections: list[str] = []
    for table in TABLES:
        try:
            description = query_df(f"DESCRIBE {table}")
            sample = query_df(f"SELECT * FROM {table} LIMIT 3")
            if description.empty or sample.empty:
                sections.append(f"## {table}\n(chưa có dữ liệu — phòng ban chưa upload)")
                continue
            sections.append(
                f"## {table}\nSchema:\n{description.to_string(index=False)}\n"
                f"Dữ liệu mẫu:\n{sample.to_string(index=False)}"
            )
        except Exception:
            sections.append(f"## {table}\n(chưa có dữ liệu — phòng ban chưa upload)")
    return "\n\n".join(sections) + "\n\n" + SCHEMA_DOCS


def _without_comments(query: str) -> str:
    query = re.sub(r"/\*.*?\*/", " ", query, flags=re.DOTALL)
    return re.sub(r"--[^\r\n]*", " ", query)


def _without_literals(query: str) -> str:
    # Che nội dung chuỗi để dấu chấm phẩy hoặc từ khóa trong literal không bị bắt nhầm.
    return re.sub(r"'(?:''|[^'])*'|\"(?:\"\"|[^\"])*\"", "''", query)


def _json_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 4)
    try:
        if value != value:
            return None
    except (TypeError, ValueError):
        pass
    return value


def run_sql(query: str) -> dict:
    """Chạy một truy vấn SELECT chỉ đọc, giới hạn tối đa 200 dòng."""
    try:
        cleaned = _without_comments(query.strip()).strip()
        if cleaned.endswith(";"):
            cleaned = cleaned[:-1].rstrip()
        checked = _without_literals(cleaned)
        if ";" in checked:
            raise ValueError("Chỉ được phép chạy một câu SQL.")
        if not re.match(r"^(?:SELECT|WITH)\b", cleaned, re.IGNORECASE):
            raise ValueError("Truy vấn chỉ được bắt đầu bằng SELECT hoặc WITH.")
        if _BLOCKED.search(checked):
            raise ValueError("Truy vấn chứa thao tác không được phép.")

        result = query_df(f"SELECT * FROM ({cleaned}) AS q LIMIT 200")
        return {
            "columns": [str(column) for column in result.columns],
            "rows": [
                [_json_value(value) for value in row]
                for row in result.itertuples(index=False, name=None)
            ],
        }
    except Exception as exc:
        return {"error": str(exc)}
