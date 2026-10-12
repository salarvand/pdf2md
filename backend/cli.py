import argparse
import sys
import os
import time

from pdf2md.backend.models import ConversionOptions
from pdf2md.backend.engine.converter import PDFConverter

def parse_pages_arg(pages_str: str) -> list[int]:
    """Parses page ranges like '1-5,8,11-13' into a list of 1-indexed integers."""
    pages = set()
    parts = pages_str.split(",")
    for p in parts:
        p = p.strip()
        if "-" in p:
            start, end = p.split("-", 1)
            pages.update(range(int(start), int(end) + 1))
        elif p.isdigit():
            pages.add(int(p))
    return sorted(list(pages))

def main():
    parser = argparse.ArgumentParser(
        prog="pdf2md",
        description="High-performance, high-quality PDF to Markdown converter."
    )
    parser.add_argument("input", help="Path to input PDF file.")
    parser.add_argument("-o", "--output", help="Output markdown file path (default: <filename>.md)")
    parser.add_argument("--mode", choices=["auto", "fast", "ocr"], default="auto", help="Conversion mode (default: auto)")
    parser.add_argument("--pages", help="Specific pages or ranges to convert (e.g. 1-10,15,20)")
    parser.add_argument("--no-images", action="store_true", help="Disable extracting embedded images")
    parser.add_argument("--no-tables", action="store_true", help="Disable table detection")
    parser.add_argument("--dpi", type=int, default=150, help="DPI for previews and OCR (default: 150)")

    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"Error: File not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    input_path = os.path.abspath(args.input)
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    output_path = os.path.abspath(args.output) if args.output else os.path.join(os.path.dirname(input_path), f"{base_name}.md")
    output_dir = os.path.dirname(output_path)

    pages = parse_pages_arg(args.pages) if args.pages else None

    options = ConversionOptions(
        engine_mode=args.mode,
        extract_images=not args.no_images,
        detect_tables=not args.no_tables,
        pages=pages,
        dpi=args.dpi
    )

    converter = PDFConverter(options)

    print(f"==================================================")
    print(f"  pdf2md Converter")
    print(f"  Input:  {input_path}")
    print(f"  Output: {output_path}")
    print(f"  Mode:   {args.mode.upper()}")
    print(f"==================================================")

    def progress(current, total, msg):
        pct = int(current / total * 100)
        sys.stdout.write(f"\r[{'=' * (pct // 5)}{' ' * (20 - pct // 5)}] {pct}% - {msg}")
        sys.stdout.flush()

    res = converter.convert_file(
        input_path,
        output_dir=output_dir,
        progress_callback=progress
    )

    print("\n")
    if res.success:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(res.markdown)

        speed = round(res.converted_pages / (res.elapsed_seconds if res.elapsed_seconds > 0 else 0.01), 1)
        print(f"[SUCCESS] Converted {res.converted_pages}/{res.total_pages} pages in {res.elapsed_seconds}s ({speed} pages/sec)")
        print(f"Extracted Images: {len(res.images)}")
        print(f"Saved Markdown:   {output_path}")
    else:
        print(f"[ERROR] Conversion failed: {res.error}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
