"""CLI 端到端测试。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest

from pykit.commands.namecase import main


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = 0
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            try:
                code = main(list(args))
            except SystemExit as exc:  # argparse 用法错误
                code = exc.code if isinstance(exc.code, int) else 1
        return code, stdout.getvalue(), stderr.getvalue()

    def test_default_all_styles(self):
        code, out, _ = self.run_cli("user_profile_id")
        self.assertEqual(code, 0)
        self.assertIn("snake   user_profile_id", out)
        self.assertIn("camel   userProfileId", out)
        self.assertIn("pascal  UserProfileId", out)
        self.assertIn("kebab   user-profile-id", out)
        self.assertIn("upper   USER_PROFILE_ID", out)

    def test_single_style(self):
        code, out, _ = self.run_cli("user_profile_id", "--style", "camel")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "userProfileId")

    def test_json_all(self):
        code, out, _ = self.run_cli("user_name", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["snake"], "user_name")
        self.assertEqual(data["camel"], "userName")

    def test_json_single(self):
        code, out, _ = self.run_cli("user_name", "--style", "pascal", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"name": "user_name", "pascal": "UserName"})

    def test_cjk_and_phrase(self):
        code, out, _ = self.run_cli("hello world", "--style", "pascal")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "HelloWorld")

    def test_utf8_output_under_non_utf8_console(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "namecase", "--help"], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("零依赖", result.stdout.decode("utf-8"))

    def test_utf8_error_under_non_utf8_console(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "namecase", "!!!"], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("无法从输入中提取任何词", result.stderr.decode("utf-8"))

    def test_empty_input(self):
        code, _, err = self.run_cli("   ")
        self.assertEqual(code, 1)
        self.assertIn("无法切分", err)

    def test_unknown_style_via_cli(self):
        code, _, err = self.run_cli("user", "--style", "misty")
        self.assertEqual(code, 2)  # argparse choices 拒绝,退出码 2
        self.assertIn("invalid choice", err)


if __name__ == "__main__":
    unittest.main()
