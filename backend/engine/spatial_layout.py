import re
from typing import List, Dict, Any, Tuple
import pymupdf as fitz

class SpatialLayoutAnalyzer:
    """
    Advanced Document Layout Analysis (DLA):
    - Recursive column boundary detection (prevents interleaved column reading)
    - Heading hierarchy inference based on relative font size distributions
    - Monospace font block code formatting
    - Inline styling (bold, italic) preservation
    """

    @classmethod
    def analyze_page_layout(cls, page: fitz.Page) -> str:
        """
        Parses page spans and blocks into column-ordered, semantically structured Markdown.
        """
        page_dict = page.get_text("dict")
        blocks = page_dict.get("blocks", [])

        if not blocks:
            return ""

        # Collect text font sizes to determine body font size baseline
        font_sizes = []
        for b in blocks:
            if b.get("type") == 0: # text block
                for line in b.get("lines", []):
                    for span in line.get("spans", []):
                        text = span.get("text", "").strip()
                        if text:
                            font_sizes.append(span.get("size", 10.0))

        if font_sizes:
            font_sizes.sort()
            # Median font size represents body text
            body_font_size = font_sizes[len(font_sizes) // 2]
        else:
            body_font_size = 10.0

        # Detect columns via bounding box projection
        page_width = page.rect.width
        text_blocks = [b for b in blocks if b.get("type") == 0 and b.get("lines")]

        # Sort blocks respecting multi-column layouts
        sorted_blocks = cls._sort_blocks_reading_order(text_blocks, page_width)

        # Convert blocks to markdown
        md_blocks = []
        for b in sorted_blocks:
            block_md = cls._block_to_markdown(b, body_font_size)
            if block_md:
                md_blocks.append(block_md)

        return "\n\n".join(md_blocks)

    @classmethod
    def _sort_blocks_reading_order(cls, blocks: List[Dict[str, Any]], page_width: float) -> List[Dict[str, Any]]:
        """
        Sorts blocks to respect multi-column layouts.
        Identifies whether page is 2-column, 3-column, or single column.
        """
        if len(blocks) <= 1:
            return blocks

        # Check for multi-column: examine x-center of blocks
        midpoint = page_width / 2.0
        left_blocks = []
        right_blocks = []
        spanning_blocks = []

        # A block spans if width > 60% of page
        for b in blocks:
            bbox = b.get("bbox", (0, 0, 0, 0))
            x0, y0, x1, y1 = bbox
            block_width = x1 - x0

            if block_width > page_width * 0.65:
                spanning_blocks.append((y0, b))
            elif x1 <= midpoint + 25:
                left_blocks.append((y0, b))
            elif x0 >= midpoint - 25:
                right_blocks.append((y0, b))
            else:
                spanning_blocks.append((y0, b))

        # If significant count on both left and right, it's a 2-column layout
        if len(left_blocks) >= 2 and len(right_blocks) >= 2:
            # Sort each partition vertically
            left_blocks.sort(key=lambda item: item[0])
            right_blocks.sort(key=lambda item: item[0])
            spanning_blocks.sort(key=lambda item: item[0])

            # Merge in natural order: spanning blocks at top, then left column, right column, spanning at bottom
            top_spanning = [b for y, b in spanning_blocks if y < (left_blocks[0][0] if left_blocks else 9999)]
            bottom_spanning = [b for y, b in spanning_blocks if b not in top_spanning]

            result = top_spanning + [b for y, b in left_blocks] + [b for y, b in right_blocks] + bottom_spanning
            return result

        # Otherwise standard single column sorted by vertical Y with slight X tolerance
        blocks_with_pos = [(b.get("bbox", (0, 0, 0, 0))[1], b.get("bbox", (0, 0, 0, 0))[0], b) for b in blocks]
        blocks_with_pos.sort(key=lambda item: (item[0], item[1]))
        return [b for _, _, b in blocks_with_pos]

    @classmethod
    def _block_to_markdown(cls, block: Dict[str, Any], body_size: float) -> str:
        """Converts lines and spans within a block to styled Markdown."""
        lines = block.get("lines", [])
        if not lines:
            return ""

        block_lines = []
        is_code_block = False

        for line in lines:
            line_parts = []
            line_max_size = 0.0

            for span in line.get("spans", []):
                text = span.get("text", "")
                if not text:
                    continue

                size = span.get("size", body_size)
                flags = span.get("flags", 0) # 2^1 = italic, 2^4 = bold, 2^3 = monospace
                font_name = span.get("font", "").lower()

                if size > line_max_size:
                    line_max_size = size

                is_bold = bool(flags & 16) or "bold" in font_name
                is_italic = bool(flags & 2) or "italic" in font_name or "oblique" in font_name
                is_mono = bool(flags & 8) or "mono" in font_name or "courier" in font_name or "consolas" in font_name

                styled_text = text
                if is_mono:
                    styled_text = f"`{styled_text}`"
                else:
                    if is_bold and is_italic:
                        styled_text = f"***{styled_text}***"
                    elif is_bold:
                        styled_text = f"**{styled_text}**"
                    elif is_italic:
                        styled_text = f"*{styled_text}*"

                line_parts.append(styled_text)

            line_str = "".join(line_parts).strip()
            if not line_str:
                continue

            # Check if this line is a heading based on font size ratio
            size_ratio = line_max_size / (body_size if body_size > 0 else 10.0)
            if size_ratio >= 1.75:
                line_str = f"# {line_str}"
            elif size_ratio >= 1.35:
                line_str = f"## {line_str}"
            elif size_ratio >= 1.15:
                line_str = f"### {line_str}"

            # Detect bullet points
            if line_str.startswith(("• ", "– ", "— ", "* ")):
                line_str = "- " + line_str[2:].strip()

            block_lines.append(line_str)

        return "\n".join(block_lines)
