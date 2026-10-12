import pytest
from pdf2md.backend.models import ConversionOptions, ConversionResult
from pdf2md.backend.engine.cleaner import ContentCleaner
from pdf2md.backend.engine.table_extractor import TableExtractor

def test_models_default():
    opts = ConversionOptions()
    assert opts.engine_mode == "auto"
    assert opts.extract_images is True
    assert opts.detect_tables is True

def test_cleaner_dehyphenation():
    sample_text = "This is a demon-\nstration of the sys-\ntem in action."
    cleaned = ContentCleaner.clean_page_text(sample_text)
    assert "demonstration" in cleaned
    assert "system" in cleaned

def test_cleaner_page_number_removal():
    sample_text = "Page 14\n\nSome introductory content here.\n\n- 14 -"
    cleaned = ContentCleaner.clean_page_text(sample_text)
    assert "Some introductory content here." in cleaned
    assert "Page 14" not in cleaned

def test_table_to_markdown():
    rows = [
        ["Header 1", "Header 2", "Header 3"],
        ["Row 1 Col 1", "Row 1 Col 2\nLine 2", "100"],
        ["Row 2 Col 1", "Row 2 Col 2", "200"]
    ]
    md = TableExtractor.rows_to_markdown(rows)
    assert "| Header 1 | Header 2 | Header 3 |" in md
    assert "| --- | --- | --- |" in md
    assert "Row 1 Col 2 <br> Line 2" in md
    assert "| Row 2 Col 1 | Row 2 Col 2 | 200 |" in md

def test_cleaner_merge_pages():
    p1 = "First page content."
    p2 = "Second page content."
    merged = ContentCleaner.merge_pages([p1, p2])
    assert "<!-- Page 1 -->" in merged
    assert "First page content." in merged
    assert "<!-- Page 2 -->" in merged
    assert "Second page content." in merged
    assert "---" in merged

def test_api_endpoints():
    from fastapi.testclient import TestClient
    from pdf2md.backend.main import app
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"
    html_res = client.get("/")
    assert html_res.status_code == 200
    assert "PDF2MD" in html_res.text

