"""Locale catalogs and the translation lookup used everywhere in pdfmend.

Design rules (they are enforced by ``tests/test_i18n.py``):

* One flat ``key -> text`` JSON catalog per locale, under ``locales/``.
  ``zh`` is the source language: every key exists there, and ``en`` must match
  it key for key and placeholder for placeholder.
* Text is never built by concatenation.  A sentence that carries data is a
  single catalog entry with ``{named}`` placeholders, so word order can differ
  between languages.
* Counted nouns go through :func:`tn`, which picks ``key.one`` / ``key.other``.
  Chinese repeats the same text in both forms; English does not.
* A missing key falls back to the source language and finally to the key
  itself, so a half-translated build still runs instead of raising at startup.

Locale resolution order: ``PDFMEND_LANG`` > the ``language`` preference
(``auto`` means "follow the OS") > ``LC_ALL`` / ``LC_MESSAGES`` / ``LANG`` >
the Windows UI language > Simplified Chinese.  Chinese stays the default
because the tool was written for Chinese documents first.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

CATALOG_DIR = Path(__file__).resolve().parent / "locales"
DEFAULT_LOCALE = "zh"
LOCALES: dict[str, str] = {"zh": "简体中文", "en": "English"}
AUTO = "auto"
ENV_OVERRIDE = "PDFMEND_LANG"

_lock = threading.Lock()
_current: str | None = None
_catalogs: dict[str, dict[str, str]] = {}


# ------------------------------------------------------------------ catalogs
def available_locales() -> dict[str, str]:
    """Locale code -> its own name, in that language (never translated)."""
    return dict(LOCALES)


def normalize(code: Any) -> str:
    """Map ``en_US.UTF-8`` / ``zh-Hans`` / ``EN`` onto a supported code, or ''."""
    if not code:
        return ""
    text = str(code).strip().lower().replace("_", "-")
    for separator in (".", "@"):
        text = text.split(separator)[0]
    primary = text.split("-")[0]
    return primary if primary in LOCALES else ""


def catalog(code: str | None = None) -> dict[str, str]:
    """The loaded catalog for ``code`` (default: the active locale)."""
    target = normalize(code) or get_locale()
    with _lock:
        cached = _catalogs.get(target)
        if cached is not None:
            return dict(cached)
    data = _read_catalog(target)
    with _lock:
        _catalogs[target] = data
    return dict(data)


def _read_catalog(code: str) -> dict[str, str]:
    path = CATALOG_DIR / f"{code}.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v) for k, v in raw.items() if isinstance(v, (str, int, float))}


def reload() -> None:
    """Forget cached catalogs (tests use this after touching ``PDFMEND_LANG``)."""
    with _lock:
        _catalogs.clear()


# ------------------------------------------------------------------ locale
def _stored_language() -> str:
    try:
        from pdfmend.config.settings import Settings

        return str(Settings().get("language", "") or "")
    except Exception:  # a broken settings store must not break startup
        return ""


def _system_locale() -> str:
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        code = normalize(os.environ.get(name, ""))
        if code:
            return code
    if os.name == "nt":
        try:
            import ctypes

            lang_id = int(ctypes.windll.kernel32.GetUserDefaultUILanguage())
            return "zh" if (lang_id & 0x3FF) == 0x04 else "en"
        except Exception:
            pass
    try:
        import locale as _locale

        return normalize(_locale.getlocale()[0])
    except Exception:
        return ""


def resolve_locale() -> str:
    """The locale a fresh process should start in."""
    forced = normalize(os.environ.get(ENV_OVERRIDE, ""))
    if forced:
        return forced
    preferred = normalize(_stored_language())
    if preferred:
        return preferred
    return _system_locale() or DEFAULT_LOCALE


def get_locale() -> str:
    global _current
    with _lock:
        if _current is None:
            _current = resolve_locale()
        return _current


def apply_locale(code: str) -> str:
    """Switch the in-process locale without persisting anything."""
    global _current
    target = normalize(code) or DEFAULT_LOCALE
    with _lock:
        _current = target
    return target


def set_locale(preference: str) -> str:
    """Persist ``auto`` / ``zh`` / ``en`` and switch to the resulting locale."""
    raw = (preference or "").strip().lower()
    if raw == AUTO:
        _save_preference(AUTO)
        return apply_locale(resolve_locale())
    target = normalize(raw) or DEFAULT_LOCALE
    _save_preference(target)
    return apply_locale(target)


def _save_preference(value: str) -> None:
    try:
        from pdfmend.config.settings import Settings

        Settings().set("language", value)
    except Exception:  # read-only store, no Qt, ... : the session still switches
        pass


def preference() -> str:
    """What the user picked (``auto`` when they never chose)."""
    raw = str(_stored_language() or "").strip().lower()
    return raw if raw == AUTO or normalize(raw) else AUTO


# ------------------------------------------------------------------ lookup
def _lookup(key: str, code: str) -> str:
    text = _catalog_for(code).get(key)
    if text is None and code != DEFAULT_LOCALE:
        text = _catalog_for(DEFAULT_LOCALE).get(key)
    return key if text is None else text


def _catalog_for(code: str) -> dict[str, str]:
    with _lock:
        cached = _catalogs.get(code)
    if cached is None:
        cached = _read_catalog(code)
        with _lock:
            _catalogs[code] = cached
    return cached


def t(key: str, /, **kwargs: Any) -> str:
    """Translate ``key`` into the active locale, filling ``{named}`` slots.

    Catalog text is always run through ``str.format`` so a literal brace has to
    be written as ``{{`` / ``}}`` -- ``tests/test_i18n.py`` enforces that.  An
    unresolvable slot leaves the text untouched rather than raising mid-render.
    """
    text = _lookup(key, get_locale())
    try:
        return text.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return text


def tn(key: str, count: int, /, **kwargs: Any) -> str:
    """Translate a counted noun: ``key.one`` for 1, ``key.other`` otherwise."""
    suffix = "one" if int(count) == 1 else "other"
    return t(f"{key}.{suffix}", count=count, **kwargs)
