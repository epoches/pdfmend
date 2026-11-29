"""Internationalisation: catalog parity, placeholders, and locale resolution.

The rules from ``pdfmend.i18n.core`` are not documentation here, they are
assertions: a half-translated or brace-mangled catalog fails the build instead of
showing ``{count}`` to a user.
"""

from __future__ import annotations

import json
import re
import string
from pathlib import Path

import pytest

from pdfmend import i18n
from pdfmend.i18n import core

SRC = Path(__file__).resolve().parents[1] / "src" / "pdfmend"
CATALOGS = core.CATALOG_DIR
LOCALE_CODES = sorted(core.LOCALES)


def _raw(code: str) -> dict[str, str]:
    return json.loads((CATALOGS / f"{code}.json").read_text(encoding="utf-8"))


def _fields(text: str) -> set[str]:
    """Named slots in ``text`` (``{seconds:.0f}`` counts as ``seconds``)."""
    found: set[str] = set()
    for _, field, _, _ in string.Formatter().parse(text):
        if not field:
            continue
        found.add(re.split(r"[.\[]", field)[0])
    return found


# ------------------------------------------------------------------ catalogs
@pytest.mark.parametrize("code", LOCALE_CODES)
def test_every_locale_file_exists_and_parses(code):
    path = CATALOGS / f"{code}.json"
    assert path.is_file(), path
    data = _raw(code)
    assert data, "catalog is empty"
    for key, value in data.items():
        assert isinstance(key, str) and key, "keys must be non-empty strings"
        assert isinstance(value, str), f"{key} must be a string"


@pytest.mark.parametrize("code", [c for c in LOCALE_CODES if c != core.DEFAULT_LOCALE])
def test_translations_match_the_source_keys(code):
    source = _raw(core.DEFAULT_LOCALE)
    other = _raw(code)
    assert set(other) == set(source), (
        f"{code} is out of sync: "
        f"missing={sorted(set(source) - set(other))} extra={sorted(set(other) - set(source))}"
    )


@pytest.mark.parametrize("code", [c for c in LOCALE_CODES if c != core.DEFAULT_LOCALE])
def test_placeholders_match_the_source(code):
    source = _raw(core.DEFAULT_LOCALE)
    other = _raw(code)
    mismatched = {
        key: (_fields(source[key]), _fields(other[key]))
        for key in source
        if key in other and _fields(source[key]) != _fields(other[key])
    }
    assert not mismatched, f"{code} placeholder mismatch: {mismatched}"


@pytest.mark.parametrize("code", LOCALE_CODES)
def test_catalog_strings_format_without_error(code):
    """A stray single brace would blow up ``str.format`` at runtime."""
    for key, value in _raw(code).items():
        slots = _fields(value)
        try:
            value.format(**{name: 1 for name in slots})
        except (KeyError, IndexError, ValueError) as exc:  # pragma: no cover - guard
            pytest.fail(f"{code}:{key} does not format: {exc}")


def test_counted_keys_come_in_pairs():
    source = _raw(core.DEFAULT_LOCALE)
    for key in source:
        if key.endswith(".one"):
            assert key[: -len(".one")] + ".other" in source, key


# ------------------------------------------------------------------ lookup
def test_missing_key_falls_back_to_the_key_itself(monkeypatch):
    monkeypatch.setattr(core, "_current", "en")
    assert core.t("no.such.key") == "no.such.key"


def test_unknown_placeholder_leaves_the_text_alone(monkeypatch):
    monkeypatch.setitem(core._catalogs, "zh", {"demo.text": "值 {a}"})
    monkeypatch.setattr(core, "_current", "zh")
    assert core.t("demo.text", b=1) == "值 {a}"


def test_plural_picks_one_and_other(monkeypatch):
    monkeypatch.setitem(
        core._catalogs,
        "en",
        {"demo.one": "1 file", "demo.other": "{count} files"},
    )
    monkeypatch.setattr(core, "_current", "en")
    assert core.tn("demo", 1) == "1 file"
    assert core.tn("demo", 0) == "0 files"
    assert core.tn("demo", 7) == "7 files"


