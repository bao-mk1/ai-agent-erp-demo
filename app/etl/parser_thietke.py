"""Parser file Excel master của Phòng Thiết kế."""

from __future__ import annotations

import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _norm(value: Any) -> str:
    return _text(value).casefold()


def _number(value: Any) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return 0.0


def _integer(value: Any) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    try:
        return int(_text(value))
    except (TypeError, ValueError):
        return None


def _date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _find_columns(sheet: Any, row: int) -> dict[str, int]:
    columns: dict[str, int] = {}
    for col in range(1, sheet.max_column + 1):
        name = _norm(sheet.cell(row=row, column=col).value)
        if name:
            columns[name] = col
    return columns


def _parse_checklists(workbook: Any, nam: int) -> tuple[list[dict], list[dict], list[int]]:
    checklist: list[dict] = []
    checklist_nguoi: list[dict] = []
    cac_thang: list[int] = []
    row_id = 0

    for sheet_name in workbook.sheetnames:
        match = re.fullmatch(r"Checklist_T(\d+)", sheet_name)
        if not match:
            continue
        thang = int(match.group(1))
        if not 1 <= thang <= 12:
            continue

        sheet = workbook[sheet_name]
        columns = _find_columns(sheet, 4)

        def col(exact: str, *, startswith: bool = False) -> int:
            target = exact.casefold()
            for name, index in columns.items():
                if name == target or (startswith and name.startswith(target)):
                    return index
            raise ValueError(f"Sheet {sheet_name!r} thiếu cột {exact!r} ở dòng 4")

        positions = {
            "stt": col("STT"),
            "kenh": col("Kênh"),
            "hang_muc": col("Hạng mục thiết kế"),
            "khach_hang": col("Khách hàng"),
            "kich_thuoc": col("Kích thước"),
            "xuong": col("Xương"),
            "men_hieu_ung": col("Men", startswith=True),
            "don_vi": col("Đơn vị"),
            "sl_yeu_cau": col("SL yêu cầu"),
            "tong_thuc_hien": col("Tổng thực hiện"),
        }

        # Vùng cột designer nằm trong nhóm "Phụ trách thiết kế..." (header nhóm
        # ở row 3). Nhóm kế tiếp ("Thời gian thực hiện"...) cũng có header ở
        # row 3 → dừng ngay trước cột có giá trị row 3 tiếp theo, không thể
        # dựa vào header row 4 rỗng (các cột sau đó vẫn có tên).
        designer_columns: list[tuple[int, str]] = []
        for designer_col in range(positions["tong_thuc_hien"] + 1, sheet.max_column + 1):
            if _text(sheet.cell(row=3, column=designer_col).value):
                break  # sang nhóm cột khác
            designer = _text(sheet.cell(row=4, column=designer_col).value)
            if not designer:
                break
            designer_columns.append((designer_col, designer))

        rows_in_month = 0
        for row in range(6, sheet.max_row + 1):
            kenh = _text(sheet.cell(row=row, column=positions["kenh"]).value)
            hang_muc = _text(sheet.cell(row=row, column=positions["hang_muc"]).value)
            if not hang_muc:
                continue

            row_id += 1
            rows_in_month += 1
            checklist.append(
                {
                    "row_id": row_id,
                    "nam": nam,
                    "thang": thang,
                    "stt": _integer(sheet.cell(row=row, column=positions["stt"]).value),
                    "kenh": kenh,
                    "hang_muc": hang_muc,
                    "khach_hang": _text(sheet.cell(row=row, column=positions["khach_hang"]).value),
                    "kich_thuoc": _text(sheet.cell(row=row, column=positions["kich_thuoc"]).value),
                    "xuong": _text(sheet.cell(row=row, column=positions["xuong"]).value),
                    "men_hieu_ung": _text(sheet.cell(row=row, column=positions["men_hieu_ung"]).value),
                    "don_vi": _text(sheet.cell(row=row, column=positions["don_vi"]).value),
                    "sl_yeu_cau": _number(sheet.cell(row=row, column=positions["sl_yeu_cau"]).value),
                    "tong_thuc_hien": _number(
                        sheet.cell(row=row, column=positions["tong_thuc_hien"]).value
                    ),
                }
            )
            for designer_col, designer in designer_columns:
                so_luong = _number(sheet.cell(row=row, column=designer_col).value)
                if so_luong > 0:
                    checklist_nguoi.append(
                        {
                            "row_id": row_id,
                            "nam": nam,
                            "thang": thang,
                            "nguoi_thuc_hien": designer,
                            "so_luong": so_luong,
                        }
                    )

        if rows_in_month:
            cac_thang.append(thang)

    return checklist, checklist_nguoi, sorted(cac_thang)


