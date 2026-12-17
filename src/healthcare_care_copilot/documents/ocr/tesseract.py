from io import BytesIO


def extract_image_text(image_bytes: bytes, lang: str = "eng") -> str:
    try:
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "Image OCR requires pip install -e '.[ocr]' and tesseract binary on PATH"
        ) from exc

    image = Image.open(BytesIO(image_bytes))
    return (pytesseract.image_to_string(image, lang=lang) or "").strip()