def test_locale_switch_is_process_wide(monkeypatch):
    try:
        for code in LOCALE_CODES:
            assert core.apply_locale(code) == code
            assert core.get_locale() == code
            assert core.t("nav.home") == _raw(code)["nav.home"]
    finally:
        core.apply_locale(core.DEFAULT_LOCALE)


# ------------------------------------------------------------------ resolution
@pytest.mark.parametrize(
    "raw,expected",
    [
        ("en", "en"),
        ("EN_us.UTF-8", "en"),
        ("zh-Hans", "zh"),
        ("zh_CN.UTF-8@euro", "zh"),
        ("", ""),
        ("fr", ""),
        (None, ""),
    ],
)
def test_normalize(raw, expected):
    assert core.normalize(raw) == expected


def test_env_override_wins_over_everything(monkeypatch):
    monkeypatch.setenv(core.ENV_OVERRIDE, "en")
    monkeypatch.setattr(core, "_stored_language", lambda: "zh")
    monkeypatch.setattr(core, "_system_locale", lambda: "zh")
    assert core.resolve_locale() == "en"


def test_stored_preference_beats_the_system(monkeypatch):
    monkeypatch.delenv(core.ENV_OVERRIDE, raising=False)
    monkeypatch.setattr(core, "_stored_language", lambda: "en")
    monkeypatch.setattr(core, "_system_locale", lambda: "zh")
    assert core.resolve_locale() == "en"


def test_auto_means_follow_the_system(monkeypatch):
    monkeypatch.delenv(core.ENV_OVERRIDE, raising=False)
    monkeypatch.setattr(core, "_stored_language", lambda: core.AUTO)
    monkeypatch.setattr(core, "_system_locale", lambda: "en")
    assert core.resolve_locale() == "en"
    monkeypatch.setattr(core, "_system_locale", lambda: "")
    assert core.resolve_locale() == core.DEFAULT_LOCALE


# ------------------------------------------------------------------ call sites
def test_every_translation_key_used_in_the_source_exists():
    """``t("x.y")`` with a typo would silently render as ``x.y``.

    Covers the ``_t`` / ``tn`` aliases too: a counted key may be passed as the bare
    base name as long as the ``.one`` / ``.other`` pair exists.
    """
    known = set(_raw(core.DEFAULT_LOCALE))
    pattern = re.compile(
        r"""(?<![\w.])(?:_?t|_?tn)\(\s*["']([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+)["']"""
    )
    missing: dict[str, str] = {}
    for path in SRC.rglob("*.py"):
        if "i18n" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for key in pattern.findall(text):
            pair = (key + ".one" in known) and (key + ".other" in known)
            if key not in known and not pair:
                missing.setdefault(key, str(path.relative_to(SRC)))
    assert not missing, f"keys used but not in the catalog: {missing}"


def test_desktop_and_cli_strings_are_not_hardcoded_chinese():
    """GUI/CLI text must come from the catalog; regexes and prompts live elsewhere."""
    cjk = re.compile(r"[\u4e00-\u9fff]")
    allowed = {
        "i18n/core.py",  # locale names are shown in their own language
        "chunk.py",  # prompt scaffolding keeps the document language
        "extract.py",  # CJK detection ranges
        "layout.py",  # Chinese CV layouts
        "merge.py",  # date regex
        "profiles.py",  # profile aliases (简历 / 合同 / 研报)
        "quality.py",  # numeric and date patterns
        "render.py",  # markdown list markers
        "structure.py",  # Chinese heading patterns
        "llm.py",  # no longer expected, but keep room for model hints
    }
    offenders = []
    for folder in (SRC / "desktop", SRC / "cli.py"):
        paths = folder.rglob("*.py") if folder.is_dir() else [folder]
        for path in paths:
            rel = str(path.relative_to(SRC)).replace("\\", "/")
            if rel in allowed:
                continue
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if cjk.search(line) and not line.lstrip().startswith("#"):
                    offenders.append(f"{rel}:{lineno}: {line.strip()[:80]}")
    assert not offenders, "hardcoded Chinese outside the catalog:\n" + "\n".join(offenders)
