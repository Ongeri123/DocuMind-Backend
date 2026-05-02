import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io

def extract_text(file_bytes: bytes) -> str:
    doc = fitz.open(stream=file_bytes, filetype='pdf')
    full_text = ''

    for page in doc:
        text = page.get_text().strip()

        # fallback to OCR if page returns less than 50 chars
        if len(text) < 50:
            try:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes('png')))
                text = pytesseract.image_to_string(img)
            except Exception:
                pass

        full_text += text + '\n'

    return full_text.strip()