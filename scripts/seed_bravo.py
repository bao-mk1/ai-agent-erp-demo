"""Sinh dữ liệu bán hàng BRAVO ERP giả lập và nạp vào DuckDB."""

from datetime import date, timedelta
from pathlib import Path
import random

import duckdb
import pandas as pd


random.seed(42)


DB_PATH = Path(__file__).resolve().parents[1] / "data" / "datalake.duckdb"

SEASONAL_FACTORS = {
    1: 0.6,
    2: 0.6,
    3: 1.0,
    4: 1.0,
    5: 1.15,
    6: 1.15,
    7: 1.15,
    8: 0.95,
    9: 0.95,
    10: 1.1,
    11: 1.1,
    12: 1.1,
}

CHANNELS = ["Phân phối", "OEM", "Dự án", "Quốc Tế"]
CHANNEL_WEIGHTS = [45, 25, 20, 10]

CUSTOMERS_BY_CHANNEL = {
    "OEM": [
        ("KH001", "Fujito"),
        ("KH002", "Highlands"),
        ("KH003", "Hương Tài"),
        ("KH004", "Tân Việt Phát"),
        ("KH005", "Tuấn Hồng"),
        ("KH006", "HPG"),
    ],
    "Phân phối": [
        ("KH007", "NPP Minh Tâm"),
        ("KH008", "NPP Thành Đạt"),
        ("KH009", "NPP Hùng Cường"),
        ("KH010", "NPP An Phát"),
        ("KH011", "NPP Đại Việt"),
    ],
    "Quốc Tế": [
        ("KH012", "Alta Trading (US)"),
        ("KH013", "K-Tiles (KR)"),
        ("KH014", "Sunrise Exports (IN)"),
        ("KH015", "Golden Lotus (TH)"),
    ],
    "Dự án": [
        ("KH016", "Housing Best"),
        ("KH017", "Vin City Q9"),
        ("KH018", "Ecopark HN"),
        ("KH019", "KĐT Sala"),
        ("KH020", "Sun Riverside"),
    ],
}

PRODUCT_RANGES = {
    "30x30": (120_000, 160_000),
    "40x40": (140_000, 180_000),
    "40x80": (200_000, 260_000),
    "60x60": (180_000, 240_000),
    "60x120": (300_000, 380_000),
    "80x80": (250_000, 320_000),
    "100x100": (350_000, 450_000),
}

QUANTITY_VALUES = [50, 75, 100, 120, 150, 180, 200, 250, 300, 400, 500, 600, 800]
QUANTITY_WEIGHTS = [9, 10, 12, 12, 14, 12, 12, 10, 8, 4, 3, 2, 1]

SCHEMA_COLUMNS = [
    "ngay_ct",
    "so_ct",
    "ma_kh",
    "ten_kh",
    "kenh",
    "ma_sp",
    "ten_sp",
    "kich_thuoc",
    "so_luong_m2",
    "don_gia",
    "doanh_thu",
    "tien_von",
    "lai_gop",
]


def build_products() -> list[tuple[str, str, str, int, int]]:
    """Tạo danh mục 5 mẫu cho mỗi kích thước."""
    products = []
    for size, (min_price, max_price) in PRODUCT_RANGES.items():
        size_code = size.replace("x", "")
        for model in range(1, 6):
            code = f"G{size_code}-{model:02d}"
            name = f"Gạch granite {size} vân đá {model:02d}"
            products.append((code, name, size, min_price, max_price))
    return products


def generate_rows() -> list[tuple[object, ...]]:
    """Sinh dữ liệu theo ngày với mùa vụ và tăng trưởng năm."""
    products = build_products()
    rows = []
    current_date = date(2025, 1, 1)
    end_date = date(2026, 7, 18)
    sequence = 1

    while current_date <= end_date:
        base_documents = random.randint(5, 20)
        year_factor = 1.12 if current_date.year == 2026 else 1.0
        document_count = max(
            2,
            round(base_documents * SEASONAL_FACTORS[current_date.month] * year_factor),
        )

        for _ in range(document_count):
            channel = random.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=1)[0]
            customer_code, customer_name = random.choice(CUSTOMERS_BY_CHANNEL[channel])
            product_code, product_name, size, min_price, max_price = random.choice(products)

            quantity = float(
                random.choices(QUANTITY_VALUES, weights=QUANTITY_WEIGHTS, k=1)[0]
            )
            unit_price = float(
                round(random.uniform(min_price, max_price) / 1_000) * 1_000
            )
            revenue = quantity * unit_price
            cost = revenue * random.uniform(0.68, 0.80)
            gross_profit = revenue - cost
            document_number = f"HD{current_date:%Y%m}-{sequence:05d}"

            rows.append(
                (
                    current_date,
                    document_number,
                    customer_code,
                    customer_name,
                    channel,
                    product_code,
                    product_name,
                    size,
                    quantity,
                    unit_price,
                    revenue,
                    cost,
                    gross_profit,
                )
            )
            sequence += 1

        current_date += timedelta(days=1)

    return rows


