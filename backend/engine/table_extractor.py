import re
from typing import List, Dict, Any, Tuple
import pymupdf as fitz

class TableExtractor:
    """
    Extracts structured tables from PDF pages using MuPDF's native
    lattice (vector lines) and stream (whitespace gaps) table recognition.
    Converts tables into clean GitHub Flavored Markdown (GFM) pipe tables.
    """

    @staticmethod
    def extract_tables_from_page(page: fitz.Page) -> List[Dict[str, Any]]:
        """
        Locates all tables on a page and returns their bounding boxes and markdown representations.
        """
        extracted = []
        try:
            tabs = page.find_tables()
            for tab in tabs:
                bbox = tab.bbox # (x0, y0, x1, y1)
                df_rows = tab.extract() # List of lists of cell text
                if not df_rows or len(df_rows) < 1:
                    continue

                md_table = TableExtractor.rows_to_markdown(df_rows)
                if md_table:
                    extracted.append({
                        "bbox": bbox,
                        "rows": len(df_rows),
                        "cols": len(df_rows[0]) if df_rows else 0,
                        "markdown": md_table
                    })
        except Exception:
            # Fallback if table detection fails on non-standard page
            pass

        return extracted

    @staticmethod
    def rows_to_markdown(rows: List[List[Any]]) -> str:
        """
        Converts 2D list of row strings to clean GFM markdown table.
        Replaces newlines within cells with <br> to preserve table integrity.
        """
        if not rows:
            return ""

        # Normalize cells
        normalized_rows = []
        for r in rows:
            normalized_row = []
            for cell in r:
                if cell is None:
                    c_str = ""
                else:
                    c_str = str(cell).strip()
                    # Replace internal line breaks with <br>
                    c_str = c_str.replace('\r\n', ' <br> ').replace('\n', ' <br> ')
                    # Escape pipes in cell content
                    c_str = c_str.replace('|', r'\|')
                normalized_row.append(c_str)
            normalized_rows.append(normalized_row)

        if not normalized_rows:
            return ""

        col_count = max(len(r) for r in normalized_rows)
        # Pad shorter rows
        for r in normalized_rows:
            while len(r) < col_count:
                r.append("")

        # Header row
        header = normalized_rows[0]
        # Check if header is empty; if so, create generic headers
        if all(c == "" for c in header):
            header = [f"Col {i+1}" for i in range(col_count)]
            data_rows = normalized_rows
        else:
            data_rows = normalized_rows[1:] if len(normalized_rows) > 1 else []

        # Separator row
        separator = ["---"] * col_count

        lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(separator) + " |"
        ]

        for r in data_rows:
            lines.append("| " + " | ".join(r) + " |")

        return "\n".join(lines)
