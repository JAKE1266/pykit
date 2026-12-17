"""单位换算核心与 CLI 测试(锚定已知换算点)。"""

import contextlib
import io
import os
import subprocess
import sys
import unittest

from pathlib import Path

from pykit.unitconv_units import UnitError, categories, convert, units_in
from pykit.commands.unitconv import main


class ConvertTest(unittest.TestCase):
    def test_length_known_values(self):
        self.assertAlmostEqual(convert(1, "mi", "km"), 1.609344)
        self.assertAlmostEqual(convert(100, "m", "ft"), 328.0839895)
        self.assertAlmostEqual(convert(1, "in", "cm"), 2.54, places=10)
        self.assertAlmostEqual(convert(1, "nmi", "m"), 1852.0, places=10)

    def test_mass_known_values(self):
        self.assertAlmostEqual(convert(1, "kg", "lb"), 2.20462262)
        self.assertAlmostEqual(convert(1, "t", "kg"), 1000.0, places=10)
        self.assertAlmostEqual(convert(16, "oz", "lb"), 1.0, places=10)

    def test_temperature_anchors(self):
        self.assertAlmostEqual(convert(0, "C", "F"), 32.0, places=10)
        self.assertAlmostEqual(convert(100, "C", "F"), 212.0, places=10)
        self.assertAlmostEqual(convert(0, "C", "K"), 273.15, places=10)
        self.assertAlmostEqual(convert(-40, "C", "F"), -40.0, places=10)
        self.assertAlmostEqual(convert(32, "F", "K"), 273.15, places=10)
        self.assertAlmostEqual(convert(300, "K", "C"), 26.85, places=10)

    def test_data_binary_multiplier(self):
        self.assertEqual(convert(1, "GB", "MB"), 1024.0)
        self.assertEqual(convert(1, "TB", "GB"), 1024.0)
        self.assertEqual(convert(2, "KB", "B"), 2048.0)

    def test_speed_and_area_volume(self):
        self.assertAlmostEqual(convert(36, "km/h", "m/s"), 10.0, places=10)
        self.assertAlmostEqual(convert(1, "knot", "km/h"), 1.852, places=10)
        self.assertAlmostEqual(convert(1, "ha", "m2"), 10000.0, places=10)
        self.assertAlmostEqual(convert(1, "gal", "l"), 3.785411784, places=9)
        self.assertAlmostEqual(convert(1, "acre", "ft2"), 43560.0, places=6)

    def test_identity_and_roundtrip(self):
        self.assertEqual(convert(5, "kg", "kg"), 5.0)
        self.assertAlmostEqual(convert(convert(3, "mi", "m"), "m", "mi"),
                               3.0, places=10)

    def test_case_insensitive_for_most(self):
        self.assertEqual(convert(1, "KM", "M"), 1000.0)
        self.assertEqual(convert(1, "gb", "mb"), 1024.0)
        self.assertEqual(convert(0, "c", "f"), 32.0)

    def test_cross_category_rejected(self):
        with self.assertRaises(UnitError):
            convert(1, "m", "kg")
        with self.assertRaises(UnitError):
            convert(1, "C", "km/h")

    def test_unknown_unit_rejected(self):
        with self.assertRaises(UnitError):
            convert(1, "parsec", "m")
        with self.assertRaises(UnitError):
            convert(1, "m", "foot")

    def test_registry_helpers(self):
        self.assertIn("温度", categories())
        self.assertEqual(units_in("温度"), ["C", "F", "K"])
        self.assertIn("km/h", units_in("速度"))
        with self.assertRaises(UnitError):
            units_in("不存在")


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_basic_conversion(self):
        code, out, err = self.run_cli("100", "m", "ft")
        self.assertEqual(code, 0, err)
        self.assertIn("100 m = 328.084 ft", out)

    def test_temperature(self):
        code, out, _ = self.run_cli("37", "C", "F")
        self.assertEqual(code, 0)
        self.assertIn("98.6 F", out)

    def test_thousands_separator(self):
        code, out, _ = self.run_cli("1,000", "km", "mi")
        self.assertEqual(code, 0)
        self.assertIn("621.371 mi", out)

    def test_precision_flag(self):
        code, out, _ = self.run_cli("1", "mi", "km", "--precision", "3")
        self.assertEqual(code, 0)
        self.assertIn("1.61 km", out)

    def test_list_flag(self):
        code, out, _ = self.run_cli("--list")
        self.assertEqual(code, 0)
        for line in ("长度", "质量", "温度:C  F  K", "速度"):
            self.assertIn(line, out)

    def test_cross_category_error(self):
        code, _, err = self.run_cli("1", "m", "kg")
        self.assertEqual(code, 1)
        self.assertIn("无法与", err)

    def test_unknown_unit_error(self):
        code, _, err = self.run_cli("1", "furlong", "m")
        self.assertEqual(code, 1)
        self.assertIn("未知单位", err)

    def test_bad_value_error(self):
        code, _, err = self.run_cli("abc", "m", "ft")
        self.assertEqual(code, 1)
        self.assertIn("无法解析", err)

    def test_missing_arguments(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("需要 数值", err)


class ConsoleEncodingTest(unittest.TestCase):
    def test_chinese_output_under_cp1252_console(self):
        """英文 Windows(cp1252)控制台下,中文按 UTF-8 输出且不崩溃。"""
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
               "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}

        result = subprocess.run(
            [sys.executable, "-m", "pykit", "unitconv", "1", "m", "kg"],
            capture_output=True, env=env)
        self.assertEqual(result.returncode, 1,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("无法与", result.stderr.decode("utf-8"))



if __name__ == "__main__":
    unittest.main()
