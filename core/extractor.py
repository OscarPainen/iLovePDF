"""Deteccion de formato y extraccion de archivos comprimidos.

El formato se detecta por los *magic bytes* (contenido real), no por la
extension, para no fallar si el archivo esta mal nombrado.

Formatos soportados: ZIP, TAR (incl. .gz/.bz2/.xz), 7Z y RAR.
Los mensajes de las excepciones ya estan en lenguaje humano: la capa de UI
puede mostrarlos tal cual.
"""
from __future__ import annotations

import re
import tarfile
import zipfile
from pathlib import Path


class UnsupportedFormatError(Exception):
    """El archivo no es un comprimido reconocido."""


class ExtractionError(Exception):
    """El comprimido no se pudo extraer (dañado, protegido, etc.)."""


# --- Deteccion de formato --------------------------------------------------

def detect_format(path: str | Path) -> str | None:
    """Devuelve 'zip', 'tar', '7z', 'rar' o None segun los magic bytes."""
    with open(path, "rb") as f:
        head = f.read(512)

    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        return "zip"
    if head[:6] == b"7z\xbc\xaf\x27\x1c":
        return "7z"
    if head[:6] == b"Rar!\x1a\x07":
        return "rar"
    # gzip / bzip2 / xz: los tratamos como tar comprimido (tarfile r:* resuelve).
    # ponytail: un .gz/.bz2/.xz que no sea tar fallara al extraer -> ExtractionError.
    if head[:2] == b"\x1f\x8b" or head[:3] == b"BZh" or head[:6] == b"\xfd7zXZ\x00":
        return "tar"
    if head[257:262] == b"ustar":  # tar plano (magic en offset 257)
        return "tar"
    return None


# --- Extraccion ------------------------------------------------------------

def extract(archive_path: str | Path, dest_dir: str | Path) -> str:
    """Extrae el comprimido a dest_dir. Devuelve el formato detectado.

    Lanza UnsupportedFormatError o ExtractionError (mensajes ya legibles).
    """
    fmt = detect_format(archive_path)
    if fmt is None:
        raise UnsupportedFormatError(
            "No reconocimos el formato de este archivo. "
            "Formatos aceptados: ZIP, TAR, 7Z y RAR."
        )

    dest = Path(dest_dir)
    try:
        if fmt == "zip":
            _extract_zip(archive_path, dest)
        elif fmt == "tar":
            _extract_tar(archive_path, dest)
        elif fmt == "7z":
            _extract_7z(archive_path, dest)
        elif fmt == "rar":
            _extract_rar(archive_path, dest)
    except (UnsupportedFormatError, ExtractionError):
        raise
    except Exception as e:  # traduce cualquier error tecnico a lenguaje humano
        raise ExtractionError(
            "No pudimos abrir este archivo comprimido. "
            "Puede estar dañado o incompleto."
        ) from e
    return fmt


def _assert_safe(names: list[str], dest: Path) -> None:
    """Evita 'zip slip': ningun miembro debe escapar de dest (../ o rutas abs.)."""
    dest = dest.resolve()
    for name in names:
        target = (dest / name).resolve()
        if not target.is_relative_to(dest):
            raise ExtractionError(
                "El archivo comprimido contiene rutas no seguras y no se abrira."
            )


def _extract_zip(archive_path: str | Path, dest: Path) -> None:
    with zipfile.ZipFile(archive_path) as zf:
        # zipfile.extractall ya neutraliza rutas absolutas y '..'.
        zf.extractall(dest)


def _extract_tar(archive_path: str | Path, dest: Path) -> None:
    with tarfile.open(archive_path, "r:*") as tf:
        _assert_safe(tf.getnames(), dest)
        tf.extractall(dest)


def _extract_7z(archive_path: str | Path, dest: Path) -> None:
    import py7zr

    with py7zr.SevenZipFile(archive_path, "r") as zf:
        _assert_safe(zf.getnames(), dest)
        zf.extractall(dest)


def _extract_rar(archive_path: str | Path, dest: Path) -> None:
    import rarfile

    try:
        with rarfile.RarFile(archive_path) as rf:
            _assert_safe(rf.namelist(), dest)
            rf.extractall(dest)
    except rarfile.RarCannotExec as e:
        raise ExtractionError(
            "Para abrir archivos .rar se necesita 'unrar' instalado en el "
            "sistema. Prueba con un .zip o instala esa herramienta."
        ) from e


# --- Busqueda de PDFs ------------------------------------------------------

def _natural_key(path: Path):
    """Clave de orden natural: 'doc2' < 'doc10' (no orden ASCII crudo)."""
    parts = re.split(r"(\d+)", path.name.lower())
    return [int(p) if p.isdigit() else p for p in parts]


def find_pdfs(root: str | Path) -> list[Path]:
    """Busca .pdf recursivamente y los devuelve en orden natural por nombre."""
    pdfs = [p for p in Path(root).rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"]
    return sorted(pdfs, key=_natural_key)


if __name__ == "__main__":
    # Auto-check: crea un zip con PDFs (falsos) en subcarpetas y verifica
    # deteccion + busqueda recursiva + orden natural.
    import tempfile

    tmp = Path(tempfile.mkdtemp())
    archive = tmp / "prueba.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("doc10.pdf", "%PDF-1.4 fake")
        zf.writestr("sub/doc2.pdf", "%PDF-1.4 fake")
        zf.writestr("notas.txt", "no soy pdf")

    assert detect_format(archive) == "zip", "deteccion zip fallo"

    out = tmp / "out"
    out.mkdir()
    assert extract(archive, out) == "zip"

    pdfs = find_pdfs(out)
    names = [p.name for p in pdfs]
    assert names == ["doc2.pdf", "doc10.pdf"], f"orden/busqueda mal: {names}"
    print("extractor OK:", names)
