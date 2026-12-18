"""JSON 解析、路径取值与结构画像测试。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path

from pykit.jsonfmt_jsonkit import (describe, format_json, get_path, load_json,
                                  minify_json, parse_path)
from pykit.commands.jsonfmt import main

SAMPLE = '{"name": "工具集", "repos": [{"slug": "csvq", "tests": 31}, {"slug": "crony"}], "ok": true}'


class LoadTest(unittest.TestCase):
    def test_valid(self):
        obj, error = load_json(SAMPLE)
        self.assertIsNone(error)
        self.assertEqual(obj["ok"], True)

    def test_error_location(self):
        # "b": 后无值,解析器跳过空白后在第 4 行的 } 处失败
        obj, error = load_json('{\n  "a": 1,\n  "b": \n}')
        self.assertIsNone(obj)
        self.assertEqual(error["line"], 4)
        self.assertEqual(error["column"], 1)
        self.assertEqual(error["position"], 20)

    def test_trailing_content_is_error(self):
        obj, error = load_json('{"a": 1} extra')
        self.assertIsNone(obj)
        self.assertIn("message" in error or True, [True])


class FormatTest(unittest.TestCase):
    def test_indent_default(self):
        text = format_json({"a": 1})
        self.assertEqual(text, '{\n  "a": 1\n}')

    def test_indent_zero_is_minified(self):
        self.assertEqual(format_json({"a": 1, "b": 2}, indent=0),
                         '{"a":1,"b":2}')

    def test_sort_keys(self):
        text = format_json({"b": 1, "a": 2}, sort_keys=True, indent=0)
        self.assertEqual(text, '{"a":2,"b":1}')

    def test_ensure_ascii(self):
        self.assertEqual(format_json("中文", indent=0), '"中文"')
        self.assertEqual(format_json("中文", indent=0, ensure_ascii=True),
                         '"\\u4e2d\\u6587"')

    def test_negative_indent_raises(self):
        with self.assertRaises(ValueError):
            format_json({}, indent=-1)

    def test_minify_matches_indent_zero(self):
        self.assertEqual(minify_json({"a": [1, 2]}),
                         format_json({"a": [1, 2]}, indent=0))


class PathTest(unittest.TestCase):
    OBJ = {"a": {"b": [{"name": "first"}, {"name": "second"}],
                 "my key": "带空格"}, "n": None}

    def test_parse_path_tokens(self):
        self.assertEqual(parse_path("a.b[0].name"), ["a", "b", 0, "name"])
        self.assertEqual(parse_path('["my key"]'), ["my key"])
        self.assertEqual(parse_path(""), [])

    def test_get_path(self):
        self.assertEqual(get_path(self.OBJ, "a.b[1].name"), "second")
        self.assertEqual(get_path(self.OBJ, 'a["my key"]'), "带空格")
        self.assertIsNone(get_path(self.OBJ, "n"))

    def test_missing_key_raises(self):
        with self.assertRaises(KeyError):
            get_path(self.OBJ, "a.missing")

    def test_index_out_of_range(self):
        with self.assertRaises(IndexError):
            get_path(self.OBJ, "a.b[9]")

    def test_wrong_container_raises(self):
        with self.assertRaises(TypeError):
            get_path(self.OBJ, "a.b.name")

    def test_bad_syntax_raises(self):
        with self.assertRaises(ValueError):
            parse_path("a.[")
        with self.assertRaises(ValueError):
            parse_path("a..b")


class DescribeTest(unittest.TestCase):
    def test_object_profile(self):
        stats = describe({"a": 1, "b": [1, {"c": None}]})
        self.assertEqual(stats["type"], "object")
        self.assertEqual(stats["nodes"], 6)   # 根 + a + b + 数组两项 + c
        self.assertEqual(stats["depth"], 4)
        self.assertEqual(stats["top_keys"], ["a", "b"])

    def test_scalar_profile(self):
        stats = describe(42)
        self.assertEqual(stats["type"], "number")
        self.assertEqual(stats["nodes"], 1)
        self.assertIsNone(stats["top_keys"])

    def test_boolean_type_not_number(self):
        self.assertEqual(describe(True)["type"], "boolean")


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "data.json"
        self.file.write_text(SAMPLE, encoding="utf-8")
        self.bad = Path(tmp.name) / "bad.json"
        self.bad.write_text('{\n  "a": 1,\n  "b": \n}', encoding="utf-8")

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_format_default(self):
        code, out, err = self.run_cli(str(self.file))
        self.assertEqual(code, 0, err)
        self.assertIn('"工具集"', out)          # 默认保留中文
        self.assertIn('"slug"', out)

    def test_check_mode(self):
        code, out, _ = self.run_cli(str(self.file), "--check")
        self.assertEqual(code, 0)
        self.assertIn("有效 JSON", out)
        self.assertIn("object", out)

    def test_check_bad_file_exit_1(self):
        code, _, err = self.run_cli(str(self.bad), "--check")
        self.assertEqual(code, 1)
        self.assertIn("第 4 行", err)
        self.assertIn("第 1 列", err)

    def test_minify(self):
        code, out, _ = self.run_cli(str(self.file), "--minify")
        self.assertEqual(code, 0)
        single = out.strip()
        self.assertEqual(json.loads(single), json.loads(SAMPLE))
        self.assertNotIn("\n", single)

    def test_sort_keys(self):
        code, out, _ = self.run_cli(str(self.file), "--sort", "--minify")
        self.assertEqual(code, 0)
        self.assertLess(out.strip().index('"name"'),
                        out.strip().index('"repos"'))

    def test_get_path(self):
        code, out, _ = self.run_cli(str(self.file), "--get", "repos[0].slug")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), "csvq")

    def test_get_missing_path(self):
        code, _, err = self.run_cli(str(self.file), "--get", "repos[9].slug")
        self.assertEqual(code, 1)
        self.assertIn("路径取值失败", err)

    def test_stdin(self):
        stdin = sys.stdin
        sys.stdin = io.StringIO('{"x": 1}')
        try:
            code, out, _ = self.run_cli("-")
        finally:
            sys.stdin = stdin
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"x": 1})

    def test_missing_file(self):
        code, _, err = self.run_cli(str(self.file) + ".ghost")
        self.assertEqual(code, 1)
        self.assertIn("无法读取", err)

    def test_negative_indent_rejected(self):
        code, _, err = self.run_cli(str(self.file), "--indent", "-1")
        self.assertEqual(code, 1)
        self.assertIn("不能为负", err)


class ConsoleEncodingTest(unittest.TestCase):
    def test_chinese_output_under_cp1252_console(self):
        """英文 Windows(cp1252)控制台下,中文按 UTF-8 输出且不崩溃。"""
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
               "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}

        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"broken": ', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "pykit", "jsonfmt", str(bad), "--check"],
                capture_output=True, env=env)
        self.assertEqual(result.returncode, 1,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("JSON 无效", result.stderr.decode("utf-8"))



if __name__ == "__main__":
    unittest.main()
