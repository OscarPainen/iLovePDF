"""Validacion de PDFs: detecta archivos corruptos, vacios o protegidos.

Un PDF que no se pueda leer se considera 'omitible': no revienta el proceso,
solo se registra su nombre para avisar al usuario al final.
"""
from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader


def inspect_pdf(path: str | Path) -> int | None:
    """Numero de paginas del PDF, o None si es invalido/corrupto/protegido."""
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            reader.decrypt("")  # intenta sin contraseña; si no abre, fallara abajo
        n = len(reader.pages)
        return n if n > 0 else None
    except Exception:
        return None


def validate_many(paths) -> tuple[list[tuple[Path, int]], list[str]]:
    """Separa una lista de rutas en (validos, omitidos).

    validos: [(Path, n_paginas)]   omitidos: [nombre_de_archivo]
    """
    valid: list[tuple[Path, int]] = []
    skipped: list[str] = []
    for p in paths:
        p = Path(p)
        pages = inspect_pdf(p)
        if pages is None:
            skipped.append(p.name)
        else:
            valid.append((p, pages))
    return valid, skipped
