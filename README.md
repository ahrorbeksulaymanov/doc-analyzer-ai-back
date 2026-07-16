# Contract Analyzer API

AI shartnoma tahlilchisi (FastAPI + Ollama). PDF/DOC/DOCX yoki matn yuborasiz — xavfli bandlar o‘zbekcha chiqadi (SSE stream).

## Nima bor

- `POST /chat` — matn/fayl tahlili (stream)
- `DELETE /chat/history` — session history tozalash
- Session bo‘yicha alohida chat memory (RAM)
- Fayllar diskka saqlanmaydi
- Faqat shartnoma tahlili, default o‘zbek tili

## Talablar

- Python 3.11+
- [Ollama](https://ollama.com/) + model:

```bash
ollama pull qwen3:8b
```

## Run

```bash
python -m venv .venv
.\.venv\Scripts\activate          # Windows
# source .venv/bin/activate       # macOS/Linux

pip install -r requirements.txt
uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000  
- Docs: http://127.0.0.1:8000/docs
