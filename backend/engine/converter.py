import os
import time
import io
import pymupdf as fitz
from typing import Optional, List, Dict, Any, Callable, AsyncGenerator

from pdf2md.backend.models import ConversionOptions, ConversionResult
from pdf2md.backend.engine.cleaner import ContentCleaner
from pdf2md.backend.engine.table_extractor import TableExtractor
from pdf2md.backend.engine.image_extractor import ImageExtractor
from pdf2md.backend.engine.spatial_layout import SpatialLayoutAnalyzer
from pdf2md.backend.engine.ocr_handler import OCRHandler

class PDFConverter:
    """
    Adaptive Multi-Tier PDF to Markdown Converter:
    - Tier 1: C-speed PyMuPDF4LLM + MuPDF native table and layout analysis
    - Tier 2: RapidOCR ONNX fallback for scanned pages and images
    - Header/Footer filtering and line de-hyphenation
    - Lossless image extraction and deduplication
    - Real-time page-by-page progress callback
    """

    def __init__(self, options: Optional[ConversionOptions] = None):
        self.options = options or ConversionOptions()
        self.ocr_handler = OCRHandler()

    def convert_file(
        self,
        pdf_path_or_bytes: str | bytes,
        output_dir: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> ConversionResult:
        """
        Synchronously converts a PDF document to Markdown.
        """
        start_time = time.time()
        
        if isinstance(pdf_path_or_bytes, bytes):
            doc = fitz.open(stream=pdf_path_or_bytes, filetype="pdf")
        else:
            doc = fitz.open(pdf_path_or_bytes)

        total_pages = len(doc)
        if total_pages == 0:
            return ConversionResult(
                success=False,
                markdown="",
                total_pages=0,
                converted_pages=0,
                elapsed_seconds=0,
                error="PDF document has 0 pages."
            )

        # Determine target pages
        if self.options.pages:
            target_page_indices = [p - 1 for p in self.options.pages if 1 <= p <= total_pages]
        else:
            target_page_indices = list(range(total_pages))

        image_extractor = ImageExtractor(output_dir=output_dir) if self.options.extract_images else None
        all_images = []
        page_markdowns = []


        for step_idx, page_idx in enumerate(target_page_indices, start=1):
            page_num = page_idx + 1
            page = doc[page_idx]

            if progress_callback:
                progress_callback(step_idx, len(target_page_indices), f"Processing page {page_num} of {total_pages}...")

            # 1. Check if page is scanned or image-heavy
            is_scanned = self.ocr_handler.is_scanned_page(page)
            use_ocr = (self.options.engine_mode == "ocr") or (self.options.engine_mode == "auto" and is_scanned)

            page_md = ""
            if use_ocr:
                # OCR Engine Tier (for scanned / image-only documents)
                page_md = self.ocr_handler.ocr_page(page, dpi=self.options.dpi)
            else:
                # High-Speed Native Tier (C-speed spatial layout with column and font inference)
                page_md = SpatialLayoutAnalyzer.analyze_page_layout(page)

                # 2. Extract tables if enabled
                if self.options.detect_tables and "|" not in page_md:
                    tables = TableExtractor.extract_tables_from_page(page)
                    if tables:
                        table_blocks = [t["markdown"] for t in tables]
                        page_md += "\n\n" + "\n\n".join(table_blocks)

            # 3. Extract images if enabled
            if image_extractor:
                extracted = image_extractor.extract_page_images(doc, page, page_num)
                if extracted:
                    all_images.extend(extracted)
                    # Only insert image references into markdown for native digital documents
                    # On scanned pages, the page image is the background, so omit image references for clean LLM/RAG text
                    if not use_ocr:
                        img_refs = "\n\n" + "\n\n".join(item["markdown_ref"] for item in extracted)
                        page_md += img_refs

            # 4. Clean line breaks and formatting
            cleaned_page = ContentCleaner.clean_page_text(page_md, page_num)
            page_markdowns.append(cleaned_page)

        # Merge all pages
        full_markdown = ContentCleaner.merge_pages(page_markdowns)
        elapsed = round(time.time() - start_time, 2)

        metadata = {
            "title": doc.metadata.get("title", ""),
            "author": doc.metadata.get("author", ""),
            "subject": doc.metadata.get("subject", ""),
            "creator": doc.metadata.get("creator", ""),
            "page_count": total_pages,
            "images_extracted": len(all_images)
        }

        # Write output markdown file if output_dir specified
        if output_dir:
            out_file = os.path.join(output_dir, "document.md")
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(full_markdown)

        doc.close()

        return ConversionResult(
            success=True,
            markdown=full_markdown,
            total_pages=total_pages,
            converted_pages=len(target_page_indices),
            elapsed_seconds=elapsed,
            images=all_images,
            metadata=metadata
        )

    def render_page_preview(self, pdf_path_or_bytes: str | bytes, page_num: int, dpi: int = 150) -> bytes:
        """
        Renders a single page as PNG image bytes for side-by-side preview in the Web UI.
        """
        if isinstance(pdf_path_or_bytes, bytes):
            doc = fitz.open(stream=pdf_path_or_bytes, filetype="pdf")
        else:
            doc = fitz.open(pdf_path_or_bytes)

        if page_num < 1 or page_num > len(doc):
            doc.close()
            raise ValueError(f"Page {page_num} out of bounds (1-{len(doc)})")

        page = doc[page_num - 1]
        pix = page.get_pixmap(dpi=dpi)
        img_bytes = pix.tobytes("png")
        doc.close()
        return img_bytes
