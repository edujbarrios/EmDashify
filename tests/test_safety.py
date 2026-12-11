"""Regression tests for context preservation and output safety."""
import os
from pathlib import Path
import tempfile
import unittest

from emdashify import analyze, convert, convert_file, convert_in_place, reverse, convert_docx


class SafetyTests(unittest.TestCase):
    def test_machine_readable_tokens(self):
        for value in (
            "https://example.com/a--b", "user--name@example.com",
            "example.com/a--b", "xn--example", "--hello--world",
            "git checkout -- file", "<!-- a -- b -->",
            "<span data-value='a--b'>",
        ):
            with self.subTest(value=value):
                self.assertEqual(convert(value), value)

    def test_prose_still_converts(self):
        self.assertEqual(convert("Visit https://example.com/a--b -- today"),
                         "Visit https://example.com/a--b — today")
        self.assertEqual(convert("a -- b -- c"), "a—b—c")
        self.assertEqual(convert("see user--name@example.com -- later"),
                         "see user--name@example.com — later")
        self.assertEqual(convert("before -- https://example.com/a--b"),
                         "before — https://example.com/a--b")

    def test_markdown_structures(self):
        protected = (
            "---\ntitle: a--b\n---\n"
            "[label -- here](https://example.com/a--b)\n"
            "[ref]: https://example.com/a--b\n"
            "| -- | -- |\n"
            "> \x60\x60\x60\n> a -- b\n> \x60\x60\x60\n"
            "- \x60\x60\x60\n  a -- b\n  \x60\x60\x60\n"
        )
        self.assertEqual(convert(protected + "Hello -- world", markdown=True),
                         protected + "Hello—world")

    def test_report_and_reverse(self):
        report = analyze("a -- b -- c")
        self.assertEqual(report.replacements, 2)
        self.assertEqual(report.converted, "a—b—c")
        self.assertTrue(report.changed)
        self.assertFalse(analyze(report.converted).changed)
        self.assertEqual(reverse("a—b"), "a -- b")
        self.assertEqual(reverse("a — b", spaced=False), "a -- b")

    def test_output_same_file(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "notes.txt"
            path.write_text("a -- b", encoding="utf-8")
            with self.assertRaises(ValueError):
                convert_file(path, output=path)
            self.assertEqual(path.read_text(encoding="utf-8"), "a -- b")

    def test_hard_link(self):
        with tempfile.TemporaryDirectory() as root:
            path, alias = Path(root) / "notes.txt", Path(root) / "alias.txt"
            path.write_text("a -- b", encoding="utf-8")
            try:
                os.link(path, alias)
            except OSError:
                self.skipTest("hard links unavailable")
            with self.assertRaises(ValueError):
                convert_file(path, output=alias)
            with self.assertRaises(ValueError):
                convert_in_place(path)
            self.assertEqual(alias.read_text(encoding="utf-8"), "a -- b")

    def test_word_complex_field(self):
        try:
            from docx import Document
            from docx.oxml import OxmlElement
            from docx.oxml.ns import qn
        except ImportError:
            self.skipTest("Word extra unavailable")
        with tempfile.TemporaryDirectory() as root:
            source, output = Path(root) / "a.docx", Path(root) / "b.docx"
            doc = Document()
            p = doc.add_paragraph()
            for kind in ("begin", "separate"):
                node = OxmlElement("w:fldChar")
                node.set(qn("w:fldCharType"), kind)
                p.add_run()._r.append(node)
            p.add_run("field -- result")
            node = OxmlElement("w:fldChar")
            node.set(qn("w:fldCharType"), "end")
            p.add_run()._r.append(node)
            p.add_run(" prose -- here")
            doc.save(source)
            convert_docx(source, output)
            self.assertEqual(Document(output).paragraphs[0].text,
                             "field -- result prose—here")


if __name__ == "__main__":
    unittest.main()
