# CMC — Trợ lý số liệu (AI Agent demo)

Demo chatbot cho Ban giám đốc: hỏi đáp số liệu bằng tiếng Việt tự nhiên trên **data lake**
gộp 2 nguồn — (1) dữ liệu bán hàng BRAVO ERP *(demo: giả lập, bản full nối SQL Server read-only)*
và (2) file Excel báo cáo các phòng ban upload qua web.

```
Browser (chat + upload) → FastAPI → agent (LLM tool-calling: get_schema / run_sql)
                                        ↓
                              DuckDB  data/datalake.duckdb
                              ↑ seed_bravo.py     ↑ parser Excel Phòng Thiết kế
```

## Chạy demo

```powershell
# 1. Cài đặt (lần đầu)
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env   # dán GEMINI_API_KEY hoặc OPENAI_API_KEY vào .env

# 2. Sinh dữ liệu BRAVO giả lập (lần đầu hoặc khi muốn reset)
.venv\Scripts\python scripts\seed_bravo.py

# 3. Chạy server
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Mở http://127.0.0.1:8000 — tab **Trợ lý số liệu** để chat, tab **Cập nhật dữ liệu phòng ban**
để upload file Excel master Phòng Thiết kế (.xlsm).

Kịch bản trình diễn 7 bước + đáp số chuẩn: xem [docs/demo_script.md](docs/demo_script.md).

## Cấu trúc

| Đường dẫn | Vai trò |
|---|---|
| `app/main.py` | FastAPI: `/`, `POST /api/chat`, `POST /api/upload` |
| `app/agent.py` | Vòng lặp LLM tool-calling (OpenAI SDK; Gemini qua endpoint OpenAI-compatible) |
| `app/tools.py` | `get_schema()` + `run_sql()` (guard: chỉ SELECT, 1 statement, LIMIT 200) |
| `app/schema_docs.py` | Data dictionary tiếng Việt cho LLM |
| `app/etl/parser_thietke.py` | Parse file Excel master Phòng Thiết kế (openpyxl) |
| `app/etl/loader.py` | Upsert vào DuckDB, replace-by-month, nhật ký `dm_uploads` |
| `scripts/seed_bravo.py` | Sinh dữ liệu BRAVO giả lập (seed cố định) |
| `static/` | UI chat + upload (HTML/JS thuần, Chart.js) |

## Bảo mật & dữ liệu

- `.env` (API key), `data/` (data lake + file upload) và mọi file `*.xlsm/*.xlsx`
  đều nằm trong `.gitignore` — **không đưa dữ liệu nội bộ/key lên git**.
- `run_sql` chỉ cho phép SELECT/WITH, chặn mọi lệnh ghi/DDL, tự LIMIT 200 dòng.
- LLM chỉ nhận: câu hỏi + schema/data dictionary + kết quả truy vấn tổng hợp (đã LIMIT),
  không stream cả bảng dữ liệu thô.

## Hướng bản full (sau khi demo được duyệt)

1. Connector BRAVO SQL Server read-only (View do IT/BRAVO cấp, pyodbc) — BRAVO hỗ trợ
   chính thức tích hợp qua View/Linked Server/API.
2. Đồng bộ Google Sheets phòng ban theo lịch.
3. Đăng nhập + phân quyền theo phòng ban; 4. Scheduler + cảnh báo dữ liệu trễ;
5. Lưu lịch sử hội thoại, câu hỏi mẫu theo vai trò.
