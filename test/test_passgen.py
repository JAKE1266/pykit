"""密码/口令短语生成核心与 CLI 测试(注入种子化随机源,输出确定)。"""

import contextlib
import io
import math
import os
import random
import re
import subprocess
import sys
import unittest

from pykit.passgen_gen import (DIGITS, LOWER, SYMBOLS, UPPER,
                              generate_passphrase, generate_password,
                              password_strength_bits, pool_size,
                              strength_bits)
from pykit.passgen_words import WORDS
from pykit.commands.passgen import main


def seeded():
    return random.Random(20261128)


class WordListTest(unittest.TestCase):
    def test_exactly_256_unique_lowercase(self):
        self.assertEqual(len(WORDS), 256)
        self.assertEqual(len(set(WORDS)), 256)
        for word in WORDS:
            self.assertTrue(re.fullmatch(r"[a-z]{3,8}", word), word)


class PasswordTest(unittest.TestCase):
    def test_deterministic_with_seed(self):
        a = generate_password(20, rng=seeded())
        b = generate_password(20, rng=seeded())
        self.assertEqual(a, b)
        self.assertEqual(len(a), 20)

    def test_all_classes_present(self):
        pw = generate_password(64, rng=seeded())
        self.assertTrue(any(c in LOWER for c in pw))
        self.assertTrue(any(c in UPPER for c in pw))
        self.assertTrue(any(c in DIGITS for c in pw))
        self.assertTrue(any(c in SYMBOLS for c in pw))

    def test_minimum_length_equals_class_count(self):
        pw = generate_password(4, rng=seeded())
        self.assertEqual(len(pw), 4)
        self.assertTrue(any(c in LOWER for c in pw))
        self.assertTrue(any(c in UPPER for c in pw))
        self.assertTrue(any(c in DIGITS for c in pw))
        self.assertTrue(any(c in SYMBOLS for c in pw))

    def test_too_short_raises(self):
        with self.assertRaises(ValueError):
            generate_password(3)  # 四个类别全启用

    def test_no_symbols_only_letters_digits(self):
        pw = generate_password(40, symbols=False, rng=seeded())
        self.assertFalse(any(c in SYMBOLS for c in pw))
        self.assertTrue(any(c in DIGITS for c in pw))

    def test_all_disabled_raises(self):
        with self.assertRaises(ValueError):
            generate_password(10, upper=False, lower=False,
                              digits=False, symbols=False)

    def test_exclude_ambiguous(self):
        ambiguous = set("0Oo1lI")
        for _ in range(20):
            pw = generate_password(30, exclude_ambiguous=True, rng=seeded())
            self.assertFalse(any(c in ambiguous for c in pw))
            self.assertEqual(len(pw), 30)

    def test_pool_and_strength(self):
        self.assertEqual(pool_size(), len(LOWER) + len(UPPER) +
                         len(DIGITS) + len(SYMBOLS))
        # 大写去 O/I、小写去 o/l、数字去 0/1;符号集本身无歧义字符
        self.assertEqual(pool_size(exclude_ambiguous=True),
                         len(UPPER) - 2 + len(LOWER) - 2 + len(DIGITS) - 2
                         + len(SYMBOLS))
        self.assertAlmostEqual(strength_bits(20, 88), math.log2(88) * 20)

    def test_constrained_strength_uses_all_valid_strings(self):
        self.assertAlmostEqual(password_strength_bits(4),
                               math.log2(3_893_760))
        self.assertLess(password_strength_bits(4),
                        strength_bits(4, pool_size()))

    def test_constrained_strength_single_class_matches_unconstrained(self):
        bits = password_strength_bits(12, upper=False, digits=False,
                                      symbols=False)
        self.assertAlmostEqual(bits, math.log2(26) * 12)

    def test_constrained_strength_invalid_config_is_zero(self):
        self.assertEqual(password_strength_bits(3), 0.0)
        self.assertEqual(password_strength_bits(8, upper=False, lower=False,
                                                digits=False, symbols=False),
                         0.0)


class PassphraseTest(unittest.TestCase):
    def test_deterministic_and_word_count(self):
        a = generate_passphrase(5, rng=seeded())
        b = generate_passphrase(5, rng=seeded())
        self.assertEqual(a, b)
        self.assertEqual(len(a.split("-")), 5)
        self.assertTrue(all(w in WORDS for w in a.split("-")))

    def test_entropy_is_eight_bits_per_word(self):
        # 词表恰 256 → 每词 8 比特,五词 40 比特
        self.assertAlmostEqual(strength_bits(5, 256), 40.0)

    def test_custom_separator_and_capitalize(self):
        phrase = generate_passphrase(3, sep="_", capitalize=True, rng=seeded())
        self.assertEqual(phrase.count("_"), 2)
        self.assertTrue(all(w[0].isupper() for w in phrase.split("_")))

    def test_single_word_raises(self):
        with self.assertRaises(ValueError):
            generate_passphrase(1)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_default_output(self):
        code, out, err = self.run_cli()
        self.assertEqual(code, 0, err)
        line = out.strip().splitlines()[0]
        self.assertEqual(len(line), 20)
        self.assertIn("比特", err)

    def test_count_flag(self):
        code, out, _ = self.run_cli("16", "--count", "5")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 5)
        for line in out.strip().splitlines():
            self.assertEqual(len(line), 16)

    def test_no_symbols_output(self):
        code, out, _ = self.run_cli("24", "--no-symbols")
        self.assertEqual(code, 0)
        line = out.strip().splitlines()[0]
        self.assertFalse(any(c in SYMBOLS for c in line))

    def test_exclude_ambiguous_flag(self):
        code, out, _ = self.run_cli("30", "-A")
        self.assertEqual(code, 0)
        line = out.strip().splitlines()[0]
        self.assertFalse(any(c in "0Oo1lI" for c in line))

    def test_phrase_output(self):
        code, out, _ = self.run_cli("--phrase", "4")
        self.assertEqual(code, 0)
        line = out.strip().splitlines()[0]
        self.assertEqual(len(line.split("-")), 4)

    def test_phrase_single_word_rejected(self):
        code, _, err = self.run_cli("--phrase", "1")
        self.assertEqual(code, 1)
        self.assertIn("至少 2 个词", err)

    def test_nonpositive_count_rejected_in_both_modes(self):
        for prefix in ((), ("--phrase", "5")):
            for count in ("0", "-1"):
                with self.subTest(prefix=prefix, count=count):
                    code, out, err = self.run_cli(*prefix, "--count", count)
                    self.assertEqual(code, 1)
                    self.assertEqual(out, "")
                    self.assertIn("--count 必须为正整数", err)

    def test_cli_reports_constrained_entropy(self):
        code, _, err = self.run_cli("4")
        self.assertEqual(code, 0, err)
        self.assertIn("熵估算:22 比特", err)

    def test_help_under_cp1252_strict(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252:strict"
        env["PYTHONUTF8"] = "0"
        result = subprocess.run(
            [sys.executable, "-m", "pykit", "passgen", "--help"],
            env=env, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("密码/口令短语生成", result.stdout)

    def test_bad_length_rejected(self):
        code, _, err = self.run_cli("0")
        self.assertEqual(code, 1)
        self.assertIn("长度必须为正", err)

    def test_too_short_for_classes_rejected(self):
        code, _, err = self.run_cli("2")
        self.assertEqual(code, 1)
        self.assertIn("小于启用的类别数", err)


if __name__ == "__main__":
    unittest.main()
