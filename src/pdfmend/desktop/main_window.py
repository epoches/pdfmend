"""Main window: sidebar navigation plus a stacked page area.

Every label goes through :func:`pdfmend.i18n.t`.  Switching language rebuilds
the widgets (cheap, and it guarantees nothing is left untranslated) while the
shared :class:`~pdfmend.desktop.state.Workspace` keeps the queue and results.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pdfmend import __version__, usage
from pdfmend.config.settings import Settings
from pdfmend.desktop.dialogs.about import FEEDBACK_EMAIL, open_about, open_feedback
from pdfmend.desktop.dialogs.donation import open_donation
from pdfmend.desktop.pages.convert import ConvertPage
from pdfmend.desktop.pages.home import HomePage
from pdfmend.desktop.pages.results import ResultsPage
from pdfmend.desktop.pages.settings import SettingsPage
from pdfmend.desktop.state import Workspace
from pdfmend.desktop.theme import apply_theme
from pdfmend.i18n import set_locale, t
from pdfmend.services.conversion import scan_files

NAV = ("nav.home", "nav.convert", "nav.results", "nav.settings")


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"PDFMend {__version__}")
        self.resize(1180, 760)
        self.settings = settings or Settings()
        self.workspace = Workspace(self)
        self._page = 0
        self._build()

    # -- build -----------------------------------------------------------
    def _build(self) -> None:
        old_group = getattr(self, "nav_group", None)
        if old_group is not None:
            old_group.deleteLater()  # rebuilt widgets take their buttons with them
        root = QWidget()
        root.setObjectName("Root")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())
        self.stack = QStackedWidget()
        self.home = HomePage(self.workspace, self.settings)
        self.convert = ConvertPage(self.workspace, self.settings)
        self.results = ResultsPage(self.workspace, self.settings)
        self.settings_page = SettingsPage(self.settings)
        for page in (self.home, self.convert, self.results, self.settings_page):
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self._wire()
        self.apply_theme(self.settings.theme)
        self.go(self._page)
        if self.workspace.files:
            self.convert.table.reload()

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(208)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(6)

        brand = QLabel("PDFMend")
        brand.setObjectName("Brand")
        layout.addWidget(brand)
        tagline = QLabel(t("app.tagline"))
        tagline.setObjectName("Muted")
        layout.addWidget(tagline)
        layout.addSpacing(14)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for index, key in enumerate(NAV):
            button = QPushButton(t(key))
            button.setObjectName("Nav")
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.clicked.connect(lambda _=False, page=index: self.go(page))
            self.nav_group.addButton(button, index)
            layout.addWidget(button)

        layout.addStretch(1)

        support = QPushButton(t("nav.support"))
        support.setObjectName("Ghost")
        support.clicked.connect(lambda: open_donation(self))
        layout.addWidget(support)

        feedback = QPushButton(t("nav.feedback"))
        feedback.setObjectName("Ghost")
        feedback.setToolTip(t("nav.feedback_tip", email=FEEDBACK_EMAIL))
        feedback.clicked.connect(lambda: open_feedback(self))
        layout.addWidget(feedback)

        about = QPushButton(t("nav.about"))
        about.setObjectName("Ghost")
        about.clicked.connect(lambda: open_about(self))
        layout.addWidget(about)

        version = QLabel(f"v{__version__} · MIT")
        version.setObjectName("Muted")
        version.setAlignment(Qt.AlignCenter)
        layout.addWidget(version)
        return side

    def _wire(self) -> None:
        self.home.files_added.connect(self._add_files)
        self.home.browse_requested.connect(self._browse_files)
        self.convert.finished.connect(self._after_convert)
        self.settings_page.theme_changed.connect(self.apply_theme)
        self.settings_page.language_selected.connect(self._language_selected)
        self.settings_page.saved.connect(self._settings_saved)

    def _after_convert(self) -> None:
        self.go(2)
        # Unregistered copies get a gentle reminder every fifth conversion.
        if usage.should_prompt():
            usage.mark_prompted()
            open_donation(self, reminder=True, count=usage.count())

    def apply_theme(self, theme: str) -> None:
        app = QApplication.instance()
        if app is not None:
            apply_theme(app, theme)

    # -- language --------------------------------------------------------
    def _language_selected(self, code: str) -> None:
        if self.convert.worker is not None:
            self.convert.status.setText(t("convert.status.busy_language"))
            self.settings_page.sync_language()
            return
        set_locale(code)
        self._page = self.stack.currentIndex()
        self._build()

    # -- actions ---------------------------------------------------------
    def go(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        button = self.nav_group.button(index)
        if button is not None:
            button.setChecked(True)

    def _add_files(self, paths: list[str]) -> None:
        added = scan_files([Path(p) for p in paths])
        if added:
            self.workspace.add_files(added)
            self.convert.table.reload()
            self.go(1)

    def _browse_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            t("dialog.choose_docs"),
            str(self.settings.last_open_dir or Path.home()),
            t("dialog.filter_docs"),
        )
        if files:
            self.settings.last_open_dir = str(Path(files[0]).parent)
            self._add_files(files)

    def _settings_saved(self) -> None:
        self.convert.sync_settings()
