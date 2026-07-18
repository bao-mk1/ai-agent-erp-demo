import json
from datetime import datetime
from typing import Any

from openai import OpenAI

from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from app.tools import get_schema, run_sql


client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_schema",
            "description": "Lấy schema, dữ liệu mẫu và data dictionary tiếng Việt của data lake CMC.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_sql",
            "description": "Chạy 1 câu SELECT DuckDB trên data lake, chỉ đọc và tối đa 200 dòng.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "Câu SQL SELECT DuckDB"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]

_WEEKDAYS = ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]

SYSTEM_PROMPT = """Bạn là trợ lý phân tích số liệu của công ty gạch ốp lát CMC, trả lời
cho Ban giám đốc bằng tiếng Việt với giọng chuyên nghiệp, ngắn gọn.

HÔM NAY LÀ {today}. Các cụm “tháng này” và “đến thời điểm hiện tại” phải hiểu theo
ngày này.

Thuật ngữ nghiệp vụ:
- Lũy kế = cộng dồn từ đầu năm.
- Cùng kỳ = cùng khoảng thời gian năm trước.
- Bốn kênh bán hàng: OEM, Phân phối, Quốc Tế, Dự án.

Quy trình bắt buộc:
- Nếu chưa biết schema trong hội thoại, gọi get_schema trước.
- Viết SQL theo dialect DuckDB. Nếu run_sql trả error, sửa SQL và thử lại.
- TUYỆT ĐỐI không bịa số; mọi con số trong câu trả lời phải xuất phát từ run_sql.
- Với số tiền lớn, diễn đạt theo tỷ/triệu đồng (ưu tiên "tỷ đồng" khi số ≥ 1 tỷ,
  ví dụ 11.821.850.000 → "11,82 tỷ đồng"), có phân cách dễ đọc và kèm nhận xét
  ngắn về tăng, giảm hoặc điểm nổi bật.
- Nếu câu hỏi ngoài phạm vi dữ liệu, từ chối lịch sự và nói rõ dữ liệu hiện có.

TRẢ LỜI CUỐI phải là JSON thuần, không đặt trong markdown fence, đúng contract:
{{"answer_markdown":"string — nhận xét/kết luận, markdown",
"table":{{"columns":["..."],"rows":[["...",123]]}} hoặc null,
"chart":{{"type":"bar|line|pie|doughnut","title":"...","labels":["..."],
"datasets":[{{"label":"...","data":[1,2]}}]}} hoặc null}}

Chỉ dùng chart khi so sánh hoặc xu hướng thực sự có ý nghĩa; dùng bảng khi liệt kê.
Nếu câu trả lời chỉ có một con số thì table và chart đều là null.
"""


def extract_json(text: str) -> dict:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start >= 0 and end >= start:
        try:
            return json.loads(cleaned[start : end + 1])
        except (json.JSONDecodeError, TypeError):
            pass
    return {"answer_markdown": text, "table": None, "chart": None}


def _today_text() -> str:
    now = datetime.now()
    return f"{_WEEKDAYS[now.weekday()]}, ngày {now:%d/%m/%Y}"


def chat(messages: list[dict]) -> dict:
    sql_log: list[dict[str, Any]] = []
    try:
        msgs: list[Any] = [
            {"role": "system", "content": SYSTEM_PROMPT.format(today=_today_text())},
            *messages,
        ]
        for _ in range(6):
            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=msgs,
                tools=TOOLS,
            )
            message = response.choices[0].message
            if message.tool_calls:
                msgs.append(message.model_dump(exclude_none=True))
                for tool_call in message.tool_calls:
                    try:
                        args = json.loads(tool_call.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    if tool_call.function.name == "get_schema":
                        result: Any = get_schema()
                    elif tool_call.function.name == "run_sql":
                        query = args.get("query", "")
                        result = run_sql(query)
                        entry = {"query": query, "ok": "error" not in result}
                        if "error" in result:
                            entry["error"] = result["error"]
                        else:
                            entry["n_rows"] = len(result.get("rows", []))
                        sql_log.append(entry)
                    else:
                        result = {"error": f"Tool không được hỗ trợ: {tool_call.function.name}"}
                    msgs.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(result, ensure_ascii=False, default=str),
                        }
                    )
                continue

            parsed = extract_json(message.content or "")
            return {"reply": parsed, "sql_log": sql_log}

        return {
            "reply": {
                "answer_markdown": "Xin lỗi, câu hỏi này khá phức tạp; vui lòng tách thành các câu hỏi nhỏ hơn.",
                "table": None,
                "chart": None,
            },
            "sql_log": sql_log,
        }
    except Exception as exc:
        return {
            "reply": {
                "answer_markdown": (
                    f"⚠️ Lỗi kết nối AI: {exc}. "
                    "Kiểm tra OPENAI_API_KEY trong file .env."
                ),
                "table": None,
                "chart": None,
            },
            "sql_log": [],
        }