def format_vnd(value: float) -> str:
    """Định dạng số VND với dấu phân cách nghìn."""
    return f"{value:,.0f}"


def print_reference_results(con: duckdb.DuckDBPyConnection) -> None:
    """In các đáp số chuẩn phục vụ đối chiếu demo."""
    print("\nĐÁP SỐ CHUẨN ĐỂ ĐỐI CHIẾU DEMO")
    print("=" * 43)

    total_rows = con.execute("SELECT COUNT(*) FROM bravo_sales").fetchone()[0]
    print(f"Tổng số dòng bravo_sales: {total_rows:,}")

    print("\nDoanh thu từng năm:")
    yearly = con.execute(
        """
        SELECT YEAR(ngay_ct) AS nam, SUM(doanh_thu) AS doanh_thu
        FROM bravo_sales
        GROUP BY nam
        ORDER BY nam
        """
    ).fetchall()
    for year, revenue in yearly:
        print(f"  {year}: {format_vnd(revenue)}")

    july_2026 = con.execute(
        """
        SELECT SUM(doanh_thu)
        FROM bravo_sales
        WHERE ngay_ct BETWEEN DATE '2026-07-01' AND DATE '2026-07-18'
        """
    ).fetchone()[0]
    print(f"\nDoanh thu tháng 7/2026 (01/07–18/07): {format_vnd(july_2026)}")

    channel_revenue = con.execute(
        """
        SELECT
            kenh,
            SUM(CASE WHEN MONTH(ngay_ct) = 5 THEN doanh_thu ELSE 0 END) AS thang_5,
            SUM(CASE WHEN MONTH(ngay_ct) = 6 THEN doanh_thu ELSE 0 END) AS thang_6
        FROM bravo_sales
        WHERE YEAR(ngay_ct) = 2026 AND MONTH(ngay_ct) IN (5, 6)
        GROUP BY kenh
        ORDER BY kenh
        """
    ).fetchall()
    print("\nDoanh thu theo kênh tháng 5/2026 và tháng 6/2026:")
    print(f"  {'Kênh':<14} {'Tháng 5/2026':>20} {'Tháng 6/2026':>20}")
    for channel, may_revenue, june_revenue in channel_revenue:
        print(
            f"  {channel:<14} {format_vnd(may_revenue):>20} "
            f"{format_vnd(june_revenue):>20}"
        )

    top_customers = con.execute(
        """
        SELECT ma_kh, ten_kh, SUM(doanh_thu) AS doanh_thu
        FROM bravo_sales
        WHERE YEAR(ngay_ct) = 2026
        GROUP BY ma_kh, ten_kh
        ORDER BY doanh_thu DESC, ma_kh
        LIMIT 5
        """
    ).fetchall()
    print("\nTop 5 khách hàng theo doanh thu lũy kế 2026:")
    for rank, (customer_code, customer_name, revenue) in enumerate(top_customers, 1):
        print(
            f"  {rank}. {customer_code} - {customer_name}: {format_vnd(revenue)}"
        )


def main() -> None:
    """Tạo lại bảng dữ liệu bán hàng giả lập."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(generate_rows(), columns=SCHEMA_COLUMNS)

    with duckdb.connect(str(DB_PATH)) as con:
        con.execute("DROP TABLE IF EXISTS bravo_sales")
        con.execute(
            """
            CREATE TABLE bravo_sales (
              ngay_ct DATE, so_ct VARCHAR, ma_kh VARCHAR, ten_kh VARCHAR,
              kenh VARCHAR, ma_sp VARCHAR, ten_sp VARCHAR, kich_thuoc VARCHAR,
              so_luong_m2 DOUBLE, don_gia DOUBLE, doanh_thu DOUBLE,
              tien_von DOUBLE, lai_gop DOUBLE
            )
            """
        )
        con.execute("INSERT INTO bravo_sales SELECT * FROM df")
        print_reference_results(con)


if __name__ == "__main__":
    main()
