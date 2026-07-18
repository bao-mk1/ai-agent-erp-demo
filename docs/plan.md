# DEMO AI AGENT "TRỢ LÝ SỐ LIỆU" CHO CMC — Plan triển khai

## Bối cảnh

Kế toán trưởng công ty gạch ốp lát CMC muốn 1 AI agent để sếp chat tiếng Việt tự nhiên (vd: *"tổng hợp doanh thu tháng 7 tính đến thời điểm hiện tại"*) và nhận ngay báo cáo số liệu, thay vì chờ kế toán tổng hợp tay. Nguồn dữ liệu: (1) BRAVO ERP — chạy trên SQL Server, bản full sẽ nối read-only SQL/View (BRAVO chính thức hỗ trợ tích hợp qua View/Linked Server/API — KHÔNG cần Playwright); (2) file Excel/Google Sheets các phòng ban — upload qua web vào data lake.

Đây là **demo 1 luồng** để trình sếp duyệt trước khi làm full. Các quyết định đã chốt với user:
- Data BRAVO cho demo = **giả lập** (mock, seeded — số ổn định giữa các lần chạy)
- LLM = **OpenAI API** (user có key) — tool-calling, model đặt trong `.env` (`OPENAI_MODEL`, mặc định `gpt-4o`)
- UI = **web app local FastAPI + HTML/JS thuần** (không build step), style navy giống dashboard CMC sẵn có (`--navy:#1F3864, --accent:#2E5395`), 2 tab: CHAT (sếp) + UPLOAD (phòng ban)
- Phạm vi demo = **cả 2 nguồn**: doanh thu mock BRAVO + KPI Phòng Thiết kế từ file xlsm THẬT upload lên
- Hôm nay = 2026-07-18 (quan trọng cho câu "tính đến thời điểm hiện tại")

File mẫu đã khảo sát trong `d:\ai-agent-erp\`:
- `CMC_P.Thiết kế_Excel master_date 6.7 v1.xlsm`: sheet `OUT_Tong hop` (các block chỉ tiêu × Tháng 1-12), `Checklist_T1..T12` (header row 4, data row 6+: STT, Kênh, Hạng mục, Khách hàng, Kích thước, Xương, Men, Đơn vị, SL yêu cầu, Tổng thực hiện, ~15 cột SL theo tên designer), `IN_Data nhan su` (header row 2), `MAS_Khac`, `CONFIG`...
- `CMC_TKMau_Dashboard_2026.07.05_v1 (2).html`: tham chiếu style (Chart.js 4.4.1, KPI cards, tabs, tiếng Việt)

## Kiến trúc

```
[Browser: static/index.html — tab CHAT + tab UPLOAD]
   │ POST /api/chat            │ POST /api/upload
   ▼                           ▼
[FastAPI app/main.py] ──► [agent.py: OpenAI tool-loop]     [etl/parser_thietke.py]
                             │ tools: get_schema, run_sql        │ openpyxl
                             ▼                                   ▼
                    [DuckDB data/datalake.duckdb]  ◄── [scripts/seed_bravo.py]
```

Server stateless (history hội thoại giữ ở client, gửi kèm mỗi request). DuckDB chọn thay SQLite vì: OLAP columnar, dialect gần Postgres (LLM sinh SQL ít lỗi hơn), đọc thẳng pandas DataFrame, vẫn 1 file duy nhất. Dùng 1 connection toàn cục + `threading.Lock` trong `db.py` (DuckDB khóa file theo process — đủ cho demo 1 user).

## Cấu trúc dự án

```
d:\ai-agent-erp\
├─ .env / .env.example / .gitignore / requirements.txt / README.md
├─ app\
│  ├─ config.py          # load .env, hằng số DB_PATH
│  ├─ db.py              # connection DuckDB + lock, query_df()
│  ├─ main.py            # FastAPI: GET /, POST /api/chat, POST /api/upload, mount /static
│  ├─ agent.py           # vòng lặp tool-calling OpenAI + system prompt tiếng Việt
│  ├─ tools.py           # get_schema(), run_sql() + SQL guard
│  ├─ schema_docs.py     # data dictionary tiếng Việt từng bảng/cột
│  └─ etl\parser_thietke.py + etl\loader.py
├─ scripts\seed_bravo.py
├─ static\index.html + app.js + style.css
├─ data\                 # runtime, gitignored: datalake.duckdb, uploads\
└─ docs\demo_script.md
```

`requirements.txt`: fastapi, uvicorn[standard], python-multipart, duckdb, openpyxl, pandas, openai>=1.30, python-dotenv. Python 3.13 + openpyxl đã có sẵn trên máy. `git init` sau khi có `.gitignore` (KHÔNG commit `.env`, `data/`, file xlsm gốc).

## Schema data lake (DuckDB)

```sql
-- MOCK BRAVO (seed_bravo.py, random.seed(42), DROP+CREATE idempotent)
bravo_sales(ngay_ct DATE, so_ct, ma_kh, ten_kh, kenh, ma_sp, ten_sp, kich_thuoc,
            so_luong_m2, don_gia, doanh_thu, tien_von, lai_gop)
