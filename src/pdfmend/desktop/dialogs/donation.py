"""Voluntary support dialog, with the author's payment QR embedded.

Shown in two situations:

* the user clicks the support link (``nav.support``);
* an unregistered copy has just finished its 5th, 10th, ... conversion.

Nothing here limits functionality -- the dialog only asks.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdfmend.i18n import t, tn

SPONSORS_URL = "https://github.com/sponsors/epoches"
REPO_URL = "https://github.com/epoches/pdfmend"
ASSET = Path(__file__).resolve().parent.parent / "assets" / "donation.png"


def donation_pixmap(width: int = 240) -> QPixmap:
    pixmap = QPixmap(str(ASSET))
    if pixmap.isNull():
        return pixmap
    return pixmap.scaledToWidth(width, Qt.SmoothTransformation)


class DonationDialog(QDialog):
    def __init__(self, parent=None, reminder: bool = False, count: int = 0) -> None:
        super().__init__(parent)
        window_title = t("donation.window_thanks") if reminder else t("donation.window")
        self.setWindowTitle(window_title)
        self.setMinimumWidth(620)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(20)

        picture = QLabel()
        pixmap = donation_pixmap(260)
        if not pixmap.isNull():
            picture.setPixmap(pixmap)
            picture.setAlignment(Qt.AlignTop)
            layout.addWidget(picture)

        side = QVBoxLayout()
        side.setSpacing(10)

        heading = tn("donation.converted", count) if reminder else t("donation.title")
        title = QLabel(heading)
        title.setObjectName("PageTitle")
        side.addWidget(title)

        body = t("donation.body_reminder", count=count) if reminder else t("donation.body")
        intro = QLabel(body)
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        side.addWidget(intro)

        tips = QLabel(t("donation.tips"))
        tips.setObjectName("Muted")
        tips.setWordWrap(True)
        side.addWidget(tips)
        side.addStretch(1)

        buttons = QHBoxLayout()
        sponsors = QPushButton(t("donation.sponsors"))
        sponsors.setObjectName("Primary")
        sponsors.setMinimumWidth(160)
        sponsors.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(SPONSORS_URL)))
        repo = QPushButton(t("common.repo"))
        repo.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        close = QPushButton(t("common.close"))
        close.clicked.connect(self.accept)
        buttons.addWidget(sponsors)
        buttons.addWidget(repo)
        buttons.addStretch(1)
        buttons.addWidget(close)
        side.addLayout(buttons)

        layout.addLayout(side, 1)


def open_donation(parent: QWidget | None = None, reminder: bool = False, count: int = 0) -> None:
    DonationDialog(parent, reminder=reminder, count=count).exec()
