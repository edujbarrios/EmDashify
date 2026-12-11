"""Command-line interface for EmDashify."""

from __future__ import annotations

import argparse
import difflib
import sys
from pathlib import Path

from . import __version__
from .core import analyze, _ensure_distinct_paths
from .inplace import convert_in_place
from .word import convert_docx, check_docx


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="emdashify",
        description="Convert explicit -- markers to an em dash (—).",
        epilog="Use --file for documents. --in-place creates a .bak backup before changing a file.",
    )
    parser.add_argument("text", nargs="?", help="Text to convert; read standard input if omitted")
    parser.add_argument("--file", type=Path, metavar="PATH", help="Read a UTF-8 text, Markdown, or Word .docx file")
    parser.add_argument("--output", type=Path, metavar="PATH", help="Write converted text or Word document to a new file")
    parser.add_argument("--in-place", action="store_true", help="Update --file safely, saving its original content in a .bak backup")
    spacing = parser.add_mutually_exclusive_group()
    spacing.add_argument(
        "--compact", action="store_true", help="Use compact em dashes (the default)"
    )
    spacing.add_argument(
        "--spaced", action="store_true",
        help="Use the previous style: preserve spaces and only convert standalone --"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--markdown", action="store_true", help="Protect Markdown code spans and blocks")
    mode.add_argument("--plain", action="store_true", help="Treat input as plain text, even for .md files")
    parser.add_argument("--check", action="store_true", help="Exit 1 when conversion is needed; do not write")
    parser.add_argument("--diff", action="store_true", help="Show a unified diff instead of converted text")
    parser.add_argument("--stats", action="store_true", help="Report text replacement count to stderr")
    parser.add_argument("--version", action="version", version=f"emdashify {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; return 0 on success or 1 if --check detects a change."""
    parser = _parser()
    args = parser.parse_args(argv)
    compact = not args.spaced
    # Pipes use UTF-8 consistently and preserve original line endings, including
    # CRLF files on Windows. Interactive console streams keep their encoding.
    for stream in (sys.stdin, sys.stdout):
        if not stream.isatty() and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="")
    if args.file is not None and args.text is not None:
        parser.error("provide either text or --file, not both")
    if args.output is not None and args.file is None:
        parser.error("--output requires --file")
    if args.in_place and args.file is None:
        parser.error("--in-place requires --file")
    if args.in_place and args.output is not None:
        parser.error("--in-place cannot be combined with --output")
    if args.in_place and args.stats:
        parser.error("--stats cannot be combined with --in-place; preview first")
    if args.in_place and (args.check or args.diff):
        parser.error("--in-place cannot be combined with --check or --diff")
    if args.file is not None and args.output is not None:
        try:
            _ensure_distinct_paths(args.file, args.output)
        except (ValueError, OSError) as exc:
            parser.error(f"--output must differ from --file: {exc}")
    if args.check and args.output is not None:
        parser.error("--check cannot be combined with --output")
    if args.diff and args.output is not None:
        parser.error("--diff cannot be combined with --output")
    if args.file is None and args.text is None and sys.stdin.isatty():
        parser.error("provide text, --file, or input via standard input")

    if args.file is not None and args.file.suffix.lower() == ".docx":
        if args.markdown or args.plain:
            parser.error("--markdown and --plain are for text files, not Word documents")
        if args.diff:
            parser.error("--diff is not supported for Word documents; use --check")
        if args.stats:
            parser.error("--stats is not supported for Word documents; use --check")
        if not args.check and args.output is None and not args.in_place:
            parser.error("Word documents require --output or --in-place (or use --check)")
        try:
            if args.in_place:
                changed = convert_in_place(args.file, compact=compact)
                message = f"Updated {args.file} (backup: {args.file}.bak)" if changed else f"{args.file}: no changes needed"
                print(message, file=sys.stderr)
                return 0
            if args.check:
                changed = check_docx(args.file, compact=compact)
                print(
                    f"{args.file}: {'changes needed' if changed else 'no changes needed'}",
                    file=sys.stderr,
                )
                return 1 if changed else 0
            convert_docx(args.file, args.output, compact=compact)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.exit(2, f"emdashify: {exc}\n")
        print(f"Written to {args.output}", file=sys.stderr)
        return 0

    if args.file is not None:
        try:
            with args.file.open("r", encoding="utf-8", newline="") as stream:
                original = stream.read()
        except (OSError, UnicodeError) as exc:
            parser.exit(2, f"emdashify: {exc}\n")
        markdown = args.file.suffix.lower() in {".md", ".markdown", ".mdown"}
        label = str(args.file)
    elif args.text is not None:
        original = args.text
        markdown = False
        label = "text"
    else:
        original = sys.stdin.read()
        markdown = False
        label = "stdin"
    if args.markdown:
        markdown = True
    elif args.plain:
        markdown = False

    if args.in_place:
        try:
            changed = convert_in_place(args.file, compact=compact, markdown=markdown)
        except (OSError, UnicodeError, TypeError, ValueError, RuntimeError) as exc:
            parser.exit(2, f"emdashify: {exc}\n")
        message = f"Updated {args.file} (backup: {args.file}.bak)" if changed else f"{args.file}: no changes needed"
        print(message, file=sys.stderr)
        return 0

    try:
        report = analyze(original, compact=compact, markdown=markdown)
        converted = report.converted
    except (TypeError, ValueError) as exc:
        parser.error(str(exc))

    changed = report.changed
    if args.stats:
        print(f"{label}: {report.replacements} replacement(s)", file=sys.stderr)
    if args.diff:
        sys.stdout.writelines(
            difflib.unified_diff(
                original.splitlines(keepends=True),
                converted.splitlines(keepends=True),
                fromfile=label,
                tofile=f"{label} (emdashify)",
            )
        )
        return 1 if args.check and changed else 0
    if args.check:
        if changed:
            print(f"{label}: changes needed", file=sys.stderr)
            return 1
        print(f"{label}: no changes needed", file=sys.stderr)
        return 0
    if args.output is not None:
        try:
            with args.output.open("w", encoding="utf-8", newline="") as stream:
                stream.write(converted)
        except OSError as exc:
            parser.exit(2, f"emdashify: {exc}\n")
        print(f"Written to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(converted)
        if args.text is not None:
            sys.stdout.write("\n")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
