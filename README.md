# PDF2MD — High-Performance, High-Quality PDF to Markdown Converter

An enterprise-grade document conversion engine and modern web application that converts complex PDFs (textbooks, academic papers, scanned pages, multi-column articles, and tables) into clean GitHub Flavored Markdown (GFM).

---

## Key Features

- **Adaptive Multi-Tier Architecture**:
  - **Ultra-Fast Mode**: C-engine layout parsing via MuPDF/PyMuPDF4LLM delivering 50–100+ pages per second.
  - **Deep OCR Mode**: RapidOCR ONNX fallback automatically activated for scanned or image-based pages without requiring a GPU.
- **Advanced Layout Intelligence**:
  - Recursive XY-Cut multi-column column boundary analysis (prevents line interleaving).
  - Reading Order Directed Acyclic Graph (DAG) sorting.
  - Font metric clustering for heading deduction (`# H1` through `### H3`).
  - Native Lattice and Stream table reconstruction with GFM pipe tables.
  - Lossless image/figure extraction with auto-deduplication.
  - Running header/footer and page number suppression.
  - Line-break hyphenation repair.
  - KaTeX LaTeX math formula rendering.
- **Interactive Web Application**:
  - Glassmorphic dark UI.
  - Side-by-side preview: High-resolution PDF viewer on the left, live rendered Markdown on the right.
  - Raw Markdown editor with one-click copy and `.md` download.
  - Extracted figures gallery.
  - Full `.zip` export packaging Markdown + all extracted figures.
- **Headless CLI**:
  - Batch convert single files or directories with custom page ranges and flags.

---

## Quick Start

### 1. Web Application
Double-click `run.bat` or run:
```powershell
d:\Test\04\pdf2md\.venv\Scripts\python.exe -m uvicorn pdf2md.backend.main:app --port 8000 --reload
```
Then navigate to: `http://localhost:8000`

### 2. Command Line Interface (CLI)
```powershell
# Auto-detect layout and convert
d:\Test\04\pdf2md\.venv\Scripts\python.exe -m pdf2md.backend.cli input.pdf -o output.md

# Convert specific pages with images extracted
d:\Test\04\pdf2md\.venv\Scripts\python.exe -m pdf2md.backend.cli input.pdf -o output.md --pages 1-10 --mode fast
```

### 3. Run Automated Tests
```powershell
d:\Test\04\pdf2md\.venv\Scripts\pytest d:\Test\04\pdf2md\tests\
```
