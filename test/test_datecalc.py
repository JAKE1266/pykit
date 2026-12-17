"""日期计算核心与 CLI 端到端测试。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest

from datetime import date
from pathlib import Path

from pykit.datecalc_dates import (WEEKDAY_NAMES, add, diff_days, is_workday,
                                 next_workday, parse_date, parse_duration,
                                 weekday_name, workdays_between)
from pykit.commands.datecalc import main

D = date


class ParseDateTest(unittest.TestCase):
    def test_formats(self):
        for text in ("2026-11-28", "2026/11/28", "20261128", "2026年11月28日"):
            self.assertEqual(parse_date(text), D(2026, 11, 28), text)

    def test_relative_words(self):
        base = D(2026, 11, 28)
        self.assertEqual(parse_date("today", base=base), base)
        self.assertEqual(parse_date("今天", base=base), base)
        self.assertEqual(parse_date("yesterday", base=base), D(2026, 11, 27))
        self.assertEqual(parse_date("明天", base=base), D(2026, 11, 29))

    def test_invalid_date_raises(self):
        for text in ("2026-02-30", "2026-13-01", "hello", "2026-11-28 08:00"):
            with self.assertRaises(ValueError):
                parse_date(text)


class ParseDurationTest(unittest.TestCase):
    def test_single_units(self):
        self.assertEqual(parse_duration("30d"), {"days": 30, "months": 0, "years": 0})
        self.assertEqual(parse_duration("2w"), {"days": 14, "months": 0, "years": 0})
        self.assertEqual(parse_duration("3mo"), {"days": 0, "months": 3, "years": 0})
        self.assertEqual(parse_duration("1y"), {"days": 0, "months": 0, "years": 1})

    def test_combo_and_negative(self):
        self.assertEqual(parse_duration("1y2mo3d"),
                         {"days": 3, "months": 2, "years": 1})
        self.assertEqual(parse_duration("-10d"),
                         {"days": -10, "months": 0, "years": 0})
        self.assertEqual(parse_duration("1y 2mo"),
                         {"days": 0, "months": 2, "years": 1})

    def test_invalid_raises(self):
        for text in ("", "10", "2mod", "d30", "1.5d", "10 m"):
            with self.assertRaises(ValueError):
                parse_duration(text)


class AddTest(unittest.TestCase):
    def test_days_and_weeks(self):
        self.assertEqual(add(D(2026, 11, 28), days=30), D(2026, 12, 28))
        self.assertEqual(add(D(2026, 11, 28), days=-31), D(2026, 10, 28))

    def test_month_end_clamping(self):
        self.assertEqual(add(D(2026, 1, 31), months=1), D(2026, 2, 28))
        self.assertEqual(add(D(2024, 1, 31), months=1), D(2024, 2, 29))  # 闰年
        self.assertEqual(add(D(2026, 3, 31), months=-1), D(2026, 2, 28))

    def test_leap_year_year_add(self):
        self.assertEqual(add(D(2024, 2, 29), years=1), D(2025, 2, 28))
        self.assertEqual(add(D(2024, 2, 29), years=4), D(2028, 2, 29))

    def test_year_rollover(self):
        self.assertEqual(add(D(2026, 11, 28), months=3), D(2027, 2, 28))


class DiffWorkdayTest(unittest.TestCase):
    def test_diff_days_signed(self):
        self.assertEqual(diff_days(D(2026, 1, 1), D(2026, 11, 28)), 331)
        self.assertEqual(diff_days(D(2026, 11, 28), D(2026, 1, 1)), -331)

    def test_workdays_full_week(self):
        # 2026-11-02 是周一,到 11-06 周五 = 5 个工作日
        self.assertEqual(workdays_between(D(2026, 11, 2), D(2026, 11, 6)), 5)
        # 整周:11-02(周一)→ 11-08(周日)= 5 个工作日
        self.assertEqual(workdays_between(D(2026, 11, 2), D(2026, 11, 8)), 5)

    def test_workdays_partial_and_weekend_endpoints(self):
        self.assertEqual(workdays_between(D(2026, 11, 7), D(2026, 11, 8)), 0)
        self.assertEqual(workdays_between(D(2026, 11, 6), D(2026, 11, 9)), 2)
        self.assertEqual(workdays_between(D(2026, 11, 28), D(2026, 11, 28)), 0)

    def test_workdays_negative_range(self):
        self.assertEqual(workdays_between(D(2026, 11, 9), D(2026, 11, 6)), -2)

    def test_is_workday_and_next(self):
        self.assertTrue(is_workday(D(2026, 11, 27)))   # 周五
        self.assertFalse(is_workday(D(2026, 11, 28)))  # 周六
        self.assertEqual(next_workday(D(2026, 11, 28)), D(2026, 11, 30))
        self.assertEqual(next_workday(D(2026, 11, 27)), D(2026, 11, 27))

    def test_weekday_names(self):
        self.assertEqual(weekday_name(D(2026, 11, 28)), "周六")
        self.assertEqual(WEEKDAY_NAMES, ("周一", "周二", "周三", "周四",
                                         "周五", "周六", "周日"))


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_add_days(self):
        code, out, err = self.run_cli("add", "2026-11-28", "30d")
        self.assertEqual(code, 0, err)
        self.assertIn("2026-12-28", out)

    def test_add_month_clamp(self):
        code, out, _ = self.run_cli("add", "2026-01-31", "1mo")
        self.assertEqual(code, 0)
        self.assertIn("2026-02-28", out)

    def test_diff_output(self):
        code, out, _ = self.run_cli("diff", "2026-01-01", "2026-11-28")
        self.assertEqual(code, 0)
        self.assertIn("相差 331 天", out)
        self.assertIn("工作日", out)

    def test_workdays_output(self):
        code, out, _ = self.run_cli("workdays", "2026-11-2", "2026-11-8")
        self.assertEqual(code, 0)
        self.assertIn("工作日 5 天", out)

    def test_weekday_output(self):
        code, out, _ = self.run_cli("weekday", "2026-11-28")
        self.assertEqual(code, 0)
        self.assertIn("周六", out)
        self.assertIn("周末", out)
        self.assertIn("2026-11-30", out)

    def test_json_output(self):
        code, out, _ = self.run_cli("diff", "2026-01-01", "2026-11-28",
                                    "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["days"], 331)
        self.assertEqual(data["workdays"], 237)

    def test_relative_word(self):
        code, out, _ = self.run_cli("weekday", "today")
        self.assertEqual(code, 0)
        self.assertIn("周", out)

    def test_bad_date_rejected(self):
        code, _, err = self.run_cli("add", "2026-02-30", "1d")
        self.assertEqual(code, 1)
        self.assertIn("日期不存在", err)

    def test_bad_duration_rejected(self):
        code, _, err = self.run_cli("add", "2026-11-28", "soon")
        self.assertEqual(code, 1)
        self.assertIn("无法识别的时长", err)


class ConsoleEncodingTest(unittest.TestCase):
    def test_chinese_output_under_cp1252_console(self):
        """英文 Windows(cp1252)控制台下,中文按 UTF-8 输出且不崩溃。"""
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
               "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}

        result = subprocess.run(
            [sys.executable, "-m", "pykit", "datecalc", "add", "2026-01-31", "1mo"],
            capture_output=True, env=env)
        self.assertEqual(result.returncode, 0,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("周六", result.stdout.decode("utf-8"))



if __name__ == "__main__":
    unittest.main()
