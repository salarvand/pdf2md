import re
from typing import List

class ContentCleaner:
    """
    Cleans up raw extracted text:
    - Removes running headers, footers, page numbers, and website watermarks
    - Repairs hyphenated words split across lines
    - Normalizes markdown whitespace and heading spacing for LLM/RAG ingestion
    """

    PAGE_NUM_PATTERNS = [
        re.compile(r'^\s*page\s+\d+(\s+of\s+\d+)?\s*$', re.IGNORECASE),
        re.compile(r'^\s*\d+\s*/\s*\d+\s*$'),
        re.compile(r'^\s*-\s*\d+\s*-\s*$'),
        re.compile(r'^\s*\d+\s*$'),
    ]

    WATERMARK_PATTERNS = [
        re.compile(r'^\s*lcenglish\.ir\s*$', re.IGNORECASE),
        re.compile(r'^\s*https?://\S+\s*$', re.IGNORECASE),
        re.compile(r'^\s*www\.[a-zA-Z0-9.-]+\s*$', re.IGNORECASE),
        re.compile(r'^\s*[a-zA-Z0-9.-]+\.(ir|com|org|net|edu|io)\s*$', re.IGNORECASE),
    ]

    @classmethod
    def clean_page_text(cls, text: str, page_num: int = 1) -> str:
        """Cleans extracted page markdown."""
        if not text:
            return ""

        lines = text.splitlines()
        filtered_lines = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                filtered_lines.append("")
                continue

            # Check for isolated page number
            if any(p.match(stripped) for p in cls.PAGE_NUM_PATTERNS):
                continue

            # Check for website watermark (e.g. lcenglish.ir)
            if any(p.match(stripped) for p in cls.WATERMARK_PATTERNS):
                continue

            filtered_lines.append(line)

        cleaned = "\n".join(filtered_lines)

        # De-hyphenate words broken by line breaks: e.g. "com-\nplete" -> "complete"
        cleaned = re.sub(
            r'([A-Za-z]{2,})-\s*\n\s*([a-z]{2,})',
            r'\1\2',
            cleaned
        )

        # Clean consecutive blank lines (limit to max 2 newlines)
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)

        return cleaned.strip()

    @classmethod
    def merge_pages(cls, pages_markdown: List[str]) -> str:
        """Joins multiple page markdown strings cleanly with page separation comments."""
        merged_sections = []
        for i, page_md in enumerate(pages_markdown, start=1):
            cleaned = cls.clean_page_text(page_md, page_num=i)
            if cleaned:
                merged_sections.append(f"<!-- Page {i} -->\n\n{cleaned}")

        full_md = "\n\n---\n\n".join(merged_sections)
        full_md = re.sub(r'\n{4,}', '\n\n\n', full_md)
        return full_md.strip()
