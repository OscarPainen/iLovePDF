"""Sistema de diseño centralizado: paleta, tipografia, iconos y stylesheet Qt.

Fuente unica de la apariencia. La capa de UI (main_window.py) solo consume de
aqui: colores, la hoja de estilos y los iconos SVG (renderizados con QtSvg, que
ya viene con PySide6 — sin dependencias extra ni emojis).
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# --- Paleta ----------------------------------------------------------------
BG = "#FFFFFF"           # fondo principal
SURFACE = "#F7F7F8"      # tarjetas y zonas
BORDER = "#E4E4E7"       # bordes sutiles
TEXT_PRIMARY = "#18181B"    # titulos y texto principal
TEXT_SECONDARY = "#71717A"  # descripciones y metadatos
ACCENT = "#18181B"       # acento (negro elegante)
ACCENT_HOVER = "#27272A"
SUCCESS = "#16A34A"      # solo confirmaciones
SUCCESS_BG = "#F0FAF3"   # verde muy sutil para el bloque de resultado
DANGER = "#DC2626"       # quitar / errores
PDF_RED = "#E5484D"      # icono de PDF (rojo suave tipo Adobe)

# --- Iconos (SVG Feather, trazo = currentColor) ----------------------------
_SVG = {
    "upload": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" stroke-width="1.8"
        stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
        <polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>""",
    "file": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" stroke-width="1.8"
        stroke-linecap="round" stroke-linejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/>
        <line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>""",
    "grip": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="currentColor" stroke="none">
        <circle cx="9" cy="6" r="1.4"/><circle cx="9" cy="12" r="1.4"/>
        <circle cx="9" cy="18" r="1.4"/><circle cx="15" cy="6" r="1.4"/>
        <circle cx="15" cy="12" r="1.4"/><circle cx="15" cy="18" r="1.4"/></svg>""",
    "check": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" stroke-width="2"
        stroke-linecap="round" stroke-linejoin="round">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
        <polyline points="22 4 12 14.01 9 11.01"/></svg>""",
    "x": """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"
        fill="none" stroke="currentColor" stroke-width="2.4"
        stroke-linecap="round" stroke-linejoin="round">
        <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>""",
}


def svg_pixmap(name: str, size: int, color: str) -> QPixmap:
    """Renderiza un icono SVG a QPixmap del tamaño y color pedidos (nitido en hi-dpi)."""
    data = _SVG[name].replace("currentColor", color)
    renderer = QSvgRenderer(QByteArray(data.encode("utf-8")))
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    renderer.render(painter)
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm


# --- Stylesheet ------------------------------------------------------------
# Nota: Qt QSS no soporta text-transform ni letter-spacing; esos detalles
# (encabezados en MAYUSCULAS con tracking) se aplican por codigo en la UI.
STYLESHEET = f"""
* {{
    font-family: 'Inter', 'Segoe UI', -apple-system, system-ui, sans-serif;
    color: {TEXT_PRIMARY};
}}

QWidget#root, QWidget#content {{ background: {BG}; }}
QScrollArea {{ background: {BG}; border: none; }}
/* Scroll con la ruedilla pero sin barra visible */
QScrollBar:vertical, QScrollBar:horizontal {{
    width: 0px; height: 0px; background: transparent;
}}

QLabel#title    {{ font-size: 22px; font-weight: 600; color: {TEXT_PRIMARY}; }}
QLabel#subtitle {{ font-size: 14px; color: {TEXT_SECONDARY}; }}
QLabel#sectionLabel {{ color: {TEXT_SECONDARY}; }}

/* Zona de carga (drag & drop) */
QFrame#dropZone {{
    background: {BG};
    border: 1.5px dashed {BORDER};
    border-radius: 12px;
}}
QFrame#dropZone[hover="true"] {{
    background: {SURFACE};
    border: 1.5px dashed {ACCENT};
}}
QLabel#dropTitle {{ font-size: 14px; color: {TEXT_PRIMARY}; }}
QLabel#dropHint  {{ font-size: 13px; color: {TEXT_SECONDARY}; }}

/* Tarjetas */
QFrame#card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#resultCard {{
    background: {SUCCESS_BG};
    border: 1px solid #D6EEDD;
    border-radius: 12px;
}}

/* Lista de PDFs */
QListWidget {{ border: none; background: transparent; outline: none; }}
QListWidget::item {{ border: none; background: transparent; }}
QListWidget::item:selected {{ background: transparent; }}

QWidget#pdfRow {{ border-radius: 8px; background: transparent; }}
QWidget#pdfRow:hover {{ background: {SURFACE}; }}
QLabel#rowName  {{ font-size: 14px; font-weight: 500; color: {TEXT_PRIMARY}; }}
QLabel#rowPages {{ font-size: 13px; color: {TEXT_SECONDARY}; }}
QToolButton#removeBtn {{ border: none; background: transparent; padding: 2px; }}

QLabel#counter     {{ font-size: 13px; color: {TEXT_SECONDARY}; }}
QLabel#skippedNote {{ font-size: 13px; color: {TEXT_SECONDARY}; }}

/* Opciones */
QRadioButton {{ font-size: 14px; color: {TEXT_PRIMARY}; spacing: 10px; padding: 4px 0; }}
QRadioButton::indicator {{ width: 18px; height: 18px; }}
QRadioButton::indicator:unchecked {{
    border: 1.5px solid {BORDER}; border-radius: 10px; background: {BG};
}}
QRadioButton::indicator:unchecked:hover {{ border-color: {TEXT_SECONDARY}; }}
QRadioButton::indicator:checked {{
    border: 1.5px solid {ACCENT}; border-radius: 10px; background: {ACCENT};
}}

QLabel#fieldLabel {{ color: {TEXT_SECONDARY}; }}
QFrame#inputGroup {{
    border: 1.5px solid {BORDER}; border-radius: 8px; background: {BG};
}}
QLineEdit#filenameEdit {{
    border: none; background: transparent; font-size: 14px;
    color: {TEXT_PRIMARY}; padding: 10px 4px 10px 12px;
}}
QLabel#suffix {{ color: {TEXT_SECONDARY}; font-size: 14px; padding-right: 12px; }}

/* Boton principal */
QPushButton#primary {{
    background: {ACCENT}; color: #FFFFFF; border: none;
    border-radius: 8px; min-height: 48px; font-size: 14px; font-weight: 600;
}}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: {BORDER}; color: {TEXT_SECONDARY}; }}

/* Botones secundarios */
QPushButton#secondary {{
    background: transparent; color: {TEXT_PRIMARY}; border: 1px solid {BORDER};
    border-radius: 8px; padding: 9px 16px; font-size: 14px;
}}
QPushButton#secondary:hover {{ background: {SURFACE}; border-color: {TEXT_SECONDARY}; }}

/* Progreso y resultado */
QProgressBar {{
    border: none; background: {BORDER}; border-radius: 4px; height: 8px; text-align: center;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QLabel#status       {{ color: {TEXT_SECONDARY}; font-size: 13px; }}
QLabel#successTitle {{ color: {TEXT_PRIMARY}; font-size: 15px; font-weight: 600; }}
"""
