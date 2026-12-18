"""转换核心与 CLI 端到端测试(输入→输出锚定)。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pykit.csv2md_convert import csv_to_markdown
from pykit.commands.csv2md import main


class ConvertTest(unittest.TestCase):
    def test_basic_table(self):
        out = csv_to_markdown("名称,数量\n键盘,3\n鼠标,5")
        self.assertEqual(out,
                         "| 名称 | 数量 |\n"
                         "| --- | --- |\n"
                         "| 键盘 | 3 |\n"
                         "| 鼠标 | 5 |")

    def test_pipe_escaped(self):
        out = csv_to_markdown("a,b\nx|y,2")
        self.assertNotIn("|y", out.splitlines()[2].replace("\\|", ""))
        self.assertIn("\\|", out)  # 竖线被转义

    def test_quoted_newline_stays_in_one_row(self):
        out = csv_to_markdown('a,b\n"x\ny",z')
        self.assertEqual(out, "| a | b |\n"
                              "| --- | --- |\n"
                              "| x<br>y | z |")
        self.assertEqual(len(out.splitlines()), 3)

    def test_backslash_and_pipe_escaped_in_order(self):
        out = csv_to_markdown("a,b\nx\\|y,2")
        self.assertEqual(out.splitlines()[2], r"| x\\\|y | 2 |")

    def test_utf8_bom_is_ignored(self):
        out = csv_to_markdown("\ufeff名称,数量\n键盘,3")
        self.assertTrue(out.startswith("| 名称 | 数量 |\n"))

    def test_semicolon_auto_delimiter(self):
        out = csv_to_markdown("a;b\n1;2")
        self.assertIn("| a | b |", out)

    def test_no_header_generates_columns(self):
        out = csv_to_markdown("a,1", has_header=False)
        self.assertEqual(out.splitlines()[0], "| 列1 | 列2 |")

    def test_aligns(self):
        out = csv_to_markdown("a,b\n1,2", aligns=["center", "right"])
        self.assertIn("| :---: | ---: |", out)

    def test_aligns_mismatch_raises(self):
        with self.assertRaises(ValueError):
            csv_to_markdown("a,b\n1,2", aligns=["left"])

    def test_bad_align_raises(self):
        with self.assertRaises(ValueError):
            csv_to_markdown("a,b\n1,2", aligns=["middle", "left"])

    def test_ragged_rows_padded_and_trimmed(self):
        out = csv_to_markdown("a,b,c\n1\n1,2,3,4")
        lines = out.splitlines()
        self.assertEqual(len(lines[2].split("|")) - 2, 3)   # 短行补空
        self.assertEqual(len(lines[3].split("|")) - 2, 3)   # 长行截断

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            csv_to_markdown("")
        with self.assertRaises(TypeError):
            csv_to_markdown(None)


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.csv = self.dir / "data.csv"
        self.csv.write_text("名称,数量\n键盘,3\n鼠标,5\n", encoding="utf-8")

    def run_cli(self, *args, stdin=""):
        backup = sys.stdin
        stdout, stderr = io.StringIO(), io.StringIO()
        sys.stdin = io.StringIO(stdin)
        try:
            with contextlib.redirect_stdout(stdout), \
                    contextlib.redirect_stderr(stderr):
                code = main(list(args))
        finally:
            sys.stdin = backup
        return code, stdout.getvalue(), stderr.getvalue()

    def test_file_conversion(self):
        code, out, err = self.run_cli(str(self.csv))
        self.assertEqual(code, 0, err)
        self.assertIn("| 名称 | 数量 |", out)
        self.assertIn("| 键盘 | 3 |", out)

    def test_stdin(self):
        code, out, _ = self.run_cli(stdin="a,b\n1,2")
        self.assertEqual(code, 0)
        self.assertIn("| a | b |", out)

    def test_json_output(self):
        code, out, _ = self.run_cli(str(self.csv), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["source"], str(self.csv))
        self.assertIn("markdown", data)

    def test_no_header(self):
        code, out, _ = self.run_cli(str(self.csv), "--no-header")
        self.assertIn("| 列1 | 列2 |", out)

    def test_missing_file(self):
        code, _, err = self.run_cli(str(self.dir / "ghost.csv"))
        self.assertEqual(code, 1)
        self.assertIn("文件不存在", err)

    def test_empty_stdin(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("没有内容", err)

    def run_module(self, *args, stdin=None):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        return subprocess.run(
            [sys.executable, "-m", "pykit", "csv2md", *args],
            input=stdin, env=env, capture_output=True,
            text=True, encoding="utf-8",
        )

    def test_unicode_stdin_under_cp1252_console(self):
        result = self.run_module(stdin="名称,数量\n键盘,3\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("| 名称 | 数量 |", result.stdout)
        self.assertIn("| 键盘 | 3 |", result.stdout)

    def test_unicode_help_under_cp1252_console(self):
        result = self.run_module("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("零依赖", result.stdout)


if __name__ == "__main__":
    unittest.main()
