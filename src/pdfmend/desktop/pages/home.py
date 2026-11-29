"""Home: drop files, pick a folder, see what the app does."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdfmend.config.settings import Settings
from pdfmend.desktop.state import Workspace
from pdfmend.desktop.widgets.drop_zone import DropZone
from pdfmend.i18n import t


class HomePage(QWidget):
    files_added = Signal(list)
    browse_requested = Signal()

    def __init__(self, workspace: Workspace, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.workspace = workspace
        self.settings = settings

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        title = QLabel("PDFMend")
        title.setObjectName("PageTitle")
        hint = QLabel(t("home.hint"))
        hint.setObjectName("PageHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        self.drop = DropZone(t("home.drop_hint"))
        layout.addWidget(self.drop)

        row = QHBoxLayout()
        add_file = QPushButton(t("dialog.add_files"))
        add_folder = QPushButton(t("dialog.add_folder"))
        add_file.clicked.connect(self.pick_files)
        add_folder.clicked.connect(self.pick_folder)
        row.addWidget(add_file)
        row.addWidget(add_folder)
        row.addStretch(1)
        layout.addLayout(row)

        steps = QLabel(t("home.steps"))
        steps.setObjectName("Muted")
        steps.setWordWrap(True)
        layout.addWidget(steps)

        recent_title = QLabel(t("home.recent"))
        recent_title.setObjectName("PageHint")
        self.recent = QListWidget()
        self.recent.setMaximumHeight(180)
        self.recent.itemDoubleClicked.connect(self._open_recent)
        layout.addWidget(recent_title)
        layout.addWidget(self.recent)
        layout.addStretch(1)

        self.drop.paths_dropped.connect(self.files_added.emit)
        self.drop.browse_requested.connect(self.pick_files)
        workspace.files_changed.connect(self.refresh)

    # -- actions ---------------------------------------------------------
    def pick_files(self) -> None:
        start = str(self.settings.output_dir or Path.home())
        files, _ = QFileDialog.getOpenFileNames(
            self, t("dialog.add_files"), start, t("dialog.filter_combined")
        )
        if files:
            self.files_added.emit(files)

    def pick_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("dialog.add_folder"), str(Path.home()))
        if folder:
            self.files_added.emit([folder])

    def _open_recent(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.UserRole)
        if path and Path(path).exists():
            self.files_added.emit([path])

    def refresh(self) -> None:
        self.recent.clear()
        for path in self.settings.recent_files:
            if not Path(path).exists():
                continue
            item = QListWidgetItem(Path(path).name)
            item.setToolTip(path)
            item.setData(Qt.UserRole, path)
            self.recent.addItem(item)
        if self.recent.count() == 0:
            item = QListWidgetItem(t("home.recent_empty"))
            item.setFlags(Qt.NoItemFlags)
            self.recent.addItem(item)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        self.refresh()
        super().showEvent(event)
