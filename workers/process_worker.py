"""Hilos de procesamiento (QThread) para no congelar la ventana.

Dos fases, dos workers:
  - ExtractWorker: extrae el comprimido a un temporal, busca y valida los PDFs,
    y devuelve la lista para mostrarla ANTES de unir.
  - MergeWorker: une los PDFs (en el orden que decida el usuario) y reporta
    progreso.

El directorio temporal creado por ExtractWorker se entrega a la ventana, que es
quien lo limpia (al cargar otro archivo o al cerrar). Si la extraccion falla, el
worker limpia su propio temporal antes de emitir el error.
"""
from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from core.extractor import ExtractionError, UnsupportedFormatError, extract, find_pdfs
from core.pdf_merger import MergeError, merge
from core.validators import validate_many

# pypdf avisa por consola al toparse con PDFs corruptos (que igual omitimos).
# Silenciamos esos warnings para no ensuciar la salida.
logging.getLogger("pypdf").setLevel(logging.ERROR)


class ExtractWorker(QThread):
    """Extrae + lista PDFs. Emite finished(valid, skipped, tempdir) o error(msg).

    valid: [(Path, n_paginas)]   skipped: [nombre]   tempdir: str
    """

    finished = Signal(object, object, str)
    error = Signal(str)

    def __init__(self, archive_path: str):
        super().__init__()
        self.archive_path = archive_path

    def run(self) -> None:
        tmp = tempfile.mkdtemp(prefix="pdfunif_")
        try:
            extract(self.archive_path, tmp)
            pdfs = find_pdfs(tmp)
            if not pdfs:
                self._fail(tmp, "El archivo comprimido no contiene ningun PDF.")
                return

            valid, skipped = validate_many(pdfs)
            if not valid:
                self._fail(
                    tmp,
                    "Encontramos archivos PDF, pero ninguno se pudo abrir. "
                    "Puede que esten dañados.",
                )
                return

            self.finished.emit(valid, skipped, tmp)
        except (UnsupportedFormatError, ExtractionError) as e:
            self._fail(tmp, str(e))
        except Exception:
            self._fail(tmp, "Ocurrio un problema inesperado al leer el archivo.")

    def _fail(self, tmp: str, message: str) -> None:
        shutil.rmtree(tmp, ignore_errors=True)
        self.error.emit(message)


class MergeWorker(QThread):
    """Une los PDFs. Emite progress(actual, total), finished(salida, skipped) o error(msg)."""

    progress = Signal(int, int)
    finished = Signal(str, object)
    error = Signal(str)

    def __init__(self, pdf_paths, output_path: str, separator: str):
        super().__init__()
        self.pdf_paths = pdf_paths
        self.output_path = output_path
        self.separator = separator

    def run(self) -> None:
        try:
            skipped = merge(
                self.pdf_paths,
                self.output_path,
                self.separator,
                self.progress.emit,
            )
            self.finished.emit(self.output_path, skipped)
        except MergeError as e:
            self.error.emit(str(e))
        except Exception:
            self.error.emit("No pudimos generar el PDF final. Intenta de nuevo.")


if __name__ == "__main__":
    # Auto-check end-to-end: se llama a run() directamente (mismo hilo), asi los
    # signals se entregan de forma sincrona. Zip con 2 PDFs reales -> union.
    import zipfile

    from PySide6.QtCore import QCoreApplication
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    app = QCoreApplication([])
    tmp = Path(tempfile.mkdtemp())
    for i in (1, 2):
        c = canvas.Canvas(str(tmp / f"d{i}.pdf"), pagesize=A4)
        c.drawString(72, 720, f"x{i}")
        c.showPage()
        c.save()
    archive = tmp / "a.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(tmp / "d1.pdf", "d1.pdf")
        zf.write(tmp / "d2.pdf", "d2.pdf")

    got: dict = {}
    ew = ExtractWorker(str(archive))
    ew.finished.connect(lambda v, s, t: got.update(valid=v, skipped=s, tmp=t))
    ew.error.connect(lambda m: got.update(error=m))
    ew.run()
    assert "valid" in got, got
    assert len(got["valid"]) == 2, got["valid"]
    print("ExtractWorker OK:", [p.name for p, _ in got["valid"]])

    out = tmp / "out.pdf"
    prog: list = []
    mw = MergeWorker([p for p, _ in got["valid"]], str(out), "name")
    mw.progress.connect(lambda a, b: prog.append((a, b)))
    mw.finished.connect(lambda o, s: got.update(out=o, mskipped=s))
    mw.error.connect(lambda m: got.update(merror=m))
    mw.run()
    assert got.get("out") and out.exists(), got
    assert prog[-1] == (2, 2), prog
    print("MergeWorker OK: progreso", prog, "->", out.name)
