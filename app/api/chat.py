from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from app.schemas.chat import ClearHistoryResponse
from app.services.document_service import extract_text_from_upload
from app.services.llm_service import stream_llm_sse
from app.storage.chat_memory import clear_session

router = APIRouter(prefix="/chat", tags=["Chat"])

CONTRACT_ANALYSIS_PROMPT = """Quyidagi shartnoma matnini tahlil qiling.

Muhim: javobni faqat o'zbek tilida yozing.
Shartnoma boshqa tilda bo'lsa ham, tahlil, tushuntirish va tavsiyalar o'zbekcha bo'lsin.

Toping va tushuntiring:
- xavfli bandlar
- yashirin majburiyatlar
- adolatsiz shartlar

Har bir xavfli qism uchun qisqa tushuntirish va tavsiya bering.

--- Shartnoma matni ---
{contract_text}"""


def _validate_session_id(session_id: str) -> str:
    cleaned = session_id.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="session_id bo'sh bo'lishi mumkin emas")
    if len(cleaned) > 128:
        raise HTTPException(status_code=400, detail="session_id juda uzun")
    return cleaned


@router.post(
    "",
    summary="Shartnoma tahlili (SSE stream)",
    description=(
        "Har bir user uchun `session_id` majburiy. "
        "Matn (`message`) va/yoki shartnoma fayli (`file`: PDF, DOC, DOCX) yuboring. "
        "Javob `text/event-stream` (SSE) ko'rinishida chunk-chunk keladi. "
        "Fayllar diskka saqlanmaydi."
    ),
    responses={
        200: {
            "content": {
                "text/event-stream": {
                    "schema": {"type": "string"},
                    "example": 'data: {"content":"Xavfli"}\n\ndata: {"content":" band"}\n\ndata: [DONE]\n\n',
                }
            },
            "description": "SSE stream: har chunk `data: {\"content\":\"...\"}`, oxiri `data: [DONE]`",
        }
    },
)
async def chat(
    session_id: str = Form(
        ...,
        description="Frontend yaratadigan unique ID (masalan UUID). Har bir user/tab uchun alohida.",
    ),
    message: str | None = Form(
        default=None,
        description="Ixtiyoriy matn yoki qo'shimcha savol",
    ),
    file: UploadFile | None = File(
        default=None,
        description="Shartnoma fayli: .pdf, .doc yoki .docx (diskka saqlanmaydi)",
    ),
):
    sid = _validate_session_id(session_id)
    cleaned_message = message.strip() if message else None
    contract_text: str | None = None

    if file is not None and file.filename:
        contract_text = await extract_text_from_upload(file)

    if contract_text:
        if cleaned_message:
            prompt = f"{cleaned_message}\n\n{CONTRACT_ANALYSIS_PROMPT.format(contract_text=contract_text)}"
        else:
            prompt = CONTRACT_ANALYSIS_PROMPT.format(contract_text=contract_text)
    elif cleaned_message:
        prompt = cleaned_message
    else:
        raise HTTPException(status_code=400, detail="Xabar yoki fayl yuborilishi kerak")

    return StreamingResponse(
        stream_llm_sse(sid, prompt),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete(
    "/history",
    response_model=ClearHistoryResponse,
    summary="Chat history ni tozalash",
    description=(
        "Frontend refresh / sahifa yuklanganda chaqiring. "
        "Shu `session_id` uchun backenddagi chat history o'chiriladi."
    ),
)
async def clear_history(
    session_id: str = Query(
        ...,
        description="Tozalanishi kerak bo'lgan session_id",
    ),
):
    sid = _validate_session_id(session_id)
    existed = clear_session(sid)
    return ClearHistoryResponse(cleared=True, existed=existed)
