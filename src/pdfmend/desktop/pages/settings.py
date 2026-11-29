"""Settings page: output, OCR, theme, language and the AI provider / API key."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pdfmend import __version__
from pdfmend.config import settings as config
from pdfmend.i18n import LOCALES, preference, t

UPDATE_URL = "https://api.github.com/repos/epoches/pdfmend/releases/latest"


class SettingsPage(QWidget):
    theme_changed = Signal(str)
    language_selected = Signal(str)
    saved = Signal()

    def __init__(self, settings: config.Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)
        title = QLabel(t("settings.title"))
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        self.outdir = QLineEdit(str(settings.output_dir or ""))
        self.outdir.setPlaceholderText(t("convert.outdir_placeholder"))
        browse = QPushButton(t("common.browse"))
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.outdir, 1)
        row.addWidget(browse)
        form.addRow(t("settings.outdir"), row)

        self.formats: dict[str, QCheckBox] = {}
        fmt_row = QHBoxLayout()
        for key, label in (
            ("md", "Markdown"),
            ("xlsx", "Excel"),
            ("json", "JSON"),
            ("html", t("format.html")),
        ):
            box = QCheckBox(label)
            box.setChecked(key in settings.formats)
            self.formats[key] = box
            fmt_row.addWidget(box)
        fmt_row.addStretch(1)
        form.addRow(t("settings.formats"), fmt_row)

        self.ocr = QComboBox()
        for key in ("auto", "always", "never"):
            self.ocr.addItem(t(f"ocr.{key}"), key)
        self.ocr.setCurrentIndex(max(0, self.ocr.findData(settings.ocr)))
        form.addRow("OCR", self.ocr)

        self.theme = QComboBox()
        for key in ("system", "light", "dark"):
            self.theme.addItem(t(f"theme.{key}"), key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(settings.theme)))
        form.addRow(t("settings.theme"), self.theme)

        self.language = QComboBox()
        self.language.addItem(t("language.auto"), "auto")
        for code, name in LOCALES.items():
            self.language.addItem(name, code)  # a language is named in itself
        self.language.setCurrentIndex(max(0, self.language.findData(preference())))
        self.language.currentIndexChanged.connect(self._language_changed)
        form.addRow(t("settings.language"), self.language)

        language_hint = QLabel(t("settings.language_hint"))
        language_hint.setObjectName("Muted")
        language_hint.setWordWrap(True)
        form.addRow("", language_hint)

        layout.addLayout(form)

        ai_title = QLabel(t("settings.ai_title"))
        ai_title.setObjectName("PageHint")
        layout.addWidget(ai_title)
        ai_form = QFormLayout()
        ai_form.setSpacing(10)
        self.provider = QComboBox()
        for key in ("deepseek", "qwen", "openai"):
            label = t(f"provider.{key}") if key != "deepseek" else "DeepSeek"
            self.provider.addItem(label, key)
        self.provider.setCurrentIndex(max(0, self.provider.findData(settings.provider)))
        self.provider.currentIndexChanged.connect(self._provider_changed)
        ai_form.addRow(t("settings.provider"), self.provider)

        self.model = QLineEdit(settings.model)
        self.model.setPlaceholderText(t("settings.model_placeholder"))
        ai_form.addRow(t("settings.model"), self.model)

        self.base_url = QLineEdit(settings.base_url)
        self.base_url.setPlaceholderText(t("settings.base_url_placeholder"))
        ai_form.addRow("Base URL", self.base_url)

        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText(t("settings.key_placeholder"))
        save_key = QPushButton(t("settings.save_key"))
        save_key.clicked.connect(self._save_key)
        clear_key = QPushButton(t("common.clear"))
        clear_key.clicked.connect(self._clear_key)
        key_row = QHBoxLayout()
        key_row.addWidget(self.key, 1)
        key_row.addWidget(save_key)
        key_row.addWidget(clear_key)
        ai_form.addRow("API Key", key_row)

        self.key_state = QLabel("")
        self.key_state.setObjectName("Muted")
        ai_form.addRow("", self.key_state)
        layout.addLayout(ai_form)

        note = QLabel(t("settings.key_note"))
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)

        actions = QHBoxLayout()
        save = QPushButton(t("settings.save"))
        save.setObjectName("Primary")
        save.clicked.connect(self.save)
        self.update_button = QPushButton(t("settings.check_update"))
        self.update_button.clicked.connect(self.check_update)
        self.update_status = QLabel("")
        self.update_status.setObjectName("Muted")
        actions.addWidget(save)
        actions.addWidget(self.update_button)
        actions.addWidget(self.update_status, 1)
        layout.addLayout(actions)

        about = QLabel(f"PDFMend {__version__} · MIT · github.com/epoches/pdfmend")
        about.setObjectName("Muted")
        layout.addWidget(about)
        layout.addStretch(1)

        self._refresh_key_state()

    # -- helpers ---------------------------------------------------------
    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, t("dialog.choose_outdir"), str(Path.home())
        )
        if folder:
            self.outdir.setText(folder)

    def _provider_changed(self) -> None:
        self._refresh_key_state()

    def _language_changed(self) -> None:
        code = self.language.currentData()
        if code:
            self.language_selected.emit(str(code))

    def sync_language(self) -> None:
        """Show the preference that is actually active again."""
        index = self.language.findData(preference())
        if index >= 0 and index != self.language.currentIndex():
            self.language.blockSignals(True)
            self.language.setCurrentIndex(index)
            self.language.blockSignals(False)

    def _save_key(self) -> None:
        key = self.key.text().strip()
        if not key:
            self.key_state.setText(t("settings.key.paste_first"))
            return
        provider = self.provider.currentData()
        if config.set_api_key(provider, key):
            self.key.clear()
            self.key_state.setText(t("settings.key.saved", provider=provider))
        else:
            self.key_state.setText(
                t("settings.key.no_store", env=config.ENV_KEYS.get(provider, ""))
            )

    def _clear_key(self) -> None:
        provider = self.provider.currentData()
        if config.set_api_key(provider, None):
            self.key_state.setText(t("settings.key.cleared", provider=provider))
        else:
            self.key_state.setText(t("settings.key.store_unavailable"))

    def _refresh_key_state(self) -> None:
        provider = self.provider.currentData()
        current = config.api_key(provider)
        if current:
            self.key_state.setText(
                t("settings.key.current", masked=config.masked(current))
            )
        else:
            self.key_state.setText(
                t("settings.key.none", env=config.ENV_KEYS.get(provider, ""))
            )

    def save(self) -> None:
        text = self.outdir.text().strip()
        self.settings.output_dir = Path(text) if text else ""
        self.settings.formats = [key for key, box in self.formats.items() if box.isChecked()]
        self.settings.ocr = self.ocr.currentData()
        self.settings.provider = self.provider.currentData()
        self.settings.model = self.model.text().strip()
        self.settings.base_url = self.base_url.text().strip()
        theme = self.theme.currentData()
        self.settings.theme = theme
        self.update_status.setText(t("settings.saved"))
        self.theme_changed.emit(theme)
        self.saved.emit()

    def check_update(self) -> None:
        self.update_button.setEnabled(False)
        self.update_status.setText(t("settings.checking"))
        try:
            request = urllib.request.Request(
                UPDATE_URL, headers={"User-Agent": f"pdfmend/{__version__}"}
            )
            with urllib.request.urlopen(request, timeout=6) as response:
                data = json.loads(response.read().decode("utf-8"))
            latest = str(data.get("tag_name", "")).lstrip("v")
            if latest and latest != __version__:
                self.update_status.setText(
                    t("settings.update_available", latest=latest, current=__version__)
                )
            else:
                self.update_status.setText(t("settings.up_to_date", version=__version__))
        except Exception:  # noqa: BLE001 - offline is a normal state
            self.update_status.setText(t("settings.update_failed"))
        finally:
            self.update_button.setEnabled(True)
