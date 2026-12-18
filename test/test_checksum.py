"""核心与 CLI 端到端测试(已知向量锚定)。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pykit.checksum_manifest import (file_digest, format_manifest_line, parse_manifest_text,
                      verify_manifest)
from pykit.commands.checksum import main


class DigestTest(unittest.TestCase):
    def test_known_vectors(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.txt"
            path.write_bytes(b"abc")
            self.assertEqual(file_digest(path, "sha256"),
                             "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
            path.write_bytes(b"hello")
            self.assertEqual(file_digest(path, "md5"),
                             "5d41402abc4b2a76b9719d911017c592")

    def test_chunked_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.bin"
            path.write_bytes(b"x" * (64 * 1024 * 2 + 7))
            digest = file_digest(path, "sha256")
            self.assertEqual(len(digest), 64)

    def test_unsupported_algo(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.txt"
            path.write_bytes(b"x")
            with self.assertRaises(ValueError):
                file_digest(path, "crc32")

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            file_digest("ghost.bin")


class ParseTest(unittest.TestCase):
    def test_valid_lines(self):
        entries = parse_manifest_text(
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  a.txt\n"
            "# 注释\n"
            "5d41402abc4b2a76b9719d911017c592  b space.txt\n")
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[1].path, "b space.txt")  # 含空格路径

    def test_trailing_whitespace_preserved(self):
        digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        entries = parse_manifest_text(f"{digest}  name\u00a0\n{digest}  name \n")
        self.assertEqual([entry.path for entry in entries], ["name\u00a0", "name "])

    def test_invalid_line_raises(self):
        with self.assertRaises(ValueError):
            parse_manifest_text("not-a-digest  x.txt")

    def test_blank_and_comments_skipped(self):
        self.assertEqual(parse_manifest_text("\n# c\n"), [])


class VerifyTest(unittest.TestCase):
    def test_all_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.txt"
            path.write_bytes(b"abc")
            entry = parse_manifest_text(
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  "
                + str(path))[0]
            report = verify_manifest([entry])
        self.assertTrue(report["ok"])
        self.assertEqual(report["checked"], 1)

    def test_nbsp_filename_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.txt\u00a0"
            path.write_bytes(b"abc")
            line = format_manifest_line(file_digest(path), str(path))
            entry = parse_manifest_text(line)[0]
            self.assertEqual(entry.path, str(path))
            report = verify_manifest([entry])
        self.assertTrue(report["ok"])
        self.assertEqual(report["checked"], 1)

    def test_nbsp_filename_does_not_fall_back(self):
        digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp) / "f.txt"
            nbsp = Path(tmp) / "f.txt\u00a0"
            plain.write_bytes(b"abc")
            nbsp.write_bytes(b"abc")
            entry = parse_manifest_text(format_manifest_line(digest, str(nbsp)))[0]
            nbsp.write_bytes(b"tampered")
            report = verify_manifest([entry])
        self.assertFalse(report["ok"])
        self.assertEqual(report["checked"], 1)
        self.assertEqual(report["failed"][0]["path"], str(nbsp))

    def test_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.txt"
            path.write_bytes(b"tampered")
            entry = parse_manifest_text(
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  "
                + str(path))[0]
            report = verify_manifest([entry])
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["failed"]), 1)
        self.assertEqual(report["failed"][0]["expected"],
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_missing_file(self):
        entry = parse_manifest_text(
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  "
            "ghost.txt")[0]
        report = verify_manifest([entry])
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["missing"]), 1)


class CliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.f1 = self.dir / "a.txt"
        self.f1.write_bytes(b"abc")

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_gen_stdout(self):
        code, out, _ = self.run_cli("gen", str(self.f1))
        self.assertEqual(code, 0)
        self.assertIn("ba7816bf", out)

    def test_gen_json(self):
        code, out, _ = self.run_cli("gen", str(self.f1), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["entries"][0]["digest"],
                         "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_gen_to_file_then_verify_pass(self):
        manifest = self.dir / "checksums.sha256"
        code, _, _ = self.run_cli("gen", str(self.f1), "-o", str(manifest))
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli("verify", str(manifest))
        self.assertEqual(code, 0)
        self.assertIn("[OK]", out)

    def test_verify_detects_tampering(self):
        manifest = self.dir / "c.sha256"
        self.run_cli("gen", str(self.f1), "-o", str(manifest))
        self.f1.write_bytes(b"tampered!")
        code, out, _ = self.run_cli("verify", str(manifest))
        self.assertEqual(code, 1)
        self.assertIn("[!!]", out)

    def test_verify_missing_file(self):
        manifest = self.dir / "c.sha256"
        manifest.write_text("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  ghost.txt\n",
                            encoding="utf-8")
        code, out, _ = self.run_cli("verify", str(manifest))
        self.assertEqual(code, 1)
        self.assertIn("[缺失]", out)

    def test_verify_bad_manifest_line(self):
        bad = self.dir / "bad.sha256"
        bad.write_text("garbage line\n", encoding="utf-8")
        code, _, err = self.run_cli("verify", str(bad))
        self.assertEqual(code, 1)
        self.assertIn("合法清单行", err)

    def test_utf8_output_under_non_utf8_console(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "checksum", "--help"], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0,
                         result.stderr.decode("utf-8", "replace"))
        self.assertIn("零依赖", result.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
