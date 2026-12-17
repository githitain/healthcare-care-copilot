def classify_document(content_type: str, filename: str) -> str:
    low = filename.lower()
    if content_type == "application/pdf" or low.endswith(".pdf"):
        return "referral_pdf"
    if content_type.startswith("image/") or low.endswith((".png", ".jpg", ".jpeg", ".webp")):
        return "referral_scan"
    return "unknown"