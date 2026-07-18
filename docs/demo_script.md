# Kịch bản demo "Trợ lý số liệu CMC" (trình bày với sếp)

> Chuẩn bị: chạy `python scripts/seed_bravo.py` (1 lần), rồi `uvicorn app.main:app`,
> mở http://127.0.0.1:8000. Dữ liệu BRAVO là **giả lập** (seed cố định — số không đổi
> giữa các lần chạy). Ngày demo giả định: **18/07/2026**.

## Trình tự 7 bước

| # | Thao tác / Câu hỏi | Ý nghĩa trình diễn | Đáp số chuẩn để đối chiếu |
|---|---|---|---|
| 1 | "Tổng hợp doanh thu tháng 7 tính đến thời điểm hiện tại" | Bot hiểu "hôm nay" là 18/07 | **11.821.850.000 đ** (01–18/07/2026) |
| 2 | "So sánh doanh thu từng kênh tháng 6 với tháng 5, kênh nào tăng mạnh nhất?" | Bar chart 2 dataset + nhận xét | Phân phối 10,79 → 11,98 tỷ (+11%); OEM 6,69 → 6,91 tỷ; Dự án 5,36 → 5,30 tỷ; Quốc Tế 2,50 → 2,20 tỷ. Tăng mạnh nhất: **Phân phối** |
| 3 | "Top 5 khách hàng theo doanh thu lũy kế 2026" | Bảng xếp hạng | NPP Đại Việt 12,10 tỷ; NPP An Phát 11,09 tỷ; NPP Hùng Cường 10,94 tỷ; NPP Thành Đạt 10,00 tỷ; NPP Minh Tâm 9,63 tỷ |
| 4 | Chuyển tab **Cập nhật dữ liệu phòng ban** → chọn Phòng Thiết kế → upload file `CMC_P.Thiết kế_Excel master_date 6.7 v1.xlsm` | Luồng phòng ban tự cập nhật data lake | Card hiện số dòng import + "Các tháng: 1–7" |
| 5 | "Tháng 6 phòng thiết kế thực hiện bao nhiêu mẫu theo từng kênh?" | Hỏi được cả dữ liệu phòng ban vừa upload | Từ file thật (OUT_Tong hop / checklist): tổng 172 mẫu thiết kế; theo kênh: OEM 14, Phân phối 53, Quốc Tế 29, Dự án 76 |
| 6 | "Phòng thiết kế đang có bao nhiêu nhân sự ON? Ai phụ trách nhiều mẫu nhất tháng 6?" | Truy vấn chéo 2 bảng | 8 người ON (theo file). Người làm nhiều nhất T6: xem tk_checklist_nguoi |
| 7 | "Số liệu phòng thiết kế được cập nhật lần cuối khi nào?" | Thông điệp "dữ liệu tươi, có vết cập nhật" | Đúng thời điểm upload ở bước 4 |

## Đáp số chuẩn đầy đủ (in từ seed_bravo.py)

```
Tổng số dòng bravo_sales: 7,187
Doanh thu 2025: 217,171,300,000 | 2026 (đến 18/7): 125,826,290,000
Doanh thu tháng 7/2026 (01/07–18/07): 11,821,850,000

Theo kênh          Tháng 5/2026         Tháng 6/2026
  Dự án           5,363,305,000        5,298,920,000
  OEM             6,691,030,000        6,913,065,000
  Phân phối      10,791,505,000       11,978,375,000
  Quốc Tế         2,500,705,000        2,198,355,000

Top 5 KH lũy kế 2026: NPP Đại Việt 12,096,280,000; NPP An Phát 11,093,795,000;
NPP Hùng Cường 10,935,655,000; NPP Thành Đạt 9,998,920,000; NPP Minh Tâm 9,627,460,000
```

## Chốt buổi demo — hướng bản full

1. Kết nối BRAVO **thật**: BRAVO chạy SQL Server, hãng hỗ trợ tích hợp qua View/Linked Server/API → xin IT tài khoản read-only (không cần robot trình duyệt).
2. Google Sheets các phòng ban: đồng bộ tự động qua Google Sheets API theo lịch.
3. Đăng nhập + phân quyền (sếp xem tất, phòng ban chỉ xem phòng mình).
4. Scheduler đồng bộ + cảnh báo khi phòng ban chưa nộp số liệu.
5. Lưu lịch sử hội thoại, bộ câu hỏi mẫu theo vai trò (CEO / Kế toán trưởng).
