import json
import os
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from pypdf import PdfReader

load_dotenv()

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None

@app.get("/")
def read_root():
  return FileResponse("static/index.html")

@app.post("/api/analyze")
async def analyze_pdf(file: UploadFile = File(...), jumlah_soal: int = Form(5)):
  if not client:
    raise HTTPException(
        status_code=500, detail="API Key belum diatur di file .env server."
    )

  if not file.filename.endswith(".pdf"):
    raise HTTPException(status_code=400, detail="File harus berformat PDF.")

  try:
    reader = PdfReader(file.file)
    teks_materi = ""
    for page in reader.pages:
      teks_materi += (page.extract_text() or "") + "\n"

    if len(teks_materi.strip()) < 50:
      raise HTTPException(
          status_code=400, detail="Teks dalam PDF terlalu sedikit atau kosong."
      )

    prompt = f"""
        Kamu adalah asisten akademik cerdas. Berdasarkan teks berikut, buatkan:
        1. Ringkasan materi yang komprehensif dalam poin-poin terstruktur.
        2. {jumlah_soal} soal kuis pilihan ganda (A, B, C, D) beserta kunci jawaban dan pembahasannya.

        Kembalikan HANYA dalam format JSON valid:
        {{
            "judul_dokumen": "Judul singkat berdasarkan materi",
            "ringkasan": ["poin 1", "poin 2"],
            "kuis": [
                {{
                    "pertanyaan": "Pertanyaan?",
                    "pilihan": ["A. ...", "B. ...", "C. ...", "D. ..."],
                    "jawaban_benar": "A. ...",
                    "penjelasan": "Penjelasan jawaban"
                }}
            ]
        }}

        Teks Materi:
        {teks_materi[:20000]}
        """

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        ),
    )

    return json.loads(response.text)

  except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))
