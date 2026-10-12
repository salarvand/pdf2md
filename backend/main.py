import os
import io
import uuid
import json
import zipfile
import asyncio
from typing import Optional, List
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse, FileResponse

from pdf2md.backend.models import ConversionOptions, ConversionResult
from pdf2md.backend.engine.converter import PDFConverter

app = FastAPI(
    title="pdf2md Converter API",
    description="High-performance, high-quality PDF to Markdown conversion API",
    version="0.1.0"
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "cache")
os.makedirs(UPLOAD_CACHE_DIR, exist_ok=True)

# In-memory document storage for session
sessions = {}

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "engine": "pdf2md v0.1.0",
        "features": ["multi-column-layout", "table-detection", "rapidocr-onnx", "lossless-images", "katex-math"]
    }

@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    """Uploads a PDF file and caches it for conversion and page preview."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    file_id = str(uuid.uuid4())[:8]
    content = await file.read()

    doc_dir = os.path.join(UPLOAD_CACHE_DIR, file_id)
    os.makedirs(doc_dir, exist_ok=True)
    pdf_path = os.path.join(doc_dir, "input.pdf")

    with open(pdf_path, "wb") as f:
        f.write(content)

    import pymupdf as fitz
    doc = fitz.open(pdf_path)
    page_count = len(doc)
    doc_meta = {
        "title": doc.metadata.get("title", file.filename),
        "author": doc.metadata.get("author", ""),
        "page_count": page_count,
        "file_size": len(content)
    }
    doc.close()

    sessions[file_id] = {
        "filename": file.filename,
        "path": pdf_path,
        "dir": doc_dir,
        "page_count": page_count,
        "meta": doc_meta
    }

    return {
        "file_id": file_id,
        "filename": file.filename,
        "page_count": page_count,
        "file_size_mb": round(len(content) / (1024 * 1024), 2),
        "metadata": doc_meta
    }

@app.get("/api/preview/{file_id}/{page_num}")
async def get_page_preview(file_id: str, page_num: int, dpi: int = 150):
    """Renders a single page of the uploaded PDF as PNG."""
    session = sessions.get(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    converter = PDFConverter()
    try:
        img_bytes = converter.render_page_preview(session["path"], page_num, dpi=dpi)
        return Response(content=img_bytes, media_type="image/png")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# Active background jobs for real-time progress tracking
jobs = {}

def _run_conversion_job(job_id: str, file_id: str, options: ConversionOptions):
    session = sessions.get(file_id)
    if not session:
        jobs[job_id] = {"status": "error", "error": "Session not found"}
        return

    converter = PDFConverter(options)

    def progress_cb(current: int, total: int, msg: str):
        pct = int((current / total) * 100) if total > 0 else 0
        jobs[job_id] = {
            "status": "processing",
            "current": current,
            "total": total,
            "percent": pct,
            "message": f"Processing page {current} of {total} ({pct}%)..."
        }

    try:
        res = converter.convert_file(
            session["path"],
            output_dir=session["dir"],
            progress_callback=progress_cb
        )
        session["result"] = res
        jobs[job_id] = {
            "status": "completed",
            "current": res.converted_pages,
            "total": res.total_pages,
            "percent": 100,
            "message": "Conversion completed successfully!",
            "result": res
        }
    except Exception as e:
        jobs[job_id] = {
            "status": "error",
            "error": str(e),
            "percent": 0,
            "message": f"Error: {str(e)}"
        }

@app.post("/api/convert-start")
async def start_conversion_job(
    file_id: str = Form(...),
    mode: str = Form("auto"),
    extract_images: bool = Form(True),
    detect_tables: bool = Form(True),
    format_math: bool = Form(True),
    pages: Optional[str] = Form(None)
):
    """Spawns an asynchronous conversion job and returns job_id for progress polling."""
    session = sessions.get(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    target_pages = None
    if pages:
        parts = pages.split(",")
        target_pages = []
        for p in parts:
            if "-" in p:
                s, e = p.split("-")
                target_pages.extend(range(int(s), int(e) + 1))
            elif p.strip().isdigit():
                target_pages.append(int(p.strip()))

    options = ConversionOptions(
        engine_mode=mode, # type: ignore
        extract_images=extract_images,
        detect_tables=detect_tables,
        format_math=format_math,
        pages=target_pages
    )

    job_id = str(uuid.uuid4())[:8]
    total_pgs = len(target_pages) if target_pages else session["page_count"]
    jobs[job_id] = {
        "status": "processing",
        "current": 0,
        "total": total_pgs,
        "percent": 0,
        "message": f"Initializing conversion for {total_pgs} pages..."
    }

    asyncio.create_task(asyncio.to_thread(_run_conversion_job, job_id, file_id, options))
    return {"job_id": job_id, "total_pages": total_pgs}

@app.get("/api/progress/{job_id}")
async def get_job_progress(job_id: str):
    """Returns current progress of the conversion job."""
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {
        "status": job["status"],
        "current": job.get("current", 0),
        "total": job.get("total", 0),
        "percent": job.get("percent", 0),
        "message": job.get("message", ""),
        "error": job.get("error")
    }

@app.get("/api/result/{job_id}")
async def get_job_result(job_id: str):
    """Returns the finished result of the conversion job."""
    job = jobs.get(job_id)
    if not job or job["status"] != "completed":
        raise HTTPException(status_code=400, detail="Job is not completed yet.")
    return job["result"]

@app.post("/api/convert")
async def convert_pdf(
    file_id: str = Form(...),
    mode: str = Form("auto"),
    extract_images: bool = Form(True),
    detect_tables: bool = Form(True),
    format_math: bool = Form(True),
    pages: Optional[str] = Form(None)
):
    """Direct conversion endpoint for fallback or simple requests."""
    session = sessions.get(file_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    target_pages = None
    if pages:
        parts = pages.split(",")
        target_pages = []
        for p in parts:
            if "-" in p:
                s, e = p.split("-")
                target_pages.extend(range(int(s), int(e) + 1))
            elif p.strip().isdigit():
                target_pages.append(int(p.strip()))

    options = ConversionOptions(
        engine_mode=mode, # type: ignore
        extract_images=extract_images,
        detect_tables=detect_tables,
        format_math=format_math,
        pages=target_pages
    )

    converter = PDFConverter(options)
    res = converter.convert_file(
        session["path"],
        output_dir=session["dir"]
    )

    session["result"] = res
    return res

@app.get("/api/download/{file_id}/zip")
async def download_zip(file_id: str):
    """Packages markdown and extracted images into a downloadable zip file."""
    session = sessions.get(file_id)
    if not session or "result" not in session:
        raise HTTPException(status_code=404, detail="No converted document found.")

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        # Write markdown
        zf.writestr("document.md", session["result"].markdown)
        
        # Write images if exist
        images_dir = os.path.join(session["dir"], "images")
        if os.path.exists(images_dir):
            for img_name in os.listdir(images_dir):
                img_path = os.path.join(images_dir, img_name)
                zf.write(img_path, arcname=f"images/{img_name}")

    zip_buffer.seek(0)
    base_name = os.path.splitext(session["filename"])[0]
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{base_name}_markdown.zip"'}
    )

@app.get("/images/{filename}")
async def serve_image(filename: str):
    """Serves extracted images for markdown previews and converts JPX to PNG on-the-fly."""
    candidates = []
    # 1. Search in active sessions
    for session in sessions.values():
        candidates.append(os.path.join(session["dir"], "images", filename))
    # 2. Search in upload cache
    if os.path.exists(UPLOAD_CACHE_DIR):
        for doc_id in os.listdir(UPLOAD_CACHE_DIR):
            candidates.append(os.path.join(UPLOAD_CACHE_DIR, doc_id, "images", filename))
    # 3. Search in workspace images folder
    candidates.append(os.path.join(os.path.dirname(__file__), "..", "images", filename))

    for path in candidates:
        if os.path.exists(path):
            # If jpx format, convert on the fly to png for browser compatibility
            if filename.lower().endswith((".jpx", ".jp2")):
                try:
                    from PIL import Image
                    img = Image.open(path)
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    buf.seek(0)
                    return Response(content=buf.getvalue(), media_type="image/png")
                except Exception:
                    pass
            return FileResponse(path)

    # If requested as png but only jpx exists on disk
    if filename.lower().endswith(".png"):
        base_name_no_ext = os.path.splitext(filename)[0]
        for alt_ext in [".jpx", ".jp2", ".jpeg", ".jpg"]:
            alt_filename = f"{base_name_no_ext}{alt_ext}"
            for c in candidates:
                alt_path = os.path.join(os.path.dirname(c), alt_filename)
                if os.path.exists(alt_path):
                    try:
                        from PIL import Image
                        img = Image.open(alt_path)
                        buf = io.BytesIO()
                        img.save(buf, format="PNG")
                        buf.seek(0)
                        return Response(content=buf.getvalue(), media_type="image/png")
                    except Exception:
                        pass

    raise HTTPException(status_code=404, detail="Image not found")

# Static files for frontend
frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
