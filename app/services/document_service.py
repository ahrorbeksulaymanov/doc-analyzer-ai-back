import io
import re
from pathlib import Path

import olefile
from docx import Document
from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_TEXT_LENGTH = 50_000


async def extract_text_from_upload(file: UploadFile) -> str:
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Faqat PDF, DOC yoki DOCX fayllar qabul qilinadi: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    content = await file.read()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Fayl hajmi 10 MB dan oshmasligi kerak")

    if not content:
        raise HTTPException(status_code=400, detail="Fayl bo'sh")

    try:
        if extension == ".pdf":
            text = _extract_pdf(content)
        elif extension == ".docx":
            text = _extract_docx(content)
        else:
            text = _extract_doc(content)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Fayldan matn ajratib bo'lmadi: {exc}",
        ) from exc

    text = _normalize_text(text)

    if not text:
        raise HTTPException(status_code=400, detail="Fayldan matn topilmadi")

    if len(text) > MAX_TEXT_LENGTH:
        text = text[:MAX_TEXT_LENGTH] + "\n\n[Matn qisqartirildi — fayl juda katta]"

    return text


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_pdf(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    parts = []

    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            parts.append(page_text)

    return "\n".join(parts)


def _extract_docx(content: bytes) -> str:
    document = Document(io.BytesIO(content))
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text)

    return "\n".join(parts)


def _extract_doc(content: bytes) -> str:
    if not olefile.isOleFile(io.BytesIO(content)):
        raise HTTPException(status_code=400, detail="Noto'g'ri DOC fayl formati")

    ole = olefile.OleFileIO(io.BytesIO(content))

    if not ole.exists("WordDocument"):
        raise HTTPException(status_code=400, detail="DOC fayl ichida matn topilmadi")

    word_document = ole.openstream("WordDocument").read()
    decoded = word_document.decode("utf-16-le", errors="ignore")
    chunks = re.findall(r"[\w\s.,;:!?()\-\"'\u0400-\u04FF\u0600-\u06FF]{5,}", decoded)
    text = " ".join(dict.fromkeys(chunks)).strip()

    if len(text) < 20:
        raise HTTPException(
            status_code=400,
            detail="DOC fayldan matn ajratib bo'lmadi. Iltimos, faylni DOCX yoki PDF formatiga o'tkazing",
        )

    return text
