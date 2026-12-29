import os
import tempfile
import time
import unittest
from pathlib import Path

from codehatch.scanner import scan_project


class ScannerTests(unittest.TestCase):
    def test_counts_effective_lines_and_excludes_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "src" / "main.py").write_text(
                "# comment\n\nprint('a')\nprint('b')\n", encoding="utf-8"
            )
            (root / "node_modules" / "pkg" / "index.js").write_text(
                "console.log('ignore')\n" * 100, encoding="utf-8"
            )
            result = scan_project(root)
            self.assertEqual(result.effective_loc, 2)
            self.assertEqual(result.source_files, 1)
            self.assertEqual(result.language_loc["Python"], 2)
            self.assertGreaterEqual(result.skipped_directories, 1)

    def test_skips_minified_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.min.js").write_text("x();\n" * 100, encoding="utf-8")
            result = scan_project(root)
            self.assertEqual(result.effective_loc, 0)

    def test_ignores_python_docstrings_and_block_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text(
                '"""module docs\nmore docs\n"""\n'
                "def run():\n"
                '    """function docs"""\n'
                "    return 1  # inline comment\n",
                encoding="utf-8",
            )
            (root / "app.js").write_text(
                "/* block\ncomment */\n"
                "const url = 'https://example.com'; // inline\n"
                "const marker = '/* not comment */';\n",
                encoding="utf-8",
            )
            result = scan_project(root)
            self.assertEqual(result.language_loc["Python"], 2)
            self.assertEqual(result.language_loc["JavaScript"], 2)

    def test_codehatchignore_supports_globs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".codehatchignore").write_text("generated/**\n*.skip.py\n", encoding="utf-8")
            (root / "generated").mkdir()
            (root / "generated" / "big.py").write_text("x=1\n" * 50, encoding="utf-8")
            (root / "a.skip.py").write_text("x=1\n" * 20, encoding="utf-8")
            (root / "keep.py").write_text("x=1\n", encoding="utf-8")
            result = scan_project(root)
            self.assertEqual(result.effective_loc, 1)

    def test_does_not_follow_symlink_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            (outside / "secret.py").write_text("x=1\n" * 25, encoding="utf-8")
            try:
                (root / "linked").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            result = scan_project(root)
            self.assertEqual(result.effective_loc, 0)
            self.assertGreaterEqual(result.skipped_links, 1)

    def test_rejects_project_at_or_under_a_directory_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            (target / "subproject").mkdir(parents=True)
            link = Path(tmp) / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            for project in (link, link / "subproject"):
                with self.subTest(project=project), self.assertRaises(ValueError):
                    scan_project(project)

    def test_does_not_read_linked_ignore_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            (root / "main.py").write_text("answer = 42\n", encoding="utf-8")
            outside = Path(tmp) / "external.txt"
            outside.write_text("*.py\n", encoding="utf-8")
            try:
                (root / ".codehatchignore").symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            self.assertEqual(scan_project(root).effective_loc, 1)


if __name__ == "__main__":
    unittest.main()
