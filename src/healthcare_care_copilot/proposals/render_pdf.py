from pathlib import Path


def markdown_to_pdf(md_path: Path, pdf_path: Path) -> bool:
    text = md_path.read_text(encoding="utf-8")
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(str(pdf_path), pagesize=A4)
        width, height = A4
        y = height - 50
        c.setFont("Helvetica", 10)
        for line in text.splitlines():
            if y < 50:
                c.showPage()
                c.setFont("Helvetica", 10)
                y = height - 50
            c.drawString(40, y, line[:110])
            y -= 14
        c.save()
        return True
    except ImportError:
        return False