"""About box (author, donation QR, registration) and the registration dialog."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, QUrl, QUrlQuery, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdfmend import __version__, licensing
from pdfmend.desktop.dialogs.donation import ASSET, open_donation
from pdfmend.i18n import t

REPO_URL = "https://github.com/epoches/pdfmend"
AUTHOR = "epoch"
FEEDBACK_EMAIL = "epoches@sohu.com"


def open_feedback(parent: QWidget | None = None) -> None:
    """Open the user's mail client with a feedback message addressed to the author."""
    url = QUrl(f"mailto:{FEEDBACK_EMAIL}")
    query = QUrlQuery()
    query.addQueryItem("subject", t("about.mail_subject", version=__version__))
    url.setQuery(query)
    QDesktopServices.openUrl(url)


def _qr_label(width: int = 190) -> QLabel:
    label = QLabel()
    pixmap = QPixmap(str(ASSET))
    if not pixmap.isNull():
        from PySide6.QtCore import Qt

        label.setPixmap(pixmap.scaledToWidth(width, Qt.SmoothTransformation))
        label.setAlignment(Qt.AlignTop)
    return label


class _RegisterSignals(QObject):
    done = Signal(bool, str)


class _RegisterWorker(QRunnable):
    """Runs licensing.register off the UI thread (it may touch the network)."""

    def __init__(self, user: str, code: str, allow_server: bool) -> None:
        super().__init__()
        self.user = user
        self.code = code
        self.allow_server = allow_server
        self.signals = _RegisterSignals()

    def run(self) -> None:  # noqa: D401 - QRunnable entry point
        ok, message = licensing.register(self.user, self.code, allow_server=self.allow_server)
        self.signals.done.emit(ok, message)


class _RequestSignals(QObject):
    done = Signal(bool, str)


class _RequestWorker(QRunnable):
    """Queues a code request on the server (email + donation id + machine)."""

    def __init__(self, user: str, email: str, txn: str) -> None:
        super().__init__()
        self.user = user
        self.email = email
        self.txn = txn
        self.signals = _RequestSignals()

    def run(self) -> None:  # noqa: D401 - QRunnable entry point
        result = licensing.request_code(self.user, self.email, self.txn)
        self.signals.done.emit(result.ok, result.message)


class RegisterDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("register.window"))
        self.setMinimumWidth(560)
        self.pool = QThreadPool.globalInstance()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(8)

        title = QLabel(t("register.title"))
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        hint = QLabel(t("register.hint"))
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        machine = QLabel(t("about.machine", machine=licensing.machine_id()))
        machine.setObjectName("Muted")
        machine.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(machine)

        step1 = QLabel(t("register.step1"))
        step1.setObjectName("SectionTitle")
        layout.addWidget(step1)

        self.user = QLineEdit()
        self.user.setPlaceholderText(t("register.user_placeholder"))
        self.user.setText(licensing.load_license().username)
        layout.addWidget(self.user)

        self.email = QLineEdit()
        self.email.setPlaceholderText(t("register.email_placeholder"))
        layout.addWidget(self.email)

        self.txn = QLineEdit()
        self.txn.setPlaceholderText(t("register.txn_placeholder"))
        layout.addWidget(self.txn)

        request = QPushButton(t("register.submit"))
        request.clicked.connect(self._request)
        request_row = QHBoxLayout()
        request_row.addWidget(request)
        request_row.addStretch(1)
        layout.addLayout(request_row)

        step2 = QLabel(t("register.step2"))
        step2.setObjectName("SectionTitle")
        layout.addWidget(step2)

        self.code = QLineEdit()
        self.code.setPlaceholderText(t("register.code_placeholder"))
        layout.addWidget(self.code)

        self.status = QLabel(licensing.license_summary())
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        buttons = QHBoxLayout()
        self.check = QPushButton(t("register.verify"))
        self.check.setObjectName("Primary")
        self.check.clicked.connect(lambda: self._submit(True))
        self.offline = QPushButton(t("register.offline"))
        self.offline.clicked.connect(lambda: self._submit(False))
        self.clear = QPushButton(t("register.clear"))
        self.clear.clicked.connect(self._clear)
        close = QPushButton(t("common.close"))
        close.clicked.connect(self.accept)
        buttons.addWidget(self.check)
        buttons.addWidget(self.offline)
        buttons.addWidget(self.clear)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _request(self) -> None:
        self.status.setText(t("register.submitting"))
        worker = _RequestWorker(self.user.text(), self.email.text(), self.txn.text())
        worker.signals.done.connect(self._requested)
        self.pool.start(worker)

    def _requested(self, ok: bool, message: str) -> None:
        self.status.setText(("✅ " if ok else "❌ ") + message)

    def _submit(self, allow_server: bool) -> None:
        self.status.setText(t("register.verifying"))
        for button in (self.check, self.offline):
            button.setEnabled(False)
        worker = _RegisterWorker(self.user.text(), self.code.text(), allow_server)
        worker.signals.done.connect(self._done)
        self.pool.start(worker)

    def _done(self, ok: bool, message: str) -> None:
        for button in (self.check, self.offline):
            button.setEnabled(True)
        self.status.setText(("✅ " if ok else "❌ ") + message)
        if ok:
            self.code.setText(licensing.load_license().code)

    def _clear(self) -> None:
        licensing.clear_license()
        self.status.setText(t("register.cleared"))
        self.code.clear()


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("about.window"))
        self.setMinimumWidth(700)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(20)
        layout.addWidget(_qr_label(210))

        side = QVBoxLayout()
        side.setSpacing(8)

        title = QLabel(f"PDFMend {__version__}")
        title.setObjectName("PageTitle")
        side.addWidget(title)

        author = QLabel(t("about.author", author=AUTHOR))
        side.addWidget(author)

        blurb = QLabel(t("about.blurb"))
        blurb.setObjectName("Muted")
        blurb.setWordWrap(True)
        side.addWidget(blurb)

        feedback = QLabel(
            t("about.feedback", link=f'<a href="mailto:{FEEDBACK_EMAIL}">{FEEDBACK_EMAIL}</a>')
        )
        feedback.setObjectName("Muted")
        feedback.setWordWrap(True)
        feedback.setTextFormat(Qt.RichText)
        feedback.setTextInteractionFlags(Qt.TextBrowserInteraction)
        feedback.setOpenExternalLinks(True)
        side.addWidget(feedback)

        donate = QLabel(t("about.donate"))
        donate.setObjectName("Muted")
        donate.setWordWrap(True)
        side.addWidget(donate)

        self.license_label = QLabel(licensing.license_summary())
        self.license_label.setObjectName("Muted")
        self.license_label.setWordWrap(True)
        side.addWidget(self.license_label)

        machine = QLabel(t("about.machine", machine=licensing.machine_id()))
        machine.setObjectName("Muted")
        side.addWidget(machine)
        side.addStretch(1)

        buttons = QHBoxLayout()
        donate_button = QPushButton(t("nav.support"))
        donate_button.clicked.connect(lambda: open_donation(self))
        register = QPushButton(t("about.register"))
        register.setObjectName("Primary")
        register.clicked.connect(self._open_register)
        feedback_button = QPushButton(t("about.feedback_button"))
        feedback_button.clicked.connect(lambda: open_feedback(self))
        repo = QPushButton(t("common.repo"))
        repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        close = QPushButton(t("common.close"))
        close.clicked.connect(self.accept)
        buttons.addWidget(donate_button)
        buttons.addWidget(register)
        buttons.addWidget(feedback_button)
        buttons.addWidget(repo)
        buttons.addStretch(1)
        buttons.addWidget(close)
        side.addLayout(buttons)

        layout.addLayout(side, 1)

    def _open_register(self) -> None:
        RegisterDialog(self).exec()
        self.license_label.setText(licensing.license_summary())


def open_about(parent: QWidget | None = None) -> None:
    AboutDialog(parent).exec()
