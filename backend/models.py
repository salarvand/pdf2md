from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field

class ConversionOptions(BaseModel):
    engine_mode: Literal["auto", "fast", "ocr"] = Field(
        default="auto",
        description="Conversion engine: 'auto' (detects scanned pages), 'fast' (pure digital C layout), 'ocr' (ONNX OCR forced)."
    )
    extract_images: bool = Field(default=True, description="Whether to extract embedded figures and diagrams.")
    detect_tables: bool = Field(default=True, description="Whether to recognize and format GFM tables.")
    format_math: bool = Field(default=True, description="Whether to recognize LaTeX math expressions ($...$, $$...$$).")
    clean_headers_footers: bool = Field(default=True, description="Whether to filter out repetitive running headers/footers.")
    clean_hyphenation: bool = Field(default=True, description="Whether to repair words split across line breaks.")
    pages: Optional[List[int]] = Field(default=None, description="Specific page numbers (1-indexed) to convert. None means all.")
    dpi: int = Field(default=150, description="DPI resolution for rendered page previews and extracted figures.")

class PageChunk(BaseModel):
    page_number: int
    text: str
    images: List[str] = []
    tables_count: int = 0
    is_scanned: bool = False

class ConversionResult(BaseModel):
    success: bool
    markdown: str
    total_pages: int
    converted_pages: int
    elapsed_seconds: float
    images: List[Dict[str, Any]] = [] # [{name, path, url, width, height, preview}]
    metadata: Dict[str, Any] = {}
    error: Optional[str] = None
