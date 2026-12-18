"""切分、计数、渲染与 CLI 端到端测试(中英混排锚定)。"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import get_type_hints

from pykit.wordfreq_core import frequencies, load_stopwords, tokenize
from pykit.commands.wordfreq import main
from pykit.wordfreq_render import render_table
from pykit._vendor.cjktable import width as display_width


class TokenizeTest(unittest.TestCase):
    def test_public_type_hints_resolve(self):
        for function in (tokenize, frequencies, render_table):
            get_type_hints(function)

    def test_english_words(self):
        self.assertEqual(tokenize("the cat sat"), ["the", "cat", "sat"])

    def test_case_merge_default(self):
        self.assertEqual(tokenize("Hello hello HELLO"), ["hello"] * 3)
        self.assertEqual(tokenize("Hello", lower=False), ["Hello"])

    def test_hyphen_and_apostrophe(self):
        tokens = tokenize("state-of-the-art don't")
        self.assertIn("state-of-the-art", tokens)
        self.assertIn("don't", tokens)

    def test_cjk_singles_and_bigrams(self):
        tokens = tokenize("你好世界")
        self.assertEqual(tokens, ["你", "好", "世", "界", "你好", "好世", "世界"])

    def test_no_bigrams(self):
        tokens = tokenize("你好世界", cjk_bigrams=False)
        self.assertEqual(tokens, ["你", "好", "世", "界"])

    def test_mixed_text_order(self):
        tokens = tokenize("我爱Python")
        # 「我爱」run 先产出单字与双字组合,随后是英文词
        self.assertEqual(tokens, ["我", "爱", "我爱", "python"])

    def test_punctuation_ignored(self):
        self.assertEqual(tokenize("你好,世界!Hello!"),
                         ["你", "好", "你好", "世", "界", "世界", "hello"])

    def test_min_len(self):
        tokens = tokenize("你好世界 a bb", min_len=2)
        self.assertEqual(tokens, ["你好", "好世", "世界", "bb"])

    def test_validation(self):
        with self.assertRaises(TypeError):
            tokenize(123)
        with self.assertRaises(ValueError):
            tokenize("x", min_len=0)


class FrequenciesTest(unittest.TestCase):
    def test_counts_sorted(self):
        counts = frequencies("the cat the mat the")
        self.assertEqual(counts, [("the", 3), ("cat", 1), ("mat", 1)])

    def test_stopwords(self):
        counts = frequencies("the cat the", stop={"the"})
        self.assertEqual(counts, [("cat", 1)])

    def test_tie_sorted_by_token(self):
        counts = frequencies("b a b a")
        self.assertEqual(counts, [("a", 2), ("b", 2)])

    def test_load_stopwords(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stop.txt"
            path.write_text("# 注释\nthe\n\nCAT\n", encoding="utf-8")
            stop = load_stopwords(path)
        self.assertEqual(stop, {"the", "CAT"})

    def test_load_missing(self):
        with self.assertRaises(FileNotFoundError):
            load_stopwords("ghost.txt")


class RenderTest(unittest.TestCase):
    def test_alignment_invariant(self):
        counts = frequencies("apple 香蕉 apple 香蕉 苹果 apple")
        out = render_table(counts)
        lines = out.splitlines()
        # cjktable 对齐不变式:所有数据行的列边界一致(整行显示宽度一致)
        self.assertEqual(len({display_width(l) for l in lines[2:]}), 1)

    def test_top_slicing(self):
        counts = frequencies("a b c a b c a")
        out = render_table(counts, top=2)
        self.assertIn("a", out)
        self.assertEqual(len(out.splitlines()[2:]), 2)

    def test_percentage_uses_full_total(self):
        out = render_table(frequencies("a a b c"), top=2)
        self.assertIn("50.0%", out)
        self.assertNotIn("66.7%", out)

    def test_top_zero_shows_all(self):
        out = render_table(frequencies("a b"), top=0)
        self.assertIn("a", out)
        self.assertIn("b", out)
        self.assertIn("50.0%", out)

    def test_empty_counts(self):
        self.assertIn("词", render_table([]))

    def test_negative_count_rejected(self):
        with self.assertRaises(ValueError):
            render_table([("a", -1)])

    def test_negative_top_rejected(self):
        with self.assertRaises(ValueError):
            render_table([("a", 1)], top=-1)


class CliTest(unittest.TestCase):
    def run_cli(self, *args, stdin=""):
        backup = sys.stdin
        stdout, stderr = io.StringIO(), io.StringIO()
        sys.stdin = io.StringIO(stdin)
        try:
            with contextlib.redirect_stdout(stdout), \
                    contextlib.redirect_stderr(stderr):
                code = main(list(args))
        finally:
            sys.stdin = backup
        return code, stdout.getvalue(), stderr.getvalue()

    def test_stdin_table(self):
        code, out, err = self.run_cli(stdin="你好 世界 你好")
        self.assertEqual(code, 0, err)
        self.assertIn("你好", out)
        self.assertIn("2", out)
        self.assertIn("共 6 个不同的词", out)  # 你/好/世/界 单字 + 你好/世界 双字

    def test_top_option(self):
        code, out, _ = self.run_cli("--top", "2", stdin="a b c a b c a")
        self.assertEqual(code, 0)
        self.assertIn("显示前 2 个", out)

    def test_no_bigrams(self):
        code, out, _ = self.run_cli("--no-bigrams", stdin="你好")
        self.assertEqual(code, 0)
        self.assertNotIn("你好", out.splitlines()[2])  # 无双字组合

    def test_top_zero_shows_all(self):
        code, out, err = self.run_cli("--top", "0", stdin="a b")
        self.assertEqual(code, 0, err)
        self.assertIn("显示前 2 个", out)

    def test_stop_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            stop = Path(tmp) / "stop.txt"
            stop.write_text("the\n", encoding="utf-8")
            code, out, _ = self.run_cli("--stop", str(stop), stdin="the cat the")
        self.assertEqual(code, 0)
        self.assertNotIn("the ", out)

    def test_json_output(self):
        code, out, _ = self.run_cli("--json", stdin="你好 世界")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["count"], 6)  # 4 单字 + 2 双字
        self.assertTrue(all("token" in item for item in data["tokens"]))

    def test_empty_stdin(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("没有内容", err)

    def test_missing_file(self):
        code, _, err = self.run_cli("ghost.md")
        self.assertEqual(code, 1)
        self.assertIn("文件不存在", err)

    def test_min_len_guard(self):
        code, _, err = self.run_cli("--min-len", "0")
        self.assertEqual(code, 1)
        self.assertIn("至少为 1", err)


if __name__ == "__main__":
    unittest.main()
