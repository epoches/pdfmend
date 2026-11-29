"""Internationalization: two catalogs (Simplified Chinese, English) and :func:`t`.

Typical use::

    from pdfmend.i18n import t, tn

    label.setText(t("nav.home"))
    status.setText(t("convert.status.running", name=path.name))
    summary.setText(tn("convert.file_count", count))

Switching locale: ``set_locale("en")`` persists the choice; ``apply_locale``
only changes the running process (tests, ``--lang`` on the command line).
"""

from pdfmend.i18n.core import (
    AUTO,
    DEFAULT_LOCALE,
    ENV_OVERRIDE,
    LOCALES,
    apply_locale,
    available_locales,
    catalog,
    get_locale,
    normalize,
    preference,
    reload,
    resolve_locale,
    set_locale,
    t,
    tn,
)

__all__ = [
    "AUTO",
    "DEFAULT_LOCALE",
    "ENV_OVERRIDE",
    "LOCALES",
    "apply_locale",
    "available_locales",
    "catalog",
    "get_locale",
    "normalize",
    "preference",
    "reload",
    "resolve_locale",
    "set_locale",
    "t",
    "tn",
]