-- kenh ∈ {OEM, Phân phối, Quốc Tế, Dự án}; KH khớp file thiết kế (Fujito, Highlands,
-- Hương Tài, Tân Việt Phát + ~10 KH bịa); gạch 30x30..100x100, đơn giá 120k-450k/m2.
-- Sinh 2025-01-01 → 2026-07-18, 5-20 chứng từ/ngày, trọng số kênh + mùa vụ
-- + hệ số 2026=1.12×2025 → câu "so tháng trước"/"cùng kỳ" có chuyện để kể.

-- PHÒNG THIẾT KẾ (parse từ xlsm thật khi upload)
tk_checklist(row_id BIGINT, nam, thang, stt, kenh, hang_muc, khach_hang, kich_thuoc,
             xuong, men_hieu_ung, don_vi, sl_yeu_cau, tong_thuc_hien)
tk_checklist_nguoi(row_id BIGINT, nam, thang, nguoi_thuc_hien, so_luong)
-- LƯU Ý: STT trong sheet BỊ TRÙNG (vd Checklist_T6 có 2 dòng stt=2) → khóa liên kết
-- là row_id tự sinh khi parse, KHÔNG dùng stt.
tk_tong_hop(nam, khoi_chi_tieu, chi_tieu, thang, gia_tri)   -- melt OUT_Tong hop; lũy kế = SUM lúc query
tk_nhan_su(ma_nv, ten, ngay_sinh, gioi_tinh, chuc_vu, chuc_danh, trang_thai, ngay_vao_lam, ngay_nghi_viec)
dm_uploads(id, file_name, phong_ban, uploaded_at, cac_thang, so_dong, ghi_chu)  -- "cập nhật lần cuối khi nào"
```

## ETL / Upload

`POST /api/upload` (multipart: file + phong_ban):
1. Lưu `data/uploads/{timestamp}_{tên gốc}` — **mở file bằng path do Python xử lý, tránh truyền tên tiếng Việt qua shell** (đã gặp lỗi encoding PowerShell với đúng file này).
2. `parser_thietke.parse(path)` với `openpyxl.load_workbook(data_only=True, read_only=True)` (**bắt buộc `data_only=True`** để lấy giá trị cached của formula):
   - `Checklist_T*`: tháng từ tên sheet (regex `Checklist_T(\d+)`); **dò header row 4 theo TÊN cột** thay vì hardcode index; các cột sau "Tổng thực hiện" = cột designer (tên ở row 4); data từ row 6, bỏ dòng thiếu kenh/hang_muc; melt SL theo người (chỉ khi >0).
   - `OUT_Tong hop`: quét tìm dòng header chứa "Tháng 1"..; dòng title phía trên = khoi_chi_tieu; đọc các dòng chỉ tiêu đến khi gặp dòng trống; bỏ cột "Lũy kế"; lặp cho mọi block xếp chồng.
   - `IN_Data nhan su`: header row 2, data row 3+, đọc đến dòng trống.
   - Bỏ qua CONFIG/DASHBOARD/IN_Top-Flop-Learning/IN_Phoi hop (để full version).
3. `loader.upsert()`: **replace-by-month** (DELETE theo nam+thang rồi INSERT; tk_nhan_su thay toàn bộ snapshot) → re-upload không nhân đôi. Ghi dm_uploads. Trả JSON tóm tắt (số dòng/bảng, các tháng) cho frontend hiển thị card kết quả.

## AI Agent (agent.py + tools.py)

Tools cho OpenAI:
- `get_schema()`: DDL + 3 dòng mẫu/bảng (query trực tiếp) + data dictionary tiếng Việt từ `schema_docs.py`.
- `run_sql(query)`: guard — strip comment, 1 statement duy nhất, phải bắt đầu `SELECT`/`WITH`, blacklist regex `INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|ATTACH|COPY|PRAGMA|INSTALL|LOAD|EXPORT` (word-boundary, case-insensitive), bọc `SELECT * FROM (…) LIMIT 200`. Lỗi DuckDB → trả nguyên error về model để tự sửa SQL. Max 6 vòng lặp tool.

System prompt tiếng Việt: vai trò trợ lý số liệu công ty gạch CMC; **inject "hôm nay là {today}"**; định nghĩa thuật ngữ (lũy kế = YTD, cùng kỳ = same period năm trước, 4 kênh bán); quy trình: get_schema trước → SQL → tự sửa nếu lỗi; câu trả lời cuối là JSON đúng contract:

```json
{"answer_markdown": "...", 
 "table": {"columns": [...], "rows": [...]} | null,
 "chart": {"type": "bar|line|pie|doughnut", "title": "...", "labels": [...], "datasets": [...]} | null}
