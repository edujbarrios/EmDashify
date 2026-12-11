"""Text conversion with a compact default and Markdown-aware mode."""

from __future__ import annotations

import re
from pathlib import Path
from dataclasses import dataclass
import os

EM_DASH = "\u2014"

# Only standalone double hyphens, not CLI flags, URLs, dates, or triple hyphens.
_STANDALONE = re.compile(r"(?<!\S)--(?!\S)")
# Compact mode also accepts two hyphens between alphabetic words (e.g. "hello--world").
_BETWEEN_LETTERS = re.compile(r"(?<=[^\W\d_])--(?=[^\W\d_])")
_BACKTICK_RUN = re.compile(r"(?<!\\)\x60+")
# Protect common machine-readable tokens without introducing runtime dependencies.
_PROTECTED = re.compile(
    r"<!--[\s\S]*?(?:-->|$)"
    r"|<[/!?]?[A-Za-z][^<>\r\n]*>"
    r"|(?:[A-Za-z][A-Za-z0-9+.-]*://|mailto:|www\.)[^\s<>]+"
    r"|[\w.!#$%&'*+/=?^_`{|}~-]+@[\w.-]+\.[A-Za-z]{2,}"
    r"|(?<![\w.-])(?:[\w-]+\.)+[A-Za-z]{2,}(?:[/?#][^\s<>]*)?"
    r"|(?<![\w-])(?:--[\w-]+|xn--[\w-]+)"
    r"|(?m:^[ \t]*(?:\$[ \t]+)?(?:git|python(?:3)?|pip(?:3)?|uv|npm|npx|docker|kubectl|curl|ssh|rm|cp|mv|grep|find|sed|awk|ls|cat|echo|printf)\b[^\r\n]*[ \t]--(?=[ \t]|$)[^\r\n]*)"
    , re.IGNORECASE
)
_MARKDOWN_LINK = re.compile(
    r"!?\[[^\]\r\n]*\]\((?:[^()\r\n]|\([^()\r\n]*\))*\)"
    r"|!?\[[^\]\r\n]*\]\[[^\]\r\n]*\]"
    r"|(?m:^[ \t]{0,3}\[[^\]\r\n]+\]:[^\r\n]*)"
)
_TABLE_DELIMITER = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)+\|?[ \t]*$")

_FENCE = re.compile(r"^ {0,3}(?P<marker>`{3,}|~{3,})(?P<info>[^\r\n]*)")
_INDENTED_CODE = re.compile(r"^(?: {4}|\t)")
_MARKDOWN_EXTENSIONS = {".md", ".markdown", ".mdown"}


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def _protected_ranges(text: str, markdown: bool) -> list[tuple[int, int]]:
    ranges = [m.span() for m in _PROTECTED.finditer(text)]
    if not markdown:
        return _merge_ranges(ranges)

    ranges.extend(m.span() for m in _MARKDOWN_LINK.finditer(text))
    offset = 0
    fence: tuple[str, int] | None = None
    front_matter: str | None = None
    for index, line in enumerate(text.splitlines(keepends=True)):
        content = line.rstrip("\r\n")
        stripped = content.strip()
        # Conservatively preserve front matter and block quotes, including nested code.
        if index == 0 and stripped in {"---", "+++"}:
            front_matter = stripped
            ranges.append((offset, offset + len(line)))
        elif front_matter is not None:
            ranges.append((offset, offset + len(line)))
            if stripped == front_matter or (front_matter == "---" and stripped == "..."):
                front_matter = None
        else:
            candidate = re.sub(r"^ {0,3}(?:[-+*]|\d+[.)])[ \t]+", "", content)
            matched = _FENCE.match(candidate)
            if fence is not None:
                ranges.append((offset, offset + len(line)))
                if matched:
                    marker, info = matched.group("marker", "info")
                    if marker[0] == fence[0] and len(marker) >= fence[1] and not info.strip():
                        fence = None
            elif matched and (matched.group("marker")[0] == "~" or "\x60" not in matched.group("info")):
                marker = matched.group("marker")
                fence = (marker[0], len(marker))
                ranges.append((offset, offset + len(line)))
            elif _INDENTED_CODE.match(content) or re.match(r"^ {0,3}>", content) or _TABLE_DELIMITER.fullmatch(content):
                ranges.append((offset, offset + len(line)))
        offset += len(line)

    # Code spans can contain URLs or tags; scan across these without treating
    # their contents as prose. Match equal-length delimiter runs.
    runs = list(_BACKTICK_RUN.finditer(text))
    next_same: dict[int, int] = {}
    closing_for: dict[int, int] = {}
    for i in range(len(runs) - 1, -1, -1):
        length = len(runs[i].group())
        if length in next_same:
            closing_for[i] = next_same[length]
        next_same[length] = i
    blocked = _merge_ranges(ranges)
    j = 0
    i = 0
    while i < len(runs):
        opening = runs[i]
        while j < len(blocked) and blocked[j][1] <= opening.start():
            j += 1
        if j < len(blocked) and blocked[j][0] <= opening.start():
            i += 1
            continue
        closing = closing_for.get(i)
        if closing is not None:
            ranges.append((opening.start(), runs[closing].end()))
            i = closing + 1
        else:
            i += 1
    return _merge_ranges(ranges)


