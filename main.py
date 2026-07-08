"""Punto de entrada de la aplicacion.

Arranca la GUI. La logica pesada vive en core/ y workers/; la interfaz en ui/.
"""
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def resource_path(relative: str) -> str:
    """Ruta a un recurso, tanto en desarrollo como dentro del .exe (PyInstaller)."""
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return str(Path(base) / relative)


def main() -> None:
    # Windows: darle identidad propia al proceso para que la barra de tareas
    # muestre NUESTRO icono y no el generico de Python.
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "unificadorpdf.app"
        )

    app = QApplication(sys.argv)
    app.setApplicationName("Unificador de PDFs")
    app.setWindowIcon(QIcon(resource_path("assets/icon.ico")))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
