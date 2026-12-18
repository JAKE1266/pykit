"""解析、审计与 CLI 端到端测试(临时 .env 真实文件)。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pykit.envcheck_audit import audit
from pykit.envcheck_parse import parse_env, read_env_file
from pykit.commands.envcheck import main

SAMPLE = """\
# 数据库配置
DB_HOST=localhost
DB_PORT=5432
DB_PASSWORD="s3cret # not comment"
export API_KEY='abc'
DEBUG=true # 开发开关
EMPTY=
lower_bad=1
BAD-NAME=x
DB_HOST=repeat.example
"""

SAMPLE_ENTRIES = [
    ("DB_HOST", "localhost", 2),
    ("DB_PORT", "5432", 3),
    ("DB_PASSWORD", "s3cret # not comment", 4),
    ("API_KEY", "abc", 5),
    ("DEBUG", "true", 6),
    ("EMPTY", "", 7),
    ("lower_bad", "1", 8),
    ("BAD-NAME", "x", 9),
    ("DB_HOST", "repeat.example", 10),
]


class ParseTest(unittest.TestCase):
    def test_entries_in_order(self):
        entries = parse_env(SAMPLE)
        got = [(e.key, e.value, e.line) for e in entries]
        # 保持出现顺序;重复键各自保留,由审计层报告
        self.assertEqual(got[0], ("DB_HOST", "localhost", 2))
        self.assertEqual(got[-1], ("DB_HOST", "repeat.example", 10))
        self.assertEqual(len(entries), len(SAMPLE_ENTRIES))

    def test_quoted_values(self):
        entries = {e.key: e for e in parse_env(SAMPLE)}
        self.assertEqual(entries["DB_PASSWORD"].value, "s3cret # not comment")
        self.assertTrue(entries["DB_PASSWORD"].quoted)
        self.assertEqual(entries["API_KEY"].value, "abc")
        self.assertTrue(entries["API_KEY"].quoted)

    def test_quoted_values_with_trailing_comments(self):
        entries = parse_env('A="x # y" # comment\nB=\'z\'\t# comment\n')
        self.assertEqual([(e.key, e.value, e.quoted) for e in entries],
                         [("A", "x # y", True), ("B", "z", True)])

    def test_escaped_quotes_do_not_close_value(self):
        entry = parse_env(r'PASSWORD="say \"hello\" # still value" # comment')[0]
        self.assertEqual(entry.value, r'say \"hello\" # still value')
        self.assertTrue(entry.quoted)

    def test_unclosed_quotes_raise(self):
        cases = [('A="unterminated', 1), ("A=1\nB='unterminated", 2)]
        for text, line in cases:
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, f"第 {line} 行引号值未闭合"):
                    parse_env(text)

    def test_trailing_junk_after_quote_raises(self):
        with self.assertRaisesRegex(ValueError, "第 1 行引号值后存在多余内容"):
            parse_env('A="x" junk')

    def test_inline_comment_stripped_when_unquoted(self):
        entry = next(e for e in parse_env(SAMPLE) if e.key == "DEBUG")
        self.assertEqual(entry.value, "true")

    def test_export_prefix(self):
        entry = next(e for e in parse_env(SAMPLE) if e.key == "API_KEY")
        self.assertEqual(entry.line, 5)  # export 前缀被剥除

    def test_comments_and_blank_skipped(self):
        entries = parse_env("# 注释\n\nA=1\n")
        self.assertEqual([(e.key, e.value) for e in entries], [("A", "1")])

    def test_missing_equals_raises(self):
        with self.assertRaises(ValueError) as ctx:
            parse_env("JUST_A_KEY")
        self.assertIn("KEY=VALUE", str(ctx.exception))

    def test_empty_key_raises(self):
        with self.assertRaises(ValueError):
            parse_env("=value")

    def test_type_check(self):
        with self.assertRaises(TypeError):
            parse_env(None)


class AuditTest(unittest.TestCase):
    def entries(self):
        return parse_env(SAMPLE)

    def test_duplicates_detected(self):
        report = audit(self.entries())
        self.assertEqual(report["duplicates"],
                         [{"key": "DB_HOST", "lines": [2, 10]}])
        self.assertFalse(report["ok"])

    def test_empty_values_listed_but_not_fatal(self):
        # 排除重复键与命名问题条目(硬性问题),只剩空值提示 → ok
        filtered = [e for e in self.entries()
                    if e.key not in ("lower_bad", "BAD-NAME")
                    and not (e.key == "DB_HOST" and e.line == 2)]
        report = audit(filtered)
        self.assertTrue(report["ok"])
        self.assertEqual([item["key"] for item in report["empty_values"]],
                         ["EMPTY"])

    def test_naming_issues(self):
        report = audit(self.entries())
        issue_keys = {item["key"] for item in report["naming_issues"]}
        self.assertEqual(issue_keys, {"lower_bad", "BAD-NAME"})

    def test_missing_required(self):
        report = audit(self.entries(), required=["DB_HOST", "SECRET_TOKEN"])
        self.assertEqual(report["missing_required"], ["SECRET_TOKEN"])

    def test_required_present_ok(self):
        # 排除重复与命名问题条目,必填键存在 → ok
        filtered = [e for e in self.entries()
                    if e.key not in ("lower_bad", "BAD-NAME")
                    and not (e.key == "DB_HOST" and e.line == 2)]
        report = audit(filtered, required=["DB_HOST"])
        self.assertTrue(report["ok"])

    def test_compare_environment(self):
        entries = parse_env("PRESENT=1\nABSENT=2\n")
        env = {"PRESENT": "1"}
        report = audit(entries, compare_environment=True, environment=env)
        self.assertEqual(report["missing_in_environment"], ["ABSENT"])
        self.assertTrue(report["ok"])

    def test_ok_clean_file(self):
        report = audit(parse_env("DB_HOST=localhost\nDB_PORT=5432\n"))
        self.assertTrue(report["ok"])


class ReadFileTest(unittest.TestCase):
    def test_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("A=1\n", encoding="utf-8-sig")
            entries = read_env_file(path)
        self.assertEqual(entries[0].value, "1")


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.env_file = self.dir / ".env"
        self.env_file.write_text(SAMPLE, encoding="utf-8")
        self.env_file.write_text(SAMPLE, encoding="utf-8")

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_human_report(self):
        code, out, _ = self.run_cli(str(self.env_file))
        self.assertEqual(code, 1)  # 有硬性问题
        for marker in ("重复键", "命名不规范", "缺少必填键" if False else "DB_HOST"):
            self.assertIn(marker, out)

    def test_json_output(self):
        code, out, _ = self.run_cli(str(self.env_file), "--json")
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertFalse(report["ok"])
        self.assertEqual(report["keys"], 8)

    def test_require_missing(self):
        code, out, _ = self.run_cli(str(self.env_file),
                                    "--require", "SECRET_TOKEN")
        self.assertEqual(code, 1)
        self.assertIn("SECRET_TOKEN", out)  # 缺失必填键在报告(stdout)中

    def test_clean_file_passes(self):
        clean = self.dir / "clean.env"
        clean.write_text("DB_HOST=localhost\nDB_PORT=5432\n", encoding="utf-8")
        code, out, _ = self.run_cli(str(clean))
        self.assertEqual(code, 0)
        self.assertIn("[OK]", out)

    def test_compare_environment(self):
        with mock.patch.dict(os.environ, {"DB_HOST": "x"}, clear=True):
            code, out, _ = self.run_cli(str(self.env_file), "--compare", "--json")
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertIn("DB_PORT", report["missing_in_environment"])

    def test_missing_file(self):
        code, _, err = self.run_cli(str(self.dir / "ghost.env"))
        self.assertEqual(code, 1)
        self.assertIn("文件不存在", err)

    def test_malformed_line(self):
        bad = self.dir / "bad.env"
        bad.write_text("JUST_A_KEY\n", encoding="utf-8")
        code, _, err = self.run_cli(str(bad))
        self.assertEqual(code, 1)
        self.assertIn("KEY=VALUE", err)

    def test_unclosed_quote(self):
        bad = self.dir / "unclosed.env"
        bad.write_text('DB_HOST="unterminated\n', encoding="utf-8")
        code, out, err = self.run_cli(str(bad), "--json")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("引号值未闭合", err)

    def test_help_under_cp1252_strict(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "envcheck", "--help"],
            env=env, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("环境变量文件校验", result.stdout)


if __name__ == "__main__":
    unittest.main()