def _conversion_spans(
    text: str, compact: bool, *, markdown: bool = False
) -> list[tuple[int, int, int]]:
    """Return non-protected edits as (start, end, first-hyphen position)."""
    if "--" not in text:
        return []
    protected = _protected_ranges(text, markdown)
    candidates = [(m.start(), m.end(), True) for m in _STANDALONE.finditer(text)]
    if compact:
        candidates.extend((m.start(), m.end(), False) for m in _BETWEEN_LETTERS.finditer(text))
    candidates.sort()
    spans: list[tuple[int, int, int]] = []
    j = 0
    for marker, end, standalone in candidates:
        while j < len(protected) and protected[j][1] <= marker:
            j += 1
        if j < len(protected) and protected[j][0] < end:
            continue
        start = marker
        if compact and standalone:
            lower = protected[j - 1][1] if j else 0
            upper = protected[j][0] if j < len(protected) else len(text)
            while start > lower and text[start - 1] in " \t":
                start -= 1
            while end < upper and text[end] in " \t":
                end += 1
            # Keep separators beside protected tokens: compact punctuation must
            # not accidentally extend an auto-detected URL or email address.
            if (lower > 0 and start == lower) or (upper < len(text) and end == upper):
                start, end = marker, marker + 2
        # Adjacent standalone markers may share whitespace; each dash is retained.
        if spans:
            start = max(start, spans[-1][1])
        spans.append((start, end, marker))
    return spans


def _apply_spans(text: str, spans: list[tuple[int, int, int]]) -> str:
    output: list[str] = []
    cursor = 0
    for start, end, _ in spans:
        output.append(text[cursor:start])
        output.append(EM_DASH)
        cursor = end
    output.append(text[cursor:])
    return "".join(output)


@dataclass(frozen=True)
class ConversionReport:
    """Immutable result of a non-mutating text analysis."""

    converted: str
    replacements: int

    @property
    def changed(self) -> bool:
        return self.replacements > 0


def analyze(text: str, *, compact: bool = True, markdown: bool = False) -> ConversionReport:
    """Return converted text and the number of replacements without writing files."""
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    spans = _conversion_spans(text, compact, markdown=markdown)
    return ConversionReport(_apply_spans(text, spans), len(spans))


def reverse(text: str, *, spaced: bool = True) -> str:
    """Replace em dashes with double hyphens; this is not a lossless inverse.

    This explicit plain-text operation does not parse document syntax.
    Existing surrounding whitespace is not duplicated.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    if not spaced:
        return text.replace(EM_DASH, "--")
    return re.sub(r"[ \t]*—[ \t]*", " -- ", text)


def _ensure_distinct_paths(source: Path, destination: Path) -> None:
    if source.resolve() == destination.resolve():
        raise ValueError("output must be different from the source file; use in-place conversion")
    try:
        same = os.path.samefile(source, destination)
    except FileNotFoundError:
        same = False
    if same:
        raise ValueError("output must be different from the source file; use in-place conversion")


def convert(text: str, *, compact: bool = True, markdown: bool = False) -> str:
    """Convert explicit double-hyphen markers to the Unicode em dash (U+2014).

    By default, compact typography turns both ``word--word`` and
    ``word -- word`` into ``word—word``, removing adjacent spaces and tabs
    without removing line breaks. It leaves CLI flags like ``--help``,
    triple hyphens, dates, and ordinary hyphens unchanged.

    Set ``compact=False`` to use the earlier conservative rule: convert
    standalone ``--`` but preserve surrounding spaces and ``word--word``.
    Common URLs, emails, CLI flags and HTML comments are protected.
    ``markdown=True`` also conservatively protects code, links and front matter.
    No automatic language or AI-generated-text detection is performed.
    """
    return analyze(text, compact=compact, markdown=markdown).converted


def check(text: str, *, compact: bool = True, markdown: bool = False) -> bool:
    """Return True if converting the supplied text would change it."""
    return convert(text, compact=compact, markdown=markdown) != text


def convert_file(
    path: str | Path,
    *,
    output: str | Path | None = None,
    compact: bool = True,
    markdown: bool | None = None,
) -> str:
    """Convert a UTF-8 text file and optionally write a UTF-8 output file.

    With ``output=None`` the original file is not changed. Markdown detection
    is based on the input extension unless ``markdown`` is explicitly given.
    Newline characters are preserved.
    """
    source = Path(path)
    if output is not None:
        _ensure_distinct_paths(source, Path(output))
    with source.open("r", encoding="utf-8", newline="") as stream:
        original = stream.read()
    use_markdown = source.suffix.lower() in _MARKDOWN_EXTENSIONS if markdown is None else markdown
    result = convert(original, compact=compact, markdown=use_markdown)
    if output is not None:
        with Path(output).open("w", encoding="utf-8", newline="") as stream:
            stream.write(result)
    return result
