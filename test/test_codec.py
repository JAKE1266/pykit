"""base64/hex/url 编解码与格式检测测试(RFC 4648 向量锚定)。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest

from pathlib import Path

from pykit.codec_core import (b64_decode, b64_encode, detect, hex_decode,
                              hex_encode, url_decode, url_encode)
from pykit.commands.codec import main


class B64Test(unittest.TestCase):
    def test_rfc4648_vectors(self):
        self.assertEqual(b64_encode(b""), "")
        self.assertEqual(b64_encode(b"f"), "Zg==")
        self.assertEqual(b64_encode(b"fo"), "Zm8=")
        self.assertEqual(b64_encode(b"foo"), "Zm9v")
        self.assertEqual(b64_encode(b"foob"), "Zm9vYg==")
        self.assertEqual(b64_encode(b"fooba"), "Zm9vYmE=")
        self.assertEqual(b64_encode(b"foobar"), "Zm9vYmFy")

    def test_roundtrip_with_padding_variants(self):
        for data in (b"", b"f", b"fo", b"foo", b"foobar", b"\x00\xff"):
            self.assertEqual(b64_decode(b64_encode(data)), data)
            self.assertEqual(b64_decode(b64_encode(data, padding=False)),
                             data)                       # 缺 padding 宽容

    def test_whitespace_tolerant(self):
        self.assertEqual(b64_decode("Zm9v\n\tYm Fy"), b"foobar")

    def test_urlsafe_alphabet(self):
        data = bytes(range(251, 256))                    # 含 +/ 产物
        standard = b64_encode(data)
        urlsafe = b64_encode(data, urlsafe=True)
        self.assertNotEqual(standard, urlsafe)
        self.assertEqual(b64_decode(urlsafe, urlsafe=True), data)

    def test_urlsafe_decode_accepts_standard_too(self):
        # urlsafe 解码对 +/ 做了归一化,标准串也能解
        self.assertEqual(b64_decode("Zm9vYg==", urlsafe=True), b"foob")

    def test_invalid_raises(self):
        for text in ("Zm9v!", "###", "@@@@"):
            with self.assertRaises(ValueError):
                b64_decode(text)


class HexTest(unittest.TestCase):
    def test_encode(self):
        self.assertEqual(hex_encode(b"hello"), "68656c6c6f")
        self.assertEqual(hex_encode(b"hello", uppercase=True), "68656C6C6F")
        self.assertEqual(hex_encode(b"hello", sep=" "), "68 65 6c 6c 6f")
        self.assertEqual(hex_encode(b"hello", sep=":"), "68:65:6c:6c:6f")

    def test_decode_tolerant(self):
        # "hello" 的 hex 是 68 开头(0x48 是 'H')
        self.assertEqual(hex_decode("68656c6c6f"), b"hello")
        self.assertEqual(hex_decode("68 65 6c 6c 6f"), b"hello")
        self.assertEqual(hex_decode("68:65:6C:6C:6F"), b"hello")
        self.assertEqual(hex_decode("0x6865"), b"\x68\x65")
        self.assertEqual(hex_decode("48"), b"H")
        self.assertEqual(hex_decode(""), b"")

    def test_invalid_raises(self):
        with self.assertRaises(ValueError):
            hex_decode("48g5")               # 非法字符
        with self.assertRaises(ValueError):
            hex_decode("486")                # 奇数长度


class UrlTest(unittest.TestCase):
    def test_encode(self):
        self.assertEqual(url_encode("hello"), "hello")
        self.assertEqual(url_encode("hello world"), "hello%20world")
        self.assertEqual(url_encode("hello world", plus_space=True),
                         "hello+world")
        self.assertEqual(url_encode("中文"), "%E4%B8%AD%E6%96%87")
        self.assertEqual(url_encode("a/b"), "a%2Fb")
        self.assertEqual(url_encode("a/b", safe="/"), "a/b")

    def test_decode(self):
        self.assertEqual(url_decode("%E4%B8%AD%E6%96%87"), "中文")
        self.assertEqual(url_decode("hello+world"), "hello world")
        self.assertEqual(url_decode("hello+world", plus_space=False),
                         "hello+world")
        self.assertEqual(url_decode("100%"), "100%")  # 悬空百分号按原文

    def test_roundtrip(self):
        for text in ("中文 test", "a&b=c?d/e", "100%", "🎉"):
            self.assertEqual(url_decode(url_encode(text)), text)


class DetectTest(unittest.TestCase):
    def test_hex_detected(self):
        candidates = detect("68656c6c6f")
        self.assertEqual(candidates[0]["format"], "hex")
        self.assertEqual(candidates[0]["decoded"], "hello")

    def test_url_detected(self):
        candidates = detect("%E4%B8%AD%E6%96%87")
        self.assertEqual(candidates[0]["format"], "url")

    def test_base64_detected(self):
        candidates = detect("Zm9vYmFy")
        self.assertTrue(any(c["format"].startswith("base64")
                            for c in candidates))

    def test_plain_text_no_hex_candidate(self):
        # "hello world" 含空格与非法 hex 字符,不应误判为 hex
        formats = [c["format"] for c in detect("hello world")]
        self.assertNotIn("hex", formats)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_b64_roundtrip(self):
        code, out, err = self.run_cli("b64", "encode", "hello")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "aGVsbG8=")
        code, out, _ = self.run_cli("b64", "decode", "aGVsbG8=")
        self.assertEqual(out.strip(), "hello")

    def test_b64_urlsafe_flag(self):
        # U+FFFD 的 UTF-8 编码会产生 '/' 与 '+';urlsafe 下变成 '_-' 
        code, out, _ = self.run_cli("b64", "encode", "�")
        self.assertEqual(code, 0)
        self.assertIn("+", out)
        code, out, _ = self.run_cli("b64", "encode", "�", "--urlsafe")
        self.assertIn("-", out)
        self.assertNotIn("+", out)

    def test_hex_sep(self):
        code, out, _ = self.run_cli("hex", "encode", "hello", "--sep", " ")
        self.assertEqual(out.strip(), "68 65 6c 6c 6f")

    def test_hex_decode_spaces(self):
        code, out, _ = self.run_cli("hex", "decode", "68 65 6c 6c 6f")
        self.assertEqual(out.strip(), "hello")

    def test_url_cjk(self):
        code, out, _ = self.run_cli("url", "encode", "中文")
        self.assertEqual(out.strip(), "%E4%B8%AD%E6%96%87")
        code, out, _ = self.run_cli("url", "decode", "%E4%B8%AD%E6%96%87")
        self.assertEqual(out.strip(), "中文")

    def test_url_plus_semantics(self):
        code, out, _ = self.run_cli("url", "decode", "a+b")
        self.assertEqual(out.strip(), "a b")
        code, out, _ = self.run_cli("url", "decode", "a+b",
                                    "--no-plus-space")
        self.assertEqual(out.strip(), "a+b")

    def test_stdin_input(self):
        stdin = sys.stdin
        sys.stdin = io.StringIO("hello")
        try:
            code, out, _ = self.run_cli("hex", "encode", "-")
        finally:
            sys.stdin = stdin
        self.assertEqual(out.strip(), "68656c6c6f")

    def test_detect_human_and_json(self):
        code, out, _ = self.run_cli("detect", "68656c6c6f")
        self.assertEqual(code, 0)
        self.assertIn("[hex]", out)
        code, out, _ = self.run_cli("detect", "68656c6c6f", "--json")
        data = json.loads(out)
        self.assertEqual(data[0]["format"], "hex")

    def test_decode_binary_requires_raw(self):
        code, _, err = self.run_cli("hex", "decode", "ff")
        self.assertEqual(code, 1)
        self.assertIn("--raw", err)

    def test_invalid_b64_rejected(self):
        code, _, err = self.run_cli("b64", "decode", "Zm9v!")
        self.assertEqual(code, 1)
        self.assertIn("非法字符", err)


class ConsoleEncodingTest(unittest.TestCase):
    def test_chinese_output_under_cp1252_console(self):
        """英文 Windows(cp1252)控制台下,中文按 UTF-8 输出且不崩溃。"""
        env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
               "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}

        result = subprocess.run(
            [sys.executable, "-m", "pykit", "codec", "b64", "decode", "Zm9v!"],
            capture_output=True, env=env)
        self.assertEqual(result.returncode, 1,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("非法字符", result.stderr.decode("utf-8"))



if __name__ == "__main__":
    unittest.main()
