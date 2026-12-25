import io
import json
import os
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fpdf import FPDF
from google import genai
from google.genai import types
from pydantic import BaseModel
from pypdf import PdfReader

load_dotenv()

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

api_key = (
    os.getenv("GEMINIAPIKEY")
    or os.getenv("GEMINIIAPIKEY")
    or os.getenv("GEMINI_API_KEY")
)
client = genai.Client(api_key=api_key) if api_key else None


class ExportRequest(BaseModel):
  tipe: str
  judul: str
  ringkasan: list[str] = []
  kuis: list[dict] = []


def bersihkan_teks(teks: str) -> str:
  return str(teks).encode("latin-1", "replace").decode("latin-1")


@app.get("/")
def read_root():
  return FileResponse("static/index.html")


@app.post("/api/analyze")
async def analyze_pdf(file: UploadFile = File(...), jumlah_soal: int = Form(5)):
  if not client:
    raise HTTPException(
        status_code=500, detail="API Key belum diatur di server."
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

    daftar_model = [
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-2.5-pro",
    ]
    response = None
    last_error = None

    for nama_model in daftar_model:
      try:
        response = client.models.generate_content(
            model=nama_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            ),
        )
        if response and response.text:
          break
      except Exception as err:
        last_error = err
        continue

    if not response or not response.text:
      raise HTTPException(
          status_code=503,
          detail=(
              f"Server AI sedang sibuk, silakan coba lagi sebentar. ({last_error})"
          ),
      )

    return json.loads(response.text)

  except HTTPException:
    raise
  except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/download-pdf")
async def download_pdf(data: ExportRequest):
  try:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    if data.tipe == "ringkasan":
      pdf.set_font("Helvetica", "B", 15)
      pdf.multi_cell(
          w=0,
          h=8,
          text=bersihkan_teks(f"RINGKASAN MATERI: {data.judul}"),
          new_x="LMARGIN",
          new_y="NEXT",
      )
      pdf.ln(5)

      pdf.set_font("Helvetica", "", 11)
      for poin in data.ringkasan:
        pdf.multi_cell(
            w=0,
            h=6,
            text=bersihkan_teks(f"- {poin}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3)
      nama_file = "Ringkasan_DocuMind.pdf"
    else:
      pdf.set_font("Helvetica", "B", 15)
      pdf.multi_cell(
          w=0,
          h=8,
          text=bersihkan_teks(f"LATIHAN KUIS: {data.judul}"),
          new_x="LMARGIN",
          new_y="NEXT",
      )
      pdf.ln(5)

      for idx, item in enumerate(data.kuis):
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(
            w=0,
            h=6,
            text=bersihkan_teks(f"{idx + 1}. {item.get('pertanyaan', '')}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font("Helvetica", "", 11)
        for opsi in item.get("pilihan", []):
          pdf.multi_cell(
              w=0,
              h=6,
              text=bersihkan_teks(f"    {opsi}"),
              new_x="LMARGIN",
              new_y="NEXT",
          )
        pdf.ln(4)

      pdf.add_page()
      pdf.set_font("Helvetica", "B", 14)
      pdf.multi_cell(
          w=0,
          h=8,
          text="KUNCI JAWABAN & PEMBAHASAN",
          new_x="LMARGIN",
          new_y="NEXT",
      )
      pdf.ln(4)

      for idx, item in enumerate(data.kuis):
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(
            w=0,
            h=6,
            text=bersihkan_teks(
                f"{idx + 1}. Jawaban: {item.get('jawaban_benar', '')}"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(
            w=0,
            h=6,
            text=bersihkan_teks(
                f"    Pembahasan: {item.get('penjelasan', '')}"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(4)
      nama_file = "Kuis_DocuMind.pdf"

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={nama_file}"},
    )
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Gagal merender PDF: {str(e)}")
