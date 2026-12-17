"""渲染核心与 CLI 端到端测试(字节→行锚定)。"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pykit.hexview_dump import dump_rows, to_text
from pykit.commands.hexview import main


class DumpRowsTest(unittest.TestCase):
    def test_hello_width16(self):
        rows = dump_rows(b"Hello", width=16)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["offset"], 0)
        self.assertEqual(row["bytes"], [72, 101, 108, 108, 111])
        self.assertTrue(row["hex"].startswith("48 65 6c 6c 6f"))
        self.assertEqual(row["ascii"], "Hello")
        # 16 个槽位:5 个十六进制 + 11 个空白占位
        self.assertTrue(row["hex"].startswith("48 65 6c 6c 6f"))
        self.assertIn("  ", row["hex"])  # 不足的槽位有空白占位

    def test_offset_base(self):
        rows = dump_rows(b"AB", width=4, offset=0x100)
        self.assertEqual(rows[0]["offset"], 0x100)
        self.assertIn("00000100", to_text(rows))

    def test_multi_row_width4(self):
        rows = dump_rows(b"abcdef", width=4)
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["offset"] for r in rows], [0, 4])
        self.assertEqual(rows[1]["bytes"], [101, 102])  # e, f

    def test_ascii_placeholder(self):
        rows = dump_rows(b"a\x00\xff~\x7f")
        self.assertEqual(rows[0]["ascii"], "a..~.")

    def test_width_validation(self):
        with self.assertRaises(ValueError):
            dump_rows(b"x", width=0)
        with self.assertRaises(ValueError):
            dump_rows(b"x", width=200)
        with self.assertRaises(ValueError):
            dump_rows(b"x", offset=-1)

    def test_empty(self):
        self.assertEqual(dump_rows(b""), [])

    def test_to_text_empty(self):
        self.assertEqual(to_text([]), "(无数据)")

    def test_to_text_ascii_column(self):
        out = to_text(dump_rows(b"Hello!", width=8))
        self.assertIn("|Hello!|", out)
        self.assertIn("00000000", out)


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.bin = self.dir / "sample.bin"
        self.bin.write_bytes(b"Hello World!")

    def run_cli(self, *args, stdin_bytes: bytes | None = None):
        stdout, stderr = io.StringIO(), io.StringIO()
        backup_stdin = sys.stdin
        if stdin_bytes is not None:
            import sys as _sys
            _sys.stdin = type("FakeStdin", (), {"buffer": io.BytesIO(stdin_bytes),
                                                "readable": lambda self: True})()
        try:
            with contextlib.redirect_stdout(stdout), \
                    contextlib.redirect_stderr(stderr):
                code = main(list(args))
        finally:
            sys.stdin = backup_stdin
        # 二进制 stdin 的 JSON 输出在 stdout(StringIO)中,正确返回
        return code, stdout.getvalue(), stderr.getvalue()

    def test_human_output(self):
        code, out, err = self.run_cli(str(self.bin))
        self.assertEqual(code, 0, err)
        self.assertIn("48 65 6c 6c 6f", out)
        self.assertIn("|Hello World!|", out)
        self.assertIn("00000000", out)
        self.assertIn("显示 12 / 共 12 字节", out)

    def test_offset_and_limit(self):
        code, out, _ = self.run_cli(str(self.bin), "--offset", "6",
                                    "--limit", "5", "--width", "8")
        self.assertEqual(code, 0)
        self.assertIn("00000006", out)
        self.assertIn("|World|", out)
        self.assertIn("57", out)  # 'W'

    def test_offset_beyond_range(self):
        code, out, _ = self.run_cli(str(self.bin), "--offset", "999")
        self.assertEqual(code, 0)
        self.assertIn("无数据显示", out)

    def test_json(self):
        code, out, _ = self.run_cli(str(self.bin), "--json", "--width", "8")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["total"], 12)
        self.assertEqual(data["shown"], 12)
        self.assertEqual(data["rows"][0]["bytes"][:5], [72, 101, 108, 108, 111])

    def test_stdin_mode(self):
        code, out, _ = self.run_cli("--width", "8", stdin_bytes=b"AB\x00CD")
        self.assertEqual(code, 0)
        self.assertIn("41 42 00 43 44", out)
        self.assertIn("|AB.CD|", out)

    def test_utf8_output_under_non_utf8_console(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "hexview", "--help"], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("零依赖", result.stdout.decode("utf-8"))

    def test_missing_file(self):
        code, _, err = self.run_cli(str(self.dir / "ghost.bin"))
        self.assertEqual(code, 1)
        self.assertIn("文件不存在", err)

    def test_invalid_offset(self):
        code, _, err = self.run_cli(str(self.bin), "--offset", "-5")
        self.assertEqual(code, 1)
        self.assertIn("不能为负", err)

    def test_width_guard(self):
        code, _, err = self.run_cli(str(self.bin), "--width", "0")
        self.assertEqual(code, 1)
        self.assertIn("width", err.lower())


if __name__ == "__main__":
    unittest.main()
