"""颜色解析、换算与对比度测试(整数域锚定)。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest

from pathlib import Path

from pykit.colortool_color import (best_text_color, contrast_ratio, darken,
                                  hsl_to_rgb, lighten, parse_color,
                                  relative_luminance, rgb_to_hex, rgb_to_hsl)
from pykit.commands.colortool import main


class ParseTest(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(parse_color("#ff8800"), (255, 136, 0))
        self.assertEqual(parse_color("ff8800"), (255, 136, 0))
        self.assertEqual(parse_color("#f80"), (255, 136, 0))
        self.assertEqual(parse_color("rgb(255,136,0)"), (255, 136, 0))
        self.assertEqual(parse_color("255, 136, 0"), (255, 136, 0))
        self.assertEqual(parse_color("Orange"), (255, 165, 0))
        self.assertEqual(parse_color("  BLACK  "), (0, 0, 0))

    def test_invalid_raises(self):
        for text in ("#ff880", "#gg0000", "(255,0,0)", "rgb(300,0,0)",
                     "999,0,0", "notacolor", ""):
            with self.assertRaises(ValueError):
                parse_color(text)


class ConvertTest(unittest.TestCase):
    def test_hex(self):
        self.assertEqual(rgb_to_hex((255, 136, 0)), "#ff8800")
        self.assertEqual(rgb_to_hex((0, 0, 0)), "#000000")

    def test_hsl_known_value(self):
        # #ff8800 → hsl(32, 100%, 50%)
        self.assertEqual(rgb_to_hsl((255, 136, 0)), (32, 100, 50))

    def test_hsl_roundtrip(self):
        # 整数 HSL 有 ±1 舍入,允许每通道最多偏差 2
        for rgb in ((255, 136, 0), (0, 128, 0), (18, 52, 86), (200, 200, 200)):
            back = hsl_to_rgb(rgb_to_hsl(rgb))
            for got, want in zip(back, rgb):
                self.assertLessEqual(abs(got - want), 2)

    def test_hsl_bounds_rejected(self):
        with self.assertRaises(ValueError):
            hsl_to_rgb((361, 0, 0))
        with self.assertRaises(ValueError):
            hsl_to_rgb((0, 101, 0))
        with self.assertRaises(ValueError):
            hsl_to_rgb((0, 0, -1))


class ContrastTest(unittest.TestCase):
    def test_white_vs_black_is_21(self):
        self.assertAlmostEqual(contrast_ratio((255, 255, 255), (0, 0, 0)),
                               21.0, places=2)

    def test_same_color_is_1(self):
        self.assertAlmostEqual(contrast_ratio((100, 100, 100),
                                              (100, 100, 100)), 1.0)

    def test_luminance_anchors(self):
        self.assertAlmostEqual(relative_luminance((255, 255, 255)), 1.0)
        self.assertAlmostEqual(relative_luminance((0, 0, 0)), 0.0)

    def test_threshold(self):
        # 黄底白字对比度 ~1.07,远低于 4.5,黑字 ~19.7 可读
        self.assertEqual(best_text_color((255, 255, 0)), "black")
        # 深蓝底白字可读
        self.assertEqual(best_text_color((0, 0, 128)), "white")

    def test_unreadable_background_raises(self):
        # 黑白覆盖全域:4.5 阈值下总有一方可读(理论下限 √21≈4.58);
        # 提高阈值到 6 时中灰(白 3.94 / 黑 5.32)双不达标才抛错
        with self.assertRaises(ValueError):
            best_text_color((118, 118, 118), threshold=6)


class ShiftTest(unittest.TestCase):
    def test_lighten_to_white(self):
        self.assertEqual(lighten((255, 136, 0), 100), (255, 255, 255))

    def test_darken_to_black(self):
        self.assertEqual(darken((255, 136, 0), 100), (0, 0, 0))
        self.assertEqual(darken((255, 136, 0), 50), (0, 0, 0))  # l 已是 50%

    def test_amount_out_of_range(self):
        with self.assertRaises(ValueError):
            lighten((0, 0, 0), 150)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_convert(self):
        code, out, err = self.run_cli("convert", "#ff8800")
        self.assertEqual(code, 0, err)
        self.assertIn("#ff8800", out)
        self.assertIn("hsl(32, 100%, 50%)", out)

    def test_convert_json(self):
        code, out, _ = self.run_cli("convert", "orange", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["hex"], "#ffa500")

    def test_contrast(self):
        code, out, _ = self.run_cli("contrast", "#ffffff", "#000000")
        self.assertEqual(code, 0)
        self.assertIn("21.00", out)
        self.assertIn("AAA", out)

    def test_contrast_fails_level(self):
        code, out, _ = self.run_cli("contrast", "gray", "silver")
        self.assertEqual(code, 0)
        self.assertIn("不合格", out)

    def test_text_recommendation(self):
        code, out, _ = self.run_cli("text", "#ff8800")
        self.assertEqual(code, 0)
        self.assertIn("black", out)

    def test_text_gray_goes_black(self):
        # 中灰底:黑字对比 5.32 ≥ 4.5,推荐黑
        code, out, _ = self.run_cli("text", "gray")
        self.assertEqual(code, 0)
        self.assertIn("black", out)

    def test_lighten_darken(self):
        code, out, _ = self.run_cli("darken", "#ff8800", "50")
        self.assertEqual(code, 0)
        self.assertIn("#000000", out)          # 亮度 50% → 0%
        code, out, _ = self.run_cli("lighten", "#ff8800", "100")
        self.assertIn("#ffffff", out)

    def test_bad_color(self):
        code, _, err = self.run_cli("convert", "nope")
        self.assertEqual(code, 1)
        self.assertIn("无法识别的颜色", err)

    def test_negative_amount_rejected(self):
        code, _, err = self.run_cli("lighten", "#000000", "200")
        self.assertEqual(code, 1)
        self.assertIn("[-100,100]", err)


class ConsoleEncodingTest(unittest.TestCase):
    def test_chinese_output_under_cp1252_console(self):
        """英文 Windows(cp1252)控制台下,中文按 UTF-8 输出且不崩溃。"""
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
               "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}

        result = subprocess.run(
            [sys.executable, "-m", "pykit", "colortool", "convert", "nope"],
            capture_output=True, env=env)
        self.assertEqual(result.returncode, 1,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("无法识别的颜色", result.stderr.decode("utf-8"))



if __name__ == "__main__":
    unittest.main()
