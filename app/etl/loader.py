"""Nạp dữ liệu Thiết kế đã parse vào DuckDB."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

import pandas as pd

from app.db import execute, query_df, register_df


TABLE_DDL = (
    """CREATE TABLE IF NOT EXISTS tk_checklist(
        row_id BIGINT, nam INT, thang INT, stt INT, kenh VARCHAR, hang_muc VARCHAR,
        khach_hang VARCHAR, kich_thuoc VARCHAR, xuong VARCHAR, men_hieu_ung VARCHAR,
        don_vi VARCHAR, sl_yeu_cau DOUBLE, tong_thuc_hien DOUBLE
    )""",
    """CREATE TABLE IF NOT EXISTS tk_checklist_nguoi(
        row_id BIGINT, nam INT, thang INT, nguoi_thuc_hien VARCHAR, so_luong DOUBLE
    )""",
    """CREATE TABLE IF NOT EXISTS tk_tong_hop(
        nam INT, khoi_chi_tieu VARCHAR, chi_tieu VARCHAR, thang INT, gia_tri DOUBLE
    )""",
    """CREATE TABLE IF NOT EXISTS tk_nhan_su(
        ma_nv VARCHAR, ten VARCHAR, ngay_sinh DATE, gioi_tinh VARCHAR, chuc_vu VARCHAR,
        chuc_danh VARCHAR, trang_thai VARCHAR, ngay_vao_lam DATE, ngay_nghi_viec DATE
    )""",
    """CREATE TABLE IF NOT EXISTS dm_uploads(
        id BIGINT, file_name VARCHAR, phong_ban VARCHAR, uploaded_at TIMESTAMP,
        cac_thang VARCHAR, so_dong INT, ghi_chu VARCHAR
    )""",
)


def ensure_tables() -> None:
    """Tạo các bảng đích nếu chưa tồn tại."""
    for sql in TABLE_DDL:
        execute(sql, [])


def _insert_records(table: str, records: list[dict], columns: list[str]) -> None:
    if not records:
        return
    frame = pd.DataFrame.from_records(records, columns=columns)
    temp_name = f"tmp_{table}_{uuid4().hex}"
    register_df(temp_name, frame)
    column_sql = ", ".join(columns)
    execute(
        f"INSERT INTO {table} ({column_sql}) SELECT {column_sql} FROM {temp_name}",
        [],
    )


def upsert_thietke(
    parsed: dict, file_name: str, phong_ban: str = "Phòng Thiết kế"
) -> dict:
    """Thay dữ liệu theo tháng và ghi nhận lịch sử upload."""
    ensure_tables()
    checklist = [dict(record) for record in parsed.get("checklist", [])]
    checklist_nguoi = [dict(record) for record in parsed.get("checklist_nguoi", [])]
    tong_hop = [dict(record) for record in parsed.get("tong_hop", [])]
    nhan_su = [dict(record) for record in parsed.get("nhan_su", [])]
    cac_thang = sorted({int(month) for month in parsed.get("cac_thang", [])})

    years = {int(record["nam"]) for record in checklist}
    years.update(int(record["nam"]) for record in tong_hop)
    if not years:
        years.update(int(record["nam"]) for record in checklist_nguoi)
    nam = min(years) if years else datetime.now().year
    if len(years) > 1:
        raise ValueError("Dữ liệu upload chỉ được chứa một năm")

    # Xóa bản cũ của đúng các tháng có dữ liệu thực.
    for thang in cac_thang:
        execute("DELETE FROM tk_checklist WHERE nam = ? AND thang = ?", [nam, thang])
        execute("DELETE FROM tk_checklist_nguoi WHERE nam = ? AND thang = ?", [nam, thang])
    execute("DELETE FROM tk_tong_hop WHERE nam = ?", [nam])
    execute("DELETE FROM tk_nhan_su", [])

    max_row = query_df("SELECT COALESCE(MAX(row_id), 0) AS max_row_id FROM tk_checklist", [])
    offset = int(max_row.iloc[0]["max_row_id"])
    for record in checklist:
        record["row_id"] = int(record["row_id"]) + offset
    for record in checklist_nguoi:
        record["row_id"] = int(record["row_id"]) + offset

    _insert_records(
        "tk_checklist",
        checklist,
        [
            "row_id", "nam", "thang", "stt", "kenh", "hang_muc", "khach_hang",
            "kich_thuoc", "xuong", "men_hieu_ung", "don_vi", "sl_yeu_cau",
            "tong_thuc_hien",
        ],
    )
    _insert_records(
        "tk_checklist_nguoi",
        checklist_nguoi,
        ["row_id", "nam", "thang", "nguoi_thuc_hien", "so_luong"],
    )
    _insert_records(
        "tk_tong_hop",
        tong_hop,
        ["nam", "khoi_chi_tieu", "chi_tieu", "thang", "gia_tri"],
    )
    _insert_records(
        "tk_nhan_su",
        nhan_su,
        [
            "ma_nv", "ten", "ngay_sinh", "gioi_tinh", "chuc_vu", "chuc_danh",
            "trang_thai", "ngay_vao_lam", "ngay_nghi_viec",
        ],
    )

    uploaded_at = datetime.now()
    max_upload = query_df("SELECT COALESCE(MAX(id), 0) AS max_id FROM dm_uploads", [])
    upload_id = int(max_upload.iloc[0]["max_id"]) + 1
    month_text = ",".join(str(month) for month in cac_thang)
    ghi_chu = (
        f"Checklist: {len(checklist)}; người thực hiện: {len(checklist_nguoi)}; "
        f"tổng hợp: {len(tong_hop)}; nhân sự: {len(nhan_su)}"
    )
    execute(
        """INSERT INTO dm_uploads
           (id, file_name, phong_ban, uploaded_at, cac_thang, so_dong, ghi_chu)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [upload_id, file_name, phong_ban, uploaded_at, month_text, len(checklist), ghi_chu],
    )

    return {
        "tk_checklist": len(checklist),
        "tk_checklist_nguoi": len(checklist_nguoi),
        "tk_tong_hop": len(tong_hop),
        "tk_nhan_su": len(nhan_su),
        "cac_thang": cac_thang,
        "uploaded_at": uploaded_at.isoformat(),
    }