```

`POST /api/chat` body `{"messages":[...]}` → `{"reply": {...}, "sql_log": [...]}`. Dùng `response_format={"type":"json_object"}` cho lượt trả lời cuối; try/except JSON hỏng → fallback bọc raw text vào answer_markdown. `sql_log` hiện trong `<details>` "Xem SQL" — điểm minh bạch khi demo.

## Frontend (static/)

- `index.html`: appbar navy CMC, 2 tab CHAT/UPLOAD; CDN Chart.js 4.4.1 + marked.min.js.
- CHAT: bubble user/bot, Enter để gửi, spinner "Đang phân tích dữ liệu…"; mỗi reply render: markdown → bảng HTML → `<canvas>` Chart.js (id riêng/message) → `<details>` SQL. History giữ ở biến JS.
- UPLOAD: dropdown phòng ban (demo: "Phòng Thiết kế", phòng khác disabled ghi "giai đoạn sau"), input `.xlsm/.xlsx`, card kết quả import (số dòng, các tháng, thời điểm).

## Kịch bản demo (docs/demo_script.md)

1. "Tổng hợp doanh thu tháng 7 tính đến thời điểm hiện tại" (hiểu hôm nay 18/7)
2. "So sánh doanh thu từng kênh tháng 6 với tháng 5, kênh nào tăng mạnh nhất?" (bar 2 dataset)
3. "Top 5 khách hàng theo doanh thu lũy kế 2026, so với cùng kỳ 2025" (bảng)
4. → Tab UPLOAD: tải file xlsm thiết kế thật → quay lại CHAT
5. "Tháng 6 phòng thiết kế thực hiện bao nhiêu mẫu theo từng kênh?" (data thật vừa upload)
6. "Phòng thiết kế đang có bao nhiêu nhân sự ON? Ai phụ trách nhiều mẫu nhất tháng 6?"
7. "Số liệu phòng thiết kế được cập nhật lần cuối khi nào?" (dm_uploads — thông điệp "dữ liệu tươi")

## Cách thực thi: điều phối Codex CLI headless để tiết kiệm token

Hiện trạng máy: Codex CLI **chưa cài** nhưng `~/.codex/auth.json` + `config.toml` đã có (đăng nhập sẵn từ Codex app/extension) → cài là chạy được ngay: `npm i -g @openai/codex`, kiểm tra bằng `codex login status`.

Phân công:
- **Codex headless** (`codex exec --full-auto -C d:\ai-agent-erp "<spec>"`, chạy tuần tự từng task, mỗi task 1 spec ngắn gọn kèm đường dẫn file cần tạo): viết phần lớn code theo spec — `seed_bravo.py`, `config.py`/`db.py`, `tools.py` + `schema_docs.py`, `agent.py` + `main.py`, toàn bộ frontend `static/*`, `parser_thietke.py` + `loader.py` (spec kèm mô tả layout sheet chính xác đã khảo sát ở trên), README, demo_script.md.
- **Claude (tôi)**: viết spec cho từng task Codex; sau mỗi task chạy/test thực tế (chạy seed + query đối chiếu, chạy parser với file xlsm thật, chạy uvicorn + gọi API); lỗi nhỏ tự sửa trực tiếp, lỗi lớn trả spec sửa lại cho Codex; tích hợp cuối + chạy trọn kịch bản demo; git/GitHub.
- Nếu cài Codex CLI thất bại hoặc `codex exec` không chạy được với auth hiện có → fallback: tôi tự viết code (báo lại user, không dừng việc).

## Trình tự thực hiện (~1-2 ngày)

1. Cài + smoke-test Codex CLI (`npm i -g @openai/codex`, `codex exec` 1 lệnh thử); khung dự án: venv, requirements, .env(.example), .gitignore, git init, config.py, db.py (0.5-1h)
2. [Codex] `seed_bravo.py` → [Claude] chạy seed + query tay lấy đáp số chuẩn ghi vào demo_script.md (1.5h)
3. [Codex theo spec layout chi tiết] `parser_thietke.py` + loader → [Claude] **test độc lập với file thật trước khi gắn web** (block `__main__` in số dòng từng bảng); phần rủi ro cao nhất, làm sớm (3h)
4. [Codex] tools.py + schema_docs.py + agent.py + /api/chat → [Claude] test guard SQL + gọi thử API (2.5h)
5. [Codex] Frontend index.html/app.js/style.css → [Claude] mở browser kiểm tra render (2.5h)
6. [Codex] /api/upload nối parser + card kết quả → [Claude] test upload file thật (1h)
7. [Claude] Chạy trọn kịch bản demo, đối chiếu đáp số, tinh chỉnh schema_docs (không sửa prompt lung tung), README (2h)
8. Đẩy demo lên GitHub tài khoản **bao-mk1** (xem mục dưới) (0.5h)

## Đẩy lên GitHub với tài khoản bao-mk1

`gh` đã đăng nhập sẵn 2 tài khoản (barobaonguyen đang active, bao-mk1 inactive). Các bước:

1. Git config **local cho repo này** (không đụng global): `user.name = bao-mk1`, `user.email = bao-mk1@users.noreply.github.com`.
2. `.gitignore` phải loại: `.env`, `.venv/`, `data/` (DB + uploads), `__pycache__/`, và **2 file gốc chứa dữ liệu thật** (`*.xlsm`, file HTML dashboard có tên nhân sự thật) — không đưa dữ liệu nội bộ công ty lên GitHub.
3. `gh auth switch --user bao-mk1` → `gh repo create ai-agent-erp --private --source . --push` (repo **private** vì là dự án nội bộ doanh nghiệp) → xong `gh auth switch --user barobaonguyen` trả lại trạng thái cũ.
4. Commit message chuẩn, xác nhận push thành công bằng `gh repo view bao-mk1/ai-agent-erp`.

## Kiểm thử end-to-end

- Seed xong: query tay tổng doanh thu 7/2026 đến 18/7 và doanh thu theo kênh T5 vs T6 → ghi đáp số chuẩn để đối chiếu bot.
- `uvicorn app.main:app --reload` → http://127.0.0.1:8000 → upload file xlsm thật → card tóm tắt khớp số dòng parser in ra ở bước test độc lập.
- Chạy 7 câu kịch bản, soi sql_log; model sai chỗ nào → bổ sung giải thích vào schema_docs.py.
- Re-upload cùng file → số dòng không nhân đôi. Câu hỏi ngoài phạm vi → từ chối lịch sự.

## Hướng full version (nêu cuối buổi demo, chưa làm)

(1) Connector BRAVO SQL Server read-only qua View do IT/BRAVO cấp (pyodbc) — hoặc job export Excel định kỳ nếu IT chưa mở; (2) Google Sheets API pull tự động; (3) đăng nhập + phân quyền theo phòng ban; (4) scheduler đồng bộ + cảnh báo dữ liệu trễ; (5) lưu lịch sử hội thoại, bộ câu hỏi mẫu theo vai trò (CEO/KTT); (6) parse thêm IN_Top-Flop-Learning, IN_Phoi hop và template các phòng ban khác.