def _parse_tong_hop(workbook: Any, nam: int) -> list[dict]:
    if "OUT_Tong hop" not in workbook.sheetnames:
        return []
    sheet = workbook["OUT_Tong hop"]
    result: list[dict] = []

    for header_row in range(1, sheet.max_row + 1):
        first_columns = range(1, min(sheet.max_column, 15) + 1)
        if not any(_text(sheet.cell(header_row, col).value) == "Tháng 1" for col in first_columns):
            continue

        # Tiêu đề block nằm phía trên header, có thể cách 1-2 dòng trống.
        khoi_chi_tieu = ""
        for above in range(header_row - 1, max(header_row - 4, 0), -1):
            khoi_chi_tieu = _text(sheet.cell(above, 1).value)
            if khoi_chi_tieu:
                break
        month_columns: dict[int, int] = {}
        chi_tieu_col: int | None = None
        for col in first_columns:
            heading = _text(sheet.cell(header_row, col).value)
            if heading.casefold() == "chỉ tiêu".casefold():
                chi_tieu_col = col
            match = re.fullmatch(r"Tháng (\d+)", heading)
            if match and 1 <= int(match.group(1)) <= 12:
                month_columns[int(match.group(1))] = col
        if chi_tieu_col is None and month_columns:
            # Block dạng khác (vd "Họ tên | Chức danh | Tháng 1..." của bảng
            # năng suất theo người): lấy cột header khác rỗng đầu tiên bên
            # trái cột tháng đầu tiên làm cột nhãn.
            first_month_col = min(month_columns.values())
            for col in first_columns:
                if col >= first_month_col:
                    break
                if _text(sheet.cell(header_row, col).value):
                    chi_tieu_col = col
                    break
        if chi_tieu_col is None:
            continue  # block không nhận dạng được — bỏ qua thay vì dừng cả file

        data_row = header_row + 1
        while data_row <= sheet.max_row:
            chi_tieu = _text(sheet.cell(data_row, chi_tieu_col).value)
            if not chi_tieu:
                break
            if chi_tieu.casefold() == "tổng".casefold():
                chi_tieu = "TỔNG"
            for thang in range(1, 13):
                if thang in month_columns:
                    result.append(
                        {
                            "nam": nam,
                            "khoi_chi_tieu": khoi_chi_tieu,
                            "chi_tieu": chi_tieu,
                            "thang": thang,
                            "gia_tri": _number(sheet.cell(data_row, month_columns[thang]).value),
                        }
                    )
            data_row += 1
    return result


def _parse_nhan_su(workbook: Any) -> list[dict]:
    if "IN_Data nhan su" not in workbook.sheetnames:
        return []
    sheet = workbook["IN_Data nhan su"]
    ma_nv_col = None
    for col in range(1, sheet.max_column + 1):
        if _norm(sheet.cell(2, col).value) == "mã nhân viên".casefold():
            ma_nv_col = col
            break
    if ma_nv_col is None:
        raise ValueError("Sheet 'IN_Data nhan su' thiếu cột 'Mã nhân viên' ở dòng 2")

    result: list[dict] = []
    row = 3
    while row <= sheet.max_row:
        ten = _text(sheet.cell(row, ma_nv_col + 1).value)
        if not ten:
            break
        trang_thai_raw = _text(sheet.cell(row, ma_nv_col + 6).value).upper()
        if trang_thai_raw.startswith("ON"):
            trang_thai = "ON"
        elif trang_thai_raw.startswith("OFF"):
            trang_thai = "OFF"
        else:
            trang_thai = trang_thai_raw
        result.append(
            {
                "ma_nv": _text(sheet.cell(row, ma_nv_col).value),
                "ten": ten,
                "ngay_sinh": _date(sheet.cell(row, ma_nv_col + 2).value),
                "gioi_tinh": _text(sheet.cell(row, ma_nv_col + 3).value),
                "chuc_vu": _text(sheet.cell(row, ma_nv_col + 4).value),
                "chuc_danh": _text(sheet.cell(row, ma_nv_col + 5).value),
                "trang_thai": trang_thai,
                "ngay_vao_lam": _date(sheet.cell(row, ma_nv_col + 7).value),
                "ngay_nghi_viec": _date(sheet.cell(row, ma_nv_col + 8).value),
            }
        )
        row += 1
    return result


def parse(path: str | Path, nam: int = 2026) -> dict:
    """Đọc workbook Thiết kế và trả dữ liệu đã chuẩn hóa."""
    workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        checklist, checklist_nguoi, cac_thang = _parse_checklists(workbook, nam)
        return {
            "checklist": checklist,
            "checklist_nguoi": checklist_nguoi,
            "tong_hop": _parse_tong_hop(workbook, nam),
            "nhan_su": _parse_nhan_su(workbook),
            "cac_thang": cac_thang,
        }
    finally:
        workbook.close()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Cách dùng: python -m app.etl.parser_thietke "<file>"')
    parsed = parse(sys.argv[1])
    for key in ("checklist", "checklist_nguoi", "tong_hop", "nhan_su"):
        print(f"{key}: {len(parsed[key])} record")
        print(f"3 record mẫu: {parsed[key][:3]}")
    print(f"cac_thang: {parsed['cac_thang']}")
