import re
from datetime import datetime
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.config import UPLOAD_DIR
from app.etl import loader, parser_thietke


app = FastAPI(title="CMC Trợ lý số liệu")
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
UPLOAD_PATH = Path(UPLOAD_DIR)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


@app.on_event("startup")
def startup() -> None:
    loader.ensure_tables()


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/chat")
def api_chat(body: ChatRequest) -> JSONResponse:
    # Import muộn để web vẫn khởi động khi chưa cấu hình khóa AI.
    from app import agent

    messages = [message.model_dump() for message in body.messages]
    return JSONResponse(agent.chat(messages))


PHONG_BAN_NAMES = {"thiet_ke": "Phòng Thiết kế"}


def _safe_filename(name: str) -> str:
    original = Path(name).name
    sanitized = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", original).strip(" .")
    return sanitized or "upload.xlsx"


@app.post("/api/upload")
async def api_upload(
    file: UploadFile = File(...),
    phong_ban: str = Form("thiet_ke"),
) -> JSONResponse:
    original_name = file.filename or ""
    suffix = Path(original_name).suffix.lower()
    if suffix not in {".xlsm", ".xlsx"}:
        raise HTTPException(status_code=400, detail="Chỉ chấp nhận file Excel .xlsm hoặc .xlsx.")

    UPLOAD_PATH.mkdir(parents=True, exist_ok=True)
    stored_name = f"{datetime.now():%Y%m%d_%H%M%S}_{_safe_filename(original_name)}"
    destination = UPLOAD_PATH / stored_name
    try:
        # Ghi theo từng khối để không giữ toàn bộ file trong bộ nhớ.
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                output.write(chunk)

        parsed = parser_thietke.parse(destination)
        ten_phong_ban = PHONG_BAN_NAMES.get(phong_ban, phong_ban)
        summary = loader.upsert_thietke(parsed, stored_name, ten_phong_ban)
        return JSONResponse({**summary, "file_name": stored_name, "phong_ban": phong_ban})
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Không thể đọc hoặc nhập file Excel: {exc}",
        ) from exc
    finally:
        await file.close()


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=False)
