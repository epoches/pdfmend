"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pdfmend import __version__, feedback, fields, licensing, llm, structure
from pdfmend.extract import extract
from pdfmend.i18n import apply_locale, resolve_locale, t
from pdfmend.quality import score_document
from pdfmend.services.conversion import (
    DEFAULT_FORMATS as _DEFAULT_FORMATS,
    FORMATS,
    SUPPORTED,
    convert_file,
    normalize_formats,
    scan_files,
)

DEFAULT_FORMATS = "md,xlsx,html"


def _utf8_when_piped() -> None:
    """Keep UTF-8 in logs/CI; leave an interactive console's code page alone.

    Windows defaults a piped stdout to the ANSI code page (CP936 on Chinese
    systems), which turns Chinese diagnostics into mojibake in CI and editor
    terminals. Piped output is almost always consumed as UTF-8, so say UTF-8.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty() and (stream.encoding or "").lower() not in ("utf-8", "utf8"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _p(text: str = "") -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "utf-8"
        print(text.encode(enc, "replace").decode(enc))


def _bar(score: int, width: int = 20) -> str:
    filled = int(round(score / 100 * width))
    return "[" + "#" * filled + "." * (width - filled) + "]"


def _prescan_lang(argv: list[str]) -> str:
    """Read ``--lang`` before argparse builds the (localized) help strings."""
    for index, arg in enumerate(argv):
        if arg == "--lang" and index + 1 < len(argv):
            return argv[index + 1]
        if arg.startswith("--lang="):
            return arg.split("=", 1)[1]
    return ""


def _convert_one(src: Path, outdir: Path, formats: set[str], quiet: bool, ocr: str = "never") -> int | None:
    result = convert_file(src, output_dir=outdir, formats=sorted(formats), ocr=ocr)
    if not result.ok:
        _p(t("cli.convert.failed", name=src.name, error=result.error))
        return None
    report = result.report
    if not quiet:
        _p(f"{src.name}")
        _p(f"  {_bar(report.score)} {report.score}/100  {report.verdict}")
        for table in report.tables:
            flag = f"  [{','.join(table.flags)}]" if table.flags else ""
            where = f"p{table.page}".ljust(5) if table.page else "     "
            _p(f"  - table {table.id:<4} {where} {table.shape:>8}  conf {table.confidence:.2f}{flag}")
        for reason in report.reasons:
            _p(f"  · {reason}")
        steps = list(dict.fromkeys(result.report.document.meta.get("ocr_steps") or []))
        if steps:
            _p(t("cli.convert.preprocess", steps=", ".join(steps)))
        for err in result.report.document.meta.get("ocr_errors") or []:
            _p(f"  ! OCR {err}")
        for warning in result.warnings:
            _p(f"  ! {warning}")
        if result.outputs:
            _p(f"  -> {', '.join(result.output_names)}")
        _p()
    return report.score


def cmd_convert(args: argparse.Namespace) -> int:
    files = scan_files(args.input)
    missing = [p for p in args.input if not Path(p).exists()]
    for path in missing:
        _p(t("cli.convert.skipped", path=path))
    if not files:
        _p(t("cli.convert.nothing"))
        return 1
    try:
        normalize_formats(args.format)
    except ValueError as exc:
        _p(str(exc))
        return 1

    scores = []
    for src in files:
        try:
            score = _convert_one(
                src,
                Path(args.outdir) if args.outdir else src.parent,
                set(normalize_formats(args.format)),
                args.quiet,
                ocr=args.ocr,
            )
        except Exception as e:  # noqa: BLE001 - one bad file must not kill the batch
            _p(f"{src.name}: {type(e).__name__}: {e}")
            continue
        if score is not None:
            scores.append(score)
    if args.strict and scores and min(scores) < args.strict:
        _p(t("cli.convert.strict", score=min(scores), limit=args.strict))
        return 2
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    srcs = [Path(p) for p in args.input]
    worst = 100
    for src in srcs:
        try:
            report = score_document(extract(src, ocr=args.ocr))
        except Exception as e:  # noqa: BLE001
            _p(f"{src.name}: {type(e).__name__}: {e}")
            worst = 0
            continue
        worst = min(worst, report.score)
        _p(f"{src.name}  {_bar(report.score)} {report.score}/100  {report.verdict}")
        for reason in report.reasons:
            _p(f"  · {reason}")
    return 0 if worst >= 60 else 2


def cmd_fields(args: argparse.Namespace) -> int:
    src = Path(args.input)
    if not src.is_file():
        _p(t("cli.fields.not_found", path=src))
        return 1
    if not args.schema and not args.profile:
        _p(t("cli.fields.need_input"))
        return 1
    schema_path = Path(args.schema) if args.schema else None
    try:
        messages = fields.dry_run_messages(
            src, schema_path, profile=args.profile, ocr=args.ocr, vision=args.vision
        )
    except (ValueError, OSError) as exc:
        _p(t("cli.fields.failed", error=exc))
        return 2
    if args.dry_run:
        preview = json.dumps(messages, ensure_ascii=False, indent=2)
        preview = _redact_images(preview)
        _p(preview[:4000])
        _p(t("cli.fields.dry_run"))
        return 0
    try:
        target = fields.run(
            src,
            schema_path,
            profile=args.profile,
            out=Path(args.out) if args.out else None,
            provider=args.provider,
            model=args.model,
            ocr=args.ocr,
            vision=args.vision,
            chunk=args.chunk,
        )
    except (llm.LLMError, ValueError, OSError) as exc:
        _p(t("cli.fields.failed", error=exc))
        return 2
    cfg = llm.config_from_env(args.provider, args.model)
    data = json.loads(target.read_text(encoding="utf-8"))
    stats = data.get("stats", {})
    _p(f"{src.name} -> {target.name}")
    _p(
        t(
            "cli.fields.summary",
            profile=data.get("profile"),
            pages=stats.get("pages", "?"),
            chunks=stats.get("chunks", "?"),
            passes=stats.get("passes", 1),
        )
    )
    _p(
        t(
            "cli.fields.stats",
            found=stats.get("found", 0),
            fields=stats.get("fields", 0),
            conflicts=stats.get("conflicts", 0),
            score=data.get("quality", {}).get("score", "?"),
        )
    )
    for name in stats.get("missing") or []:
        _p(t("cli.fields.missing", name=name))
    _p(f"  · {cfg.describe()}")
    if args.vision:
        _p(t("cli.fields.vision_sent"))
    _p(t("cli.fields.disclaimer"))
    return 0


def cmd_structure(args: argparse.Namespace) -> int:
    src = Path(args.input)
    if not src.is_file():
        _p(t("cli.fields.not_found", path=src))
        return 1
    try:
        doc = extract(src, ocr=args.ocr)
    except Exception as exc:  # noqa: BLE001
        _p(f"{src.name}: {type(exc).__name__}: {exc}")
        return 2
    counts = structure.counts(doc.blocks)
    _p(t("cli.structure.pages", name=src.name, pages=doc.pages, blocks=len(doc.blocks)))
    for kind, number in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
        _p(f"  {kind:<14} {number}")
    if args.json:
        payload = json.dumps(doc.structure or {}, ensure_ascii=False, indent=2)
        if args.out:
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload + "\n", encoding="utf-8")
            _p(t("cli.structure.written", path=out))
        else:
            _p(payload)
        return 0
    for block in doc.blocks:
        if block.kind == "heading":
            indent = "  " * max(0, (block.level or 1) - 1)
            _p(f"{indent}# {block.text}")
        elif block.kind in ("bullet_list", "numbered_list"):
            items = block.items or [""]
            _p(t("cli.structure.list_item", count=len(block.items or []), preview=items[0][:50]))
    return 0


def _redact_images(text: str) -> str:
    """Dry-run output: show that images are attached without dumping base64."""
    marker = "data:image/png;base64,"
    while True:
        start = text.find(marker)
        if start < 0:
            return text
        end = text.find('"', start + len(marker))
        if end < 0:
            return text
        text = text[:start] + f"<page image, {end - start - len(marker)} bytes of base64>" + text[end:]


def cmd_feedback_add(args: argparse.Namespace) -> int:
    try:
        tree = feedback.load_structure(args.structure)
        item = feedback.record(
            tree,
            args.block,
            args.to,
            document=args.document,
            document_type=args.document_type,
            note=args.note,
        )
        path = feedback.append(item, args.file)
    except feedback.FeedbackError as exc:
        _p(str(exc))
        return 1
    _p(
        t(
            "cli.feedback.recorded",
            block=item["block_id"],
            original=item["original_type"],
            corrected=item["corrected_type"],
            path=path,
        )
    )
    return 0


def cmd_feedback_list(args: argparse.Namespace) -> int:
    try:
        records = feedback.load(args.file)
    except feedback.FeedbackError as exc:
        _p(str(exc))
        return 1
    for item in records[-max(1, args.limit):]:
        page = t("cli.feedback.page", page=item["page"]) if item.get("page") else ""
        _p(
            f"{item.get('created_at', '')}  {item.get('block_id', '')}{page}  "
            f"{item.get('original_type')} → {item.get('corrected_type')}  "
            f"{(item.get('original_text') or '')[:60]}"
        )
    if not records:
        _p(t("cli.feedback.empty", path=args.file))
    return 0


def cmd_feedback_stats(args: argparse.Namespace) -> int:
    try:
        data = feedback.stats(feedback.load(args.file))
    except feedback.FeedbackError as exc:
        _p(str(exc))
        return 1
    _p(t("cli.feedback.total", count=data["total"]))
    for label, count in data["transitions"].items():
        _p(f"  {label:<28} {count}")
    for label, count in data["by_document_type"].items():
        _p(f"  [{label}] {count}")
    return 0


def cmd_register(args: argparse.Namespace) -> int:
    ok, message = licensing.register(args.user, args.code, allow_server=not args.offline)
    _p(("✅ " if ok else "❌ ") + message)
    return 0 if ok else 1


def cmd_request_code(args: argparse.Namespace) -> int:
    result = licensing.request_code(args.user, args.email, args.txn)
    _p(("✅ " if result.ok else "❌ ") + result.message)
    if result.ok:
        _p(t("cli.request.machine", machine=licensing.machine_id()))
        _p(t("cli.request.next"))
    return 0 if result.ok else 1


def cmd_license(_: argparse.Namespace) -> int:
    _p(licensing.license_summary())
    _p(t("cli.license.machine", machine=licensing.machine_id()))
    _p(t("cli.license.state_file", path=licensing.state_path()))
    return 0


def cmd_version(_: argparse.Namespace) -> int:
    _p(f"pdfmend {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pdfmend", description=t("cli.description"))
    p.add_argument("-V", "--version", action="version", version=f"pdfmend {__version__}")
    p.add_argument("--lang", choices=("auto", "zh", "en"), default=None, help=t("cli.lang_help"))
    sub = p.add_subparsers(dest="cmd")

    c = sub.add_parser("convert", aliases=["c"], help=t("cli.convert.help"))
    c.add_argument("input", nargs="+", help=t("cli.arg.input"))
    c.add_argument("-o", "--outdir", help=t("cli.arg.outdir"))
    c.add_argument("-f", "--format", default=DEFAULT_FORMATS, help=t("cli.arg.format", formats=",".join(FORMATS)))
    c.add_argument("-q", "--quiet", action="store_true")
    c.add_argument("--strict", type=int, metavar="N", help=t("cli.arg.strict"))
    c.add_argument(
        "--ocr",
        choices=("auto", "always", "never"),
        default="auto",
        help=t("cli.arg.ocr"),
    )
    c.set_defaults(func=cmd_convert)

    k = sub.add_parser("check", aliases=["k"], help=t("cli.check.help"))
    k.add_argument("input", nargs="+")
    k.add_argument("--ocr", choices=("auto", "always", "never"), default="auto")
    k.set_defaults(func=cmd_check)

    f = sub.add_parser("fields", help=t("cli.fields.help"))
    f.add_argument("input", help=t("cli.arg.file"))
    f.add_argument("--schema", help=t("cli.arg.schema"))
    f.add_argument(
        "--profile",
        choices=("resume", "contract", "research_report", "default"),
        help=t("cli.arg.profile"),
    )
    f.add_argument("--provider", choices=("deepseek", "qwen", "openai"), help=t("cli.arg.provider"))
    f.add_argument("--model", help=t("cli.arg.model"))
    f.add_argument("--ocr", choices=("auto", "always", "never"), default="auto")
    f.add_argument("-o", "--out", help=t("cli.arg.out"))
    f.add_argument(
        "--no-chunk",
        dest="chunk",
        action="store_false",
        help=t("cli.arg.no_chunk"),
    )
    f.add_argument("--vision", action="store_true", help=t("cli.arg.vision"))
    f.add_argument("--dry-run", action="store_true", help=t("cli.arg.dry_run"))
    f.set_defaults(func=cmd_fields, chunk=True)

    s = sub.add_parser("structure", help=t("cli.structure.help"))
    s.add_argument("input")
    s.add_argument("--ocr", choices=("auto", "always", "never"), default="auto")
    s.add_argument("--json", action="store_true", help=t("cli.arg.json"))
    s.add_argument("-o", "--out", help=t("cli.arg.out_structure"))
    s.set_defaults(func=cmd_structure)

    fb = sub.add_parser("feedback", help=t("cli.feedback.help"))
    fbs = fb.add_subparsers(dest="feedback_cmd")
    fa = fbs.add_parser("add", help=t("cli.feedback.add.help"))
    fa.add_argument("--structure", required=True, help=t("cli.arg.structure_file"))
    fa.add_argument("--block", required=True, help=t("cli.arg.block"))
    fa.add_argument("--to", required=True, choices=feedback.KINDS, help=t("cli.arg.to"))
    fa.add_argument("--note", default="", help=t("cli.arg.note"))
    fa.add_argument("--document", default="", help=t("cli.arg.document"))
    fa.add_argument("--document-type", default="", help=t("cli.arg.document_type"))
    fa.add_argument("--file", default=str(feedback.DEFAULT_FILE))
    fa.set_defaults(func=cmd_feedback_add)
    fl = fbs.add_parser("list", help=t("cli.feedback.list.help"))
    fl.add_argument("--file", default=str(feedback.DEFAULT_FILE))
    fl.add_argument("--limit", type=int, default=20)
    fl.set_defaults(func=cmd_feedback_list)
    fs = fbs.add_parser("stats", help=t("cli.feedback.stats.help"))
    fs.add_argument("--file", default=str(feedback.DEFAULT_FILE))
    fs.set_defaults(func=cmd_feedback_stats)
    fb.set_defaults(func=lambda _a: (_p(fb.format_help()) or 1))

    v = sub.add_parser("version", help=t("cli.version.help"))
    v.set_defaults(func=cmd_version)

    r = sub.add_parser("register", help=t("cli.register.help"))
    r.add_argument("--user", required=True, help=t("cli.arg.user"))
    r.add_argument("--code", required=True, help=t("cli.arg.code"))
    r.add_argument("--offline", action="store_true", help=t("cli.arg.offline"))
    r.set_defaults(func=cmd_register)

    lic = sub.add_parser("license", help=t("cli.license.help"))
    lic.set_defaults(func=cmd_license)

    req = sub.add_parser("request-code", help=t("cli.request.help"))
    req.add_argument("--user", required=True, help=t("cli.arg.request_user"))
    req.add_argument("--email", required=True, help=t("cli.arg.email"))
    req.add_argument("--txn", required=True, help=t("cli.arg.txn"))
    req.set_defaults(func=cmd_request_code)
    return p


def main(argv: list[str] | None = None) -> int:
    _utf8_when_piped()
    argv = list(sys.argv[1:] if argv is None else argv)

    # The language must be settled before argparse renders any help string.
    requested = _prescan_lang(argv)
    if requested and requested != "auto":
        apply_locale(requested)
    else:
        apply_locale(resolve_locale())

    parser = build_parser()
    if not argv:
        parser.print_help()
        return 0
    if argv[0] not in (
        "convert", "c", "check", "k", "fields", "structure", "feedback",
        "register", "license", "request-code", "version",
        "-V", "--version", "-h", "--help", "--lang",
    ):
        argv = ["convert", *argv]
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
