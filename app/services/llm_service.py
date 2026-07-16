import json
from collections.abc import Iterator

from ollama import chat

from app.storage.chat_memory import get_or_create_messages


def stream_llm(session_id: str, message: str) -> Iterator[str]:
    """Model javobini chunk bo'yicha yield qiladi va yakunida history ga yozadi."""
    messages = get_or_create_messages(session_id)

    messages.append(
        {
            "role": "user",
            "content": message,
        }
    )

    parts: list[str] = []

    for chunk in chat(
        model="qwen3:8b",
        messages=messages,
        stream=True,
    ):
        piece = chunk.message.content or ""
        if not piece:
            continue
        parts.append(piece)
        yield piece

    messages.append(
        {
            "role": "assistant",
            "content": "".join(parts),
        }
    )


def stream_llm_sse(session_id: str, message: str) -> Iterator[str]:
    """SSE formatida stream: data: {"content":"..."}\n\n va oxirida data: [DONE]\n\n"""
    try:
        for piece in stream_llm(session_id, message):
            payload = json.dumps({"content": piece}, ensure_ascii=False)
            yield f"data: {payload}\n\n"
        yield "data: [DONE]\n\n"
    except Exception as exc:
        error_payload = json.dumps({"error": str(exc)}, ensure_ascii=False)
        yield f"data: {error_payload}\n\n"
        yield "data: [DONE]\n\n"
