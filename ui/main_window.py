"""Ventana principal de la aplicacion.

Flujo: cargar comprimido -> se listan los PDFs (reordenables) -> elegir opciones
-> Unificar -> resultado con accesos para abrir el PDF o su carpeta.

Toda la logica pesada corre en workers (QThread); aqui solo va la UI y el
cableado de sus signals. Los errores tecnicos nunca se muestran crudos.

Esta capa es puramente visual: consume paleta, stylesheet e iconos de
ui.styles. No contiene logica de negocio.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QSize, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.extractor import detect_format
from core.validators import validate_many
from ui import styles
from ui.styles import STYLESHEET, svg_pixmap
from workers.process_worker import ExtractWorker, MergeWorker

PATH_ROLE = Qt.UserRole
NAME_ROLE = Qt.UserRole + 1
PAGES_ROLE = Qt.UserRole + 2

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def _section_label(text: str) -> QLabel:
    """Encabezado tipo etiqueta: MAYUSCULAS, tracking sutil, color secundario."""
    lbl = QLabel(text.upper())
    lbl.setObjectName("sectionLabel")
    font = QFont(lbl.font())
    font.setPixelSize(12)
    font.setWeight(QFont.DemiBold)
    font.setLetterSpacing(QFont.AbsoluteSpacing, 0.6)
    lbl.setFont(font)
    return lbl


class HoverIconButton(QToolButton):
    """Boton con icono que cambia de color al pasar el mouse por encima."""

    def __init__(self, normal: str, hover: str, size: int, color: str, hover_color: str):
        super().__init__()
        self._normal = svg_pixmap(normal, size, color)
        self._hover = svg_pixmap(hover, size, hover_color)
        self.setIconSize(QSize(size, size))
        self.setIcon(QIcon(self._normal))
        self.setCursor(Qt.PointingHandCursor)

    def enterEvent(self, event) -> None:
        self.setIcon(QIcon(self._hover))
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.setIcon(QIcon(self._normal))
        super().leaveEvent(event)


class DropZone(QFrame):
    """Recuadro grande de arrastrar-o-hacer-clic para elegir el comprimido."""

    filesChosen = Signal(list)

    FILTER = (
        "Comprimidos y PDF (*.zip *.tar *.tar.gz *.tgz *.7z *.rar *.pdf);;"
        "Todos los archivos (*.*)"
    )

    def __init__(self):
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(150)

        icon = QLabel()
        icon.setPixmap(svg_pixmap("upload", 30, styles.TEXT_SECONDARY))
        icon.setAlignment(Qt.AlignCenter)
        title = QLabel("Arrastra aquí tu archivo comprimido\no haz clic para buscar")
        title.setObjectName("dropTitle")
        title.setAlignment(Qt.AlignCenter)
        hint = QLabel("Formatos soportados: ZIP · TAR · 7Z · RAR · PDF")
        hint.setObjectName("dropHint")
        hint.setAlignment(Qt.AlignCenter)
        # Los hijos no deben robar el clic: que llegue siempre al recuadro.
        for w in (icon, title, hint):
            w.setAttribute(Qt.WA_TransparentForMouseEvents)

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(10)
        lay.addWidget(icon)
        lay.addWidget(title)
        lay.addWidget(hint)

    def _set_hover(self, on: bool) -> None:
        self.setProperty("hover", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, _event) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar comprimido o PDFs", "", self.FILTER
        )
        if paths:
            self.filesChosen.emit(paths)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_hover(True)

    def dragLeaveEvent(self, _event) -> None:
        self._set_hover(False)

    def dropEvent(self, event) -> None:
        self._set_hover(False)
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.toLocalFile()]
        if paths:
            self.filesChosen.emit(paths)


class PdfRow(QWidget):
    """Fila de un PDF: handle + icono + nombre + N pág. + boton quitar.

    El handle (arrastre) y el boton quitar solo aparecen al pasar el mouse por
    la fila; conservan su espacio para que no salte el layout.
    """

    removed = Signal(object)  # emite el QListWidgetItem asociado

    def __init__(self, item: QListWidgetItem):
        super().__init__()
        self._item = item
        self.setObjectName("pdfRow")
        self.setMinimumHeight(44)
        self.setCursor(Qt.OpenHandCursor)

        self.handle = QLabel()
        self.handle.setPixmap(svg_pixmap("grip", 16, styles.BORDER))
        self.handle.setAttribute(Qt.WA_TransparentForMouseEvents)

        file_icon = QLabel()
        file_icon.setPixmap(svg_pixmap("file", 20, styles.PDF_RED))
        file_icon.setAttribute(Qt.WA_TransparentForMouseEvents)

        name = QLabel(item.data(NAME_ROLE))
        name.setObjectName("rowName")
        pages = QLabel(f"{item.data(PAGES_ROLE)} pág.")
        pages.setObjectName("rowPages")

        self.remove = HoverIconButton(
            "x", "x", 16, styles.TEXT_SECONDARY, styles.DANGER
        )
        self.remove.setObjectName("removeBtn")
        self.remove.setToolTip("Quitar de la lista")
        self.remove.clicked.connect(lambda: self.removed.emit(self._item))

        for w in (self.handle, self.remove):
            sp = w.sizePolicy()
            sp.setRetainSizeWhenHidden(True)
            w.setSizePolicy(sp)
            w.setVisible(False)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 10, 4)
        lay.setSpacing(10)
        lay.addWidget(self.handle)
        lay.addWidget(file_icon)
        lay.addWidget(name)
        lay.addStretch()
        lay.addWidget(pages)
        lay.addWidget(self.remove)

    def enterEvent(self, event) -> None:
        self.handle.setVisible(True)
        self.remove.setVisible(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.handle.setVisible(False)
        self.remove.setVisible(False)
        super().leaveEvent(event)


class PdfList(QListWidget):
    """Lista de PDFs reordenable por drag & drop, con boton × en cada fila.

    El texto/paginas viven en los data-roles del item (sobreviven al reordenado
    interno de Qt); los widgets de fila se reconstruyen tras cada movimiento.
    """

    changed = Signal()
    MAX_VISIBLE_ROWS = 5  # a partir de aqui, la lista hace scroll interno

    def __init__(self):
        super().__init__()
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setSpacing(2)

    def add_entry(self, path: Path, pages: int) -> None:
        item = QListWidgetItem()
        item.setData(PATH_ROLE, str(path))
        item.setData(NAME_ROLE, Path(path).name)
        item.setData(PAGES_ROLE, pages)
        self.addItem(item)
        self._attach_widget(item)
        self._fit_height()
        self.changed.emit()

    def clear_entries(self) -> None:
        self.clear()
        self.changed.emit()

    def _fit_height(self) -> None:
        """Ajusta el alto al contenido (hasta MAX_VISIBLE_ROWS) para no dejar hueco."""
        n = self.count()
        if n == 0:
            self.setFixedHeight(1)
            return
        row = self.sizeHintForRow(0) + 2 * self.spacing()
        self.setFixedHeight(row * min(n, self.MAX_VISIBLE_ROWS) + 4)

    def ordered_paths(self) -> list[str]:
        return [self.item(i).data(PATH_ROLE) for i in range(self.count())]

    def total_pages(self) -> int:
        return sum(self.item(i).data(PAGES_ROLE) for i in range(self.count()))

    def _attach_widget(self, item: QListWidgetItem) -> None:
        row = PdfRow(item)
        row.removed.connect(self._remove)
        item.setSizeHint(row.sizeHint())
        self.setItemWidget(item, row)

    def _remove(self, item: QListWidgetItem) -> None:
        self.takeItem(self.row(item))
        self._fit_height()
        self.changed.emit()

    def dropEvent(self, event) -> None:
        # Tras el reordenado interno, Qt recrea los items (conserva los datos
        # pero pierde los widgets): los volvemos a poner.
        super().dropEvent(event)
        for i in range(self.count()):
            self._attach_widget(self.item(i))
        self._fit_height()
        self.changed.emit()


class MainWindow(QWidget):
    SEPARATORS = {"name": "Separador con el nombre del documento",
                  "blank": "Separador en blanco",
                  "none": "Sin separador (unir directo)"}

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle("Unificador de PDFs")
        self.setMinimumSize(560, 640)
        self.resize(600, 780)
        self.setStyleSheet(STYLESHEET)

        icon = ASSETS / "icon.ico"
        if icon.exists():
            self.setWindowIcon(QIcon(str(icon)))

        self.tempdirs: list[str] = []
        self.pre_skipped: list[str] = []
        self._extract_worker: ExtractWorker | None = None
        self._merge_worker: MergeWorker | None = None
        self._anims: list[QPropertyAnimation] = []

        self._build_ui()

    # --- Construccion de la UI --------------------------------------------
    def _build_ui(self) -> None:
        # Todo el contenido va dentro de un scroll: con la ventana pequeña o la
        # lista larga se puede desplazar con la ruedilla, sin barra visible.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # AsNeeded permite que el contenido exceda la ventana y se desplace con la
        # ruedilla; la barra se oculta por QSS (ancho 0) para que no se vea.
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        outer.addWidget(scroll)

        content = QWidget()
        content.setObjectName("content")
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(32, 32, 32, 32)
        root.setSpacing(24)

        header = QVBoxLayout()
        header.setSpacing(4)
        title = QLabel("Unificador de PDFs")
        title.setObjectName("title")
        subtitle = QLabel("Une todos los PDF de un archivo comprimido en un solo documento.")
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        header.addWidget(title)
        header.addWidget(subtitle)
        root.addLayout(header)

        self.drop_zone = DropZone()
        self.drop_zone.filesChosen.connect(self._on_files)
        root.addWidget(self.drop_zone)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.add_btn = QPushButton("Agregar PDFs manualmente")
        self.add_btn.setObjectName("secondary")
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.clicked.connect(self._pick_pdfs)
        self.clear_btn = QPushButton("Vaciar lista")
        self.clear_btn.setObjectName("secondary")
        self.clear_btn.setCursor(Qt.PointingHandCursor)
        self.clear_btn.clicked.connect(self._clear_all)
        actions.addWidget(self.add_btn)
        actions.addWidget(self.clear_btn)
        actions.addStretch()
        root.addLayout(actions)

        # --- Seccion lista (oculta hasta cargar) ---
        self.list_section = QWidget()
        ls = QVBoxLayout(self.list_section)
        ls.setContentsMargins(0, 0, 0, 0)
        ls.setSpacing(12)

        ls.addWidget(_section_label("Documentos detectados"))
        self.pdf_list = PdfList()
        self.pdf_list.changed.connect(self._refresh_state)
        ls.addWidget(self.pdf_list)

        self.counter = QLabel("")
        self.counter.setObjectName("counter")
        ls.addWidget(self.counter)

        self.skipped_note = QLabel("")
        self.skipped_note.setObjectName("skippedNote")
        self.skipped_note.setWordWrap(True)
        self.skipped_note.hide()
        ls.addWidget(self.skipped_note)

        ls.addWidget(self._build_options())

        self.merge_btn = QPushButton("Unificar PDFs")
        self.merge_btn.setObjectName("primary")
        self.merge_btn.clicked.connect(self._on_merge_clicked)
        ls.addWidget(self.merge_btn)

        # Progreso: ocupa el lugar del boton principal mientras procesa.
        self.progress_section = QWidget()
        ps = QVBoxLayout(self.progress_section)
        ps.setContentsMargins(0, 4, 0, 4)
        ps.setSpacing(8)
        self.status = QLabel("")
        self.status.setObjectName("status")
        self.status.setAlignment(Qt.AlignCenter)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        ps.addWidget(self.status)
        ps.addWidget(self.progress)
        self.progress_section.hide()
        ls.addWidget(self.progress_section)

        self.list_section.hide()
        root.addWidget(self.list_section)

        # --- Resultado ---
        self.result_section = self._build_result()
        self.result_section.hide()
        root.addWidget(self.result_section)

        root.addStretch()

    def _build_options(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        # Bloque 1: tipo de separador
        lay.addWidget(_section_label("Tipo de separador"))
        self.sep_group = QButtonGroup(self)
        for i, (key, text) in enumerate(self.SEPARATORS.items()):
            rb = QRadioButton(text)
            rb.setProperty("sep_key", key)
            rb.setCursor(Qt.PointingHandCursor)
            if key == "name":
                rb.setChecked(True)
            self.sep_group.addButton(rb, i)
            lay.addWidget(rb)

        lay.addSpacing(12)

        # Bloque 2: nombre del archivo (con sufijo .pdf fijo)
        lay.addWidget(_section_label("Nombre del archivo"))
        group = QFrame()
        group.setObjectName("inputGroup")
        gl = QHBoxLayout(group)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(0)
        self.filename_edit = QLineEdit("documento_unificado")
        self.filename_edit.setObjectName("filenameEdit")
        suffix = QLabel(".pdf")
        suffix.setObjectName("suffix")
        gl.addWidget(self.filename_edit)
        gl.addWidget(suffix)
        lay.addWidget(group)
        return card

    def _build_result(self) -> QFrame:
        card = QFrame()
        card.setObjectName("resultCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        check = QLabel()
        check.setPixmap(svg_pixmap("check", 20, styles.SUCCESS))
        self.success_title = QLabel("Tu PDF se creó correctamente")
        self.success_title.setObjectName("successTitle")
        head.addWidget(check)
        head.addWidget(self.success_title)
        head.addStretch()
        lay.addLayout(head)

        self.result_skipped = QLabel("")
        self.result_skipped.setObjectName("skippedNote")
        self.result_skipped.setWordWrap(True)
        self.result_skipped.hide()
        lay.addWidget(self.result_skipped)

        btns = QHBoxLayout()
        btns.setSpacing(10)
        self.open_pdf_btn = QPushButton("Abrir PDF")
        self.open_pdf_btn.setObjectName("secondary")
        self.open_pdf_btn.setCursor(Qt.PointingHandCursor)
        self.open_pdf_btn.clicked.connect(self._open_pdf)
        self.open_folder_btn = QPushButton("Abrir carpeta")
        self.open_folder_btn.setObjectName("secondary")
        self.open_folder_btn.setCursor(Qt.PointingHandCursor)
        self.open_folder_btn.clicked.connect(self._open_folder)
        btns.addWidget(self.open_pdf_btn)
        btns.addWidget(self.open_folder_btn)
        btns.addStretch()
        lay.addLayout(btns)
        return card

    def _reveal(self, widget: QWidget) -> None:
        """Muestra un widget con un fundido suave (evita saltos bruscos)."""
        if widget.isVisible():
            return
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        widget.show()
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(180)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda: widget.setGraphicsEffect(None))
        anim.start()
        self._anims.append(anim)

    # --- Estado / carga ----------------------------------------------------
    def _selected_separator(self) -> str:
        return self.sep_group.checkedButton().property("sep_key")

    def _refresh_state(self) -> None:
        count = self.pdf_list.count()
        pages = self.pdf_list.total_pages()
        self.counter.setText(f"{count} documento(s) · {pages} página(s) en total")
        enabled = count >= 2
        self.merge_btn.setEnabled(enabled)
        self.merge_btn.setCursor(Qt.PointingHandCursor if enabled else Qt.ForbiddenCursor)
        self.merge_btn.setToolTip(
            "" if enabled else "Se necesitan al menos 2 PDF para unificar."
        )

    def _on_files(self, paths: list[str]) -> None:
        """Decide si lo recibido es un comprimido (extraer) o PDFs sueltos (agregar)."""
        if self._busy() or not paths:
            return
        if len(paths) == 1 and detect_format(paths[0]) is not None:
            self._extract_archive(paths[0])
        else:
            pdfs = [p for p in paths if p.lower().endswith(".pdf")]
            if pdfs:
                self._add_pdfs(pdfs)
            else:
                self._extract_archive(paths[0])  # que reporte el error legible

    def _extract_archive(self, path: str) -> None:
        self.result_section.hide()
        self.list_section.show()
        self.merge_btn.hide()
        self.progress.setRange(0, 0)  # indeterminado
        self.status.setText("Analizando el archivo…")
        self.progress_section.show()

        self._extract_worker = ExtractWorker(path)
        self._extract_worker.finished.connect(self._on_extract_finished)
        self._extract_worker.error.connect(self._on_error)
        self._extract_worker.start()

    def _pick_pdfs(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar PDFs", "", "PDF (*.pdf)"
        )
        if paths:
            self._add_pdfs(paths)

    def _add_pdfs(self, paths: list[str]) -> None:
        """Agrega PDFs sueltos a la lista (sin duplicar), validandolos."""
        existing = set(self.pdf_list.ordered_paths())
        valid, skipped = validate_many(paths)
        for path_obj, pages in valid:
            if str(path_obj) not in existing:
                self.pdf_list.add_entry(path_obj, pages)
        if self.pdf_list.count() > 0:
            self._reveal(self.list_section)
        self._refresh_state()
        if skipped:
            self._info(
                "Algunos PDF no se pudieron agregar porque parecen dañados: "
                + ", ".join(skipped)
            )

    def _clear_all(self) -> None:
        if self._busy():
            return
        self.pdf_list.clear()
        self._cleanup_temp()
        self.pre_skipped = []
        self.skipped_note.hide()
        self.list_section.hide()
        self.result_section.hide()
        self._refresh_state()

    def _on_extract_finished(self, valid, skipped, tempdir: str) -> None:
        self.tempdirs.append(tempdir)
        self.pre_skipped.extend(skipped)
        self.progress_section.hide()
        self.merge_btn.show()

        existing = set(self.pdf_list.ordered_paths())
        for path_obj, pages in valid:
            if str(path_obj) not in existing:
                self.pdf_list.add_entry(path_obj, pages)

        if self.pre_skipped:
            self.skipped_note.setText(
                f"Se omitieron {len(self.pre_skipped)} archivo(s) dañado(s): "
                + ", ".join(self.pre_skipped)
            )
            self.skipped_note.show()

        self._reveal(self.list_section)
        self._refresh_state()

    # --- Union -------------------------------------------------------------
    def _on_merge_clicked(self) -> None:
        if self._busy():
            return
        default_name = self.filename_edit.text().strip() or "documento_unificado.pdf"
        if not default_name.lower().endswith(".pdf"):
            default_name += ".pdf"

        out, _ = QFileDialog.getSaveFileName(
            self, "Guardar PDF unificado", default_name, "PDF (*.pdf)"
        )
        if not out:
            return

        self.result_section.hide()
        self.merge_btn.hide()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.status.setText("Preparando…")
        self.progress_section.show()

        self._merge_worker = MergeWorker(
            self.pdf_list.ordered_paths(), out, self._selected_separator()
        )
        self._merge_worker.progress.connect(self._on_progress)
        self._merge_worker.finished.connect(self._on_merge_finished)
        self._merge_worker.error.connect(self._on_error)
        self._merge_worker.start()

    def _on_progress(self, current: int, total: int) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(current)
        self.status.setText(f"Procesando documento {current} de {total}…")

    def _on_merge_finished(self, output_path: str, skipped) -> None:
        self.progress_section.hide()
        self._merge_btn_reset()
        self.output_path = output_path

        all_skipped = self.pre_skipped + list(skipped)
        if all_skipped:
            self.result_skipped.setText(
                f"{len(all_skipped)} archivo(s) se omitieron por estar dañados: "
                + ", ".join(all_skipped)
            )
            self.result_skipped.show()
        else:
            self.result_skipped.hide()
        self._reveal(self.result_section)

    def _merge_btn_reset(self) -> None:
        self.merge_btn.show()
        self._refresh_state()

    # --- Abrir resultado ---------------------------------------------------
    def _open_pdf(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.output_path))

    def _open_folder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.output_path).parent)))

    # --- Errores / limpieza ------------------------------------------------
    def _on_error(self, message: str) -> None:
        self.progress_section.hide()
        self.merge_btn.show()
        self._refresh_state()
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("No se pudo continuar")
        box.setText(message)
        box.exec()

    def _info(self, message: str) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle("Aviso")
        box.setText(message)
        box.exec()

    def _busy(self) -> bool:
        for w in (self._extract_worker, self._merge_worker):
            if w is not None and w.isRunning():
                return True
        return False

    def _cleanup_temp(self) -> None:
        for td in self.tempdirs:
            shutil.rmtree(td, ignore_errors=True)
        self.tempdirs = []

    def closeEvent(self, event) -> None:
        for w in (self._extract_worker, self._merge_worker):
            if w is not None and w.isRunning():
                w.wait(3000)
        self._cleanup_temp()
        super().closeEvent(event)
