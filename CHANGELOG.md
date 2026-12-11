# Changelog

All notable changes to this project will be documented here.

## [0.5.0] - Unreleased

- Protect common URLs, email addresses, CLI flags, command separators and HTML comments.
- Expand conservative Markdown protection to links, front matter, table separators and block quotes.
- Prevent output aliases (including hard links) from overwriting the original in Python and CLI file conversion.
- Reject hard-linked files for in-place conversion.
- Avoid edits across Word fields, revision nodes and hyperlink boundaries; skip complex field contents.
- Add immutable `ConversionReport`, `analyze()` and explicit plain-text `reverse()`.
- Add CLI `--stats` for text and Markdown, preserve protected-token separators and use UTF-8 for redirected CLI streams.
- Fix Windows newline handling and make regression fixtures platform-independent.
- Add safety regression tests; preserve the dependency-free text core and existing public APIs.

## [0.4.0] - 2026-11-06

- Add opt-in `--in-place` CLI editing for text, Markdown, and Word documents.
- Save the original file as a `.bak` backup, without overwriting existing backups.
- Add `convert_in_place(path)` to the Python API.
- Use a temporary file and atomic replacement to avoid truncating source files on failed conversion.
- Reject `--output` when it points to the input file; reject symlink in-place edits.
- Add regression tests for backups, collisions, file permissions, and Word formatting.

## [0.3.0] - 2026-11-05

- Make compact em dash typography the default: `word--word` and `word -- word` produce `word—word`.
- Remove surrounding horizontal spaces around explicit `--` without removing line breaks.
- Apply the same default to text, Markdown, CLI, and Word `.docx` conversion.
- Add `--spaced` (CLI) and `compact=False` (Python) to preserve the previous behavior.
- Extend regression tests for compact conversion, Word formatting, Markdown protection, and spacing.

## [0.2.1] - 2026-11-05

- Refresh the README title and clarify the em dash's frequent use in ChatGPT, Claude, and other LLM responses.
- Restore a minimal, standard PyPI version badge link for reliable GitHub Markdown rendering.
- Keep the Pew Research Center reference and document the QWERTY keyboard motivation more explicitly.

## [0.2.0] - 2026-11-05

- Add conversion for complete Microsoft Word `.docx` documents, including text in tables, headers, footers, hyperlinks, and accessible text boxes; preserve run formatting.
- Add `convert_docx(path, output)` and `check_docx(path)` in Python.
- Add Word support to the CLI: `--file input.docx --output output.docx`, `--check`, and `--compact`.
- Keep Word dependencies optional via `pip install "emdashify[word]"`.
- Refresh README tagline and document Word conversion with conservative behavior.

## [0.1.0] - 2026-11-05

- Initial release for Python 3.10+ with zero runtime dependencies.
- Convert explicit standalone `--` markers into Unicode em dashes (`—`).
- Support optional compact `word--word` conversion.
- Offer Markdown-aware conversion that preserves common code spans and blocks.
- Provide `convert()`, `check()`, and `convert_file()` in Python.
- Include a CLI for text, stdin, and files with `--check`, `--diff`, and `--output`.
- Add automated tests, wheel/source-distribution checks, and Trusted Publishing to PyPI.
- License under BSD-3-Clause-Attribution, requiring an acknowledgment when redistributing the package.
