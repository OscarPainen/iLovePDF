"""Union de PDFs con paginas separadoras.

- Une los PDFs en el orden recibido.
- Inserta una pagina separadora A4 ENTRE documentos (nunca antes del primero
  ni despues del ultimo).
- Un PDF que falle al leerse se omite y se registra, sin abortar el resto.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Callable

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

A4_W, A4_H = A4  # puntos (595 x 842 aprox.)


class MergeError(Exception):
    """No se pudo generar el PDF final (mensaje ya legible)."""


def _separator_page(title: str, number: int) -> BytesIO:
    """PDF A4 de una pagina: nombre del documento centrado + 'Documento N'."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)

    # Titulo (nombre del documento), envuelto si es largo, centrado verticalmente.
    c.setFont("Helvetica-Bold", 26)
    lines = simpleSplit(title, "Helvetica-Bold", 26, A4_W - 120)
    line_h = 34
    start_y = A4_H / 2 + (len(lines) - 1) * line_h / 2
    for i, line in enumerate(lines):
        c.drawCentredString(A4_W / 2, start_y - i * line_h, line)

    c.setFont("Helvetica", 15)
    c.drawCentredString(A4_W / 2, start_y - len(lines) * line_h - 10, f"Documento {number}")

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def _add_separator(writer: PdfWriter, mode: str, title: str, number: int) -> None:
    if mode == "blank":
        writer.add_blank_page(width=A4_W, height=A4_H)
    else:  # "name"
        reader = PdfReader(_separator_page(title, number))
        writer.add_page(reader.pages[0])


def merge(
    pdf_paths,
    output_path: str | Path,
    separator: str = "name",
    progress: Callable[[int, int], None] | None = None,
) -> list[str]:
    """Une los PDFs de pdf_paths (en ese orden) en output_path.

    separator: 'name' (default) | 'blank' | 'none'.
    progress(actual, total): callback opcional por documento.
    Devuelve la lista de nombres omitidos por corrupcion.
    """
    writer = PdfWriter()
    skipped: list[str] = []
    total = len(pdf_paths)
    doc_number = 0

    for i, path in enumerate(pdf_paths, start=1):
        path = Path(path)
        if progress:
            progress(i, total)
        try:
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                reader.decrypt("")
            pages = reader.pages
            _ = len(pages)  # fuerza la lectura para detectar corrupcion
        except Exception:
            skipped.append(path.name)
            continue

        doc_number += 1
        if doc_number > 1 and separator != "none":
            _add_separator(writer, separator, path.stem, doc_number)
        for page in pages:
            writer.add_page(page)

    if doc_number == 0:
        raise MergeError(
            "Ninguno de los PDF se pudo abrir. Puede que esten dañados."
        )

    with open(output_path, "wb") as f:
        writer.write(f)
    return skipped


if __name__ == "__main__":
    # Auto-check: 3 PDFs validos + 1 corrupto -> union con separadores 'name'.
    import tempfile

    from core.validators import validate_many

    tmp = Path(tempfile.mkdtemp())

    def make_pdf(p: Path, text: str) -> None:
        c = canvas.Canvas(str(p), pagesize=A4)
        c.drawString(72, 720, text)
        c.showPage()
        c.save()

    paths = []
    for i in range(1, 4):
        p = tmp / f"doc{i}.pdf"
        make_pdf(p, f"contenido {i}")
        paths.append(p)
    corrupt = tmp / "roto.pdf"
    corrupt.write_bytes(b"%PDF-1.4 basura no valida")
    paths.append(corrupt)

    valid, skipped_val = validate_many(paths)
    assert [p.name for p, _ in valid] == ["doc1.pdf", "doc2.pdf", "doc3.pdf"], valid
    assert skipped_val == ["roto.pdf"], skipped_val

    out = tmp / "unificado.pdf"
    skipped = merge(paths, out, separator="name")
    assert skipped == ["roto.pdf"], skipped
    # 3 docs (1 pag c/u) + 2 separadores = 5 paginas
    assert len(PdfReader(str(out)).pages) == 5, len(PdfReader(str(out)).pages)
    print("pdf_merger OK: 5 paginas, omitidos:", skipped)
