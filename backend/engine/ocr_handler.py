import io
import re
from typing import Optional, List, Tuple, Any
import pymupdf as fitz
from PIL import Image

class OCRHandler:
    """
    Handles Optical Character Recognition (OCR) for scanned or image-heavy PDF pages
    using lightweight RapidOCR ONNX models (CPU-friendly, no GPU required).
    Optimized for LLM reading and RAG document ingestion.
    """

    def __init__(self):
        self._engine = None

    def _get_engine(self):
        if self._engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
                self._engine = RapidOCR()
            except Exception:
                self._engine = False
        return self._engine

    def is_scanned_page(self, page: fitz.Page, min_char_threshold: int = 120) -> bool:
        """
        Determines whether a page is likely scanned or image-based.
        Strips domain watermarks first to prevent false negatives on watermarked scans.
        """
        text = page.get_text("text").strip()
        # Clean out common watermarks (e.g. lcenglish.ir, www.domain.com)
        cleaned = re.sub(r'\b[a-zA-Z0-9.-]+\.(ir|com|org|net|edu|io|co|uk)\b', '', text, flags=re.IGNORECASE).strip()

        # If sparse real text and page has embedded images, it is a scan
        if len(cleaned) < min_char_threshold and len(page.get_images()) > 0:
            return True

        if len(cleaned) < 20:
            return True

        return False

    def ocr_page(self, page: fitz.Page, dpi: int = 150) -> str:
        """
        Renders page as image and runs OCR, reconstructing structured Markdown with column awareness.
        """
        engine = self._get_engine()
        if not engine:
            return page.get_text("text")

        try:
            pix = page.get_pixmap(dpi=dpi)
            img_bytes = pix.tobytes("png")
            result, _ = engine(img_bytes)

            if not result:
                return ""

            page_width = pix.width
            midpoint = page_width / 2.0

            # Filter low confidence
            valid_boxes = [b for b in result if b[2] >= 0.4]
            if not valid_boxes:
                return ""

            # Check if multi-column: count items clearly on left vs right
            left_boxes = []
            right_boxes = []
            spanning_boxes = []

            for b in valid_boxes:
                poly = b[0]
                min_x = min(pt[0] for pt in poly)
                max_x = max(pt[0] for pt in poly)
                box_width = max_x - min_x

                if box_width > page_width * 0.65:
                    spanning_boxes.append(b)
                elif max_x <= midpoint + 40:
                    left_boxes.append(b)
                elif min_x >= midpoint - 40:
                    right_boxes.append(b)
                else:
                    spanning_boxes.append(b)

            is_multi_column = (len(left_boxes) >= 5 and len(right_boxes) >= 5)

            if is_multi_column:
                # Top spanning, then left column, right column, bottom spanning
                left_min_y = min((min(pt[1] for pt in b[0]) for b in left_boxes), default=0)
                top_span = [b for b in spanning_boxes if min(pt[1] for pt in b[0]) < left_min_y]
                bot_span = [b for b in spanning_boxes if b not in top_span]

                top_lines = self._boxes_to_lines(top_span)
                left_lines = self._boxes_to_lines(left_boxes)
                right_lines = self._boxes_to_lines(right_boxes)
                bot_lines = self._boxes_to_lines(bot_span)

                all_lines = top_lines + left_lines + right_lines + bot_lines
            else:
                all_lines = self._boxes_to_lines(valid_boxes)

            # Format lines into structured Markdown for LLMs/RAG
            return self._format_markdown_lines(all_lines)

        except Exception as e:
            return page.get_text("text")

    def _boxes_to_lines(self, boxes: List[Any]) -> List[str]:
        """Groups bounding boxes into horizontal lines."""
        if not boxes:
            return []

        b_list = []
        for b in boxes:
            poly, text, conf = b
            min_y = min(p[1] for p in poly)
            min_x = min(p[0] for p in poly)
            # Normalize fullwidth punctuation
            text = text.replace('\uff1a', ':').replace('（', '(').replace('）', ')')
            b_list.append((min_y, min_x, text))

        b_list.sort(key=lambda item: item[0])

        lines = []
        current_line = []
        current_y = None

        for y, x, text in b_list:
            if current_y is None or abs(y - current_y) < 16:
                current_line.append((x, text))
                current_y = y if current_y is None else (current_y + y) / 2
            else:
                current_line.sort(key=lambda item: item[0])
                line_str = " ".join(t for _, t in current_line).strip()
                if line_str:
                    lines.append(line_str)
                current_line = [(x, text)]
                current_y = y

        if current_line:
            current_line.sort(key=lambda item: item[0])
            line_str = " ".join(t for _, t in current_line).strip()
            if line_str:
                lines.append(line_str)

        return lines

    def _format_markdown_lines(self, lines: List[str]) -> str:
        """Converts OCR lines to clean Markdown with heading and paragraph structure."""
        formatted = []
        for line in lines:
            line_str = line.strip()
            if not line_str:
                continue

            # Strip watermarks
            if re.match(r'^\s*lcenglish\.ir\s*$', line_str, re.IGNORECASE):
                continue
            if re.match(r'^\s*[a-zA-Z0-9.-]+\.(ir|com|org|net|edu)\s*$', line_str, re.IGNORECASE):
                continue

            # Detect uppercase titles (e.g. CONTENTS, THE BODY, EXPAND YOUR VOCABULARY)
            is_all_caps = (line_str.isupper() and len(line_str) >= 4 and not line_str.isdigit())
            if is_all_caps and len(line_str) < 40:
                formatted.append(f"## {line_str}")
                continue

            # Detect numbered unit or lesson items (e.g. 01 Meaning and style, 24 Food)
            if re.match(r'^\d{1,2}\s+[A-Za-z]', line_str):
                formatted.append(f"- **{line_str}**")
                continue

            # Detect bullet points
            if line_str.startswith(('•', '-', '*')):
                formatted.append(f"- {line_str.lstrip('•-* ')}")
                continue

            formatted.append(line_str)

        return "\n\n".join(formatted)
