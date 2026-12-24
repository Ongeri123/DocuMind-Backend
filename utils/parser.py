import fitz  # PyMuPDF
import os

USE_OCR = os.getenv('ENABLE_OCR', 'false').lower() == 'true'

def extract_text(file_bytes: bytes) -> str:
    doc = fitz.open(stream=file_bytes, filetype='pdf')
    full_text = ''

    for page in doc:
        text = page.get_text().strip()

        # fallback to OCR only if explicitly enabled and page has no text
        if len(text) < 50 and USE_OCR:
            try:
                import pytesseract
                from PIL import Image
                import io
                pix = page.get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes('png')))
                text = pytesseract.image_to_string(img)
                img.close()
            except Exception:
                pass

        full_text += text + '\n'

    doc.close()
    return full_text.strip()