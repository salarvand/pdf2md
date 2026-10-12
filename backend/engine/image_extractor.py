import os
import io
import hashlib
import base64
from typing import List, Dict, Any, Optional
import pymupdf as fitz
from PIL import Image

class ImageExtractor:
    """
    Extracts high-resolution images and figures from PDF pages.
    - Deduplicates repeated images across pages (e.g. logos)
    - Filters out tiny icons or decorative line artifacts
    - Generates base64 data URIs for instant Web UI preview
    """

    def __init__(self, output_dir: Optional[str] = None, min_width: int = 120, min_height: int = 120):
        self.output_dir = output_dir
        self.min_width = min_width
        self.min_height = min_height
        self.seen_hashes = {} # md5 -> saved_path
        self.thumbnail_count = 0 # limit base64 previews in JSON response
        if self.output_dir:
            os.makedirs(os.path.join(self.output_dir, "images"), exist_ok=True)

    def extract_page_images(self, doc: fitz.Document, page: fitz.Page, page_num: int) -> List[Dict[str, Any]]:
        """
        Extracts images from a specific page.
        Returns list of metadata dicts.
        """
        results = []
        image_list = page.get_images(full=True)

        for img_idx, img_info in enumerate(image_list, start=1):
            xref = img_info[0]
            try:
                base_image = doc.extract_image(xref)
                if not base_image:
                    continue

                image_bytes = base_image["image"]
                image_ext = base_image["ext"]
                width = base_image["width"]
                height = base_image["height"]

                # Filter out microscopic icons or decorative dividers
                if width < self.min_width or height < self.min_height:
                    continue

                # Convert non-web-standard formats (e.g. jpx, jp2, tiff, pam) to PNG for native browser support
                if image_ext.lower() not in ["png", "jpg", "jpeg", "webp", "gif"]:
                    try:
                        pil_img = Image.open(io.BytesIO(image_bytes))
                        out_buf = io.BytesIO()
                        pil_img.save(out_buf, format="PNG")
                        image_bytes = out_buf.getvalue()
                        image_ext = "png"
                    except Exception:
                        pass

                # Deduplicate repeated elements (like book series header logos)
                img_hash = hashlib.md5(image_bytes).hexdigest()
                
                filename = f"fig_p{page_num}_{img_idx}.{image_ext}"
                rel_path = f"images/{filename}"

                if self.output_dir:
                    if img_hash in self.seen_hashes:
                        rel_path = self.seen_hashes[img_hash]
                    else:
                        full_path = os.path.join(self.output_dir, "images", filename)
                        with open(full_path, "wb") as f:
                            f.write(image_bytes)
                        self.seen_hashes[img_hash] = rel_path

                # Create lightweight thumbnail for Web UI preview (cap at 30 to avoid huge payloads)
                b64_preview = ""
                if self.thumbnail_count < 30:
                    try:
                        pil_img = Image.open(io.BytesIO(image_bytes))
                        pil_img.thumbnail((250, 250))
                        thumb_buffer = io.BytesIO()
                        pil_img.save(thumb_buffer, format="JPEG", quality=70)
                        b64_preview = f"data:image/jpeg;base64,{base64.b64encode(thumb_buffer.getvalue()).decode('utf-8')}"
                        self.thumbnail_count += 1
                    except Exception:
                        pass

                results.append({
                    "filename": filename,
                    "rel_path": rel_path,
                    "width": width,
                    "height": height,
                    "ext": image_ext,
                    "page": page_num,
                    "preview": b64_preview,
                    "markdown_ref": f"![Figure ({width}x{height})]({rel_path})"
                })
            except Exception:
                continue

        return results
