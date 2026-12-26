import io
import json
import os
from docx import Document
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fpdf import FPDF
from google import genai
from google.genai import types
from pptx import Presentation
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

MAX_FILE_SIZE = 5 * 1024 * 1024  # Batas maksimal 5 MB

class ExportRequest(BaseModel):
  tipe: str
  judul: str
  ringkasan: list[str] = []
  kuis: list[dict] = []

def bersihkan_teks(teks: str) -> str:
  return str(teks).encode("latin-1", "replace").decode("latin-1")

def ekstrak_teks_dokumen(file_bytes: bytes, nama_file: str) -> str:
  ext = os.path.splitext(nama_file.lower())[1]
  buffer = io.BytesIO(file_bytes)
  teks = ""

  if ext == ".pdf":
    reader = PdfReader(buffer)
    for page in reader.pages:
      teks += (page.extract_text() or "") + "\n"

  elif ext == ".docx":
    doc = Document(buffer)
    for para in doc.paragraphs:
      if para.text.strip():
        teks += para.text + "\n"
    for table in doc.tables:
      for row in table.rows:
        teks += " | ".join(cell.text.strip() for cell in row.cells) + "\n"

  elif ext == ".pptx":
    prs = Presentation(buffer)
    for idx, slide in enumerate(prs.slides, start=1):
      teks += f"\n--- Slide {idx} ---\n"
      for shape in slide.shapes:
        if shape.has_text_frame:
          teks += shape.text_frame.text + "\n"
      if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
        catatan = slide.notes_slide.notes_text_frame.text.strip()
        if catatan:
          teks += f"[Catatan Slide: {catatan}]\n"

  elif ext in [".txt", ".md"]:
    teks = file_bytes.decode("utf-8", errors="replace")

  else:
    raise HTTPException(
        status_code=400,
        detail=(
            "Format file tidak didukung. Gunakan PDF, DOCX, PPTX, TXT, atau MD."
        ),
    )

  return teks

@app.get("/")
def read_root():
  return FileResponse("static/index.html")

@app.post("/api/analyze")
async def analyze_document(
    file: UploadFile = File(...), jumlah_soal: int = Form(5)
):
  if not client:
    raise HTTPException(
        status_code=500, detail="API Key belum diatur di server."
    )

  try:
    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
      raise HTTPException(
          status_code=400, detail="Ukuran file terlalu besar (Maksimal 5 MB)."
      )

    teks_materi = ekstrak_teks_dokumen(file_bytes, file.filename or "")

    if len(teks_materi.strip()) < 50:
      raise HTTPException(
          status_code=400,
          detail="Teks dalam dokumen terlalu sedikit atau kosong.",
      )

    prompt = f"""
        Kamu adalah asisten akademik cerdas. Berdasarkan teks materi berikut, buatkan:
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
        {teks_materi[:25000]}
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
