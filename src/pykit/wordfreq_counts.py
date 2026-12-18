"""中英混排切分与词频计数。

切分规则(有意从简、可测试):

- 英文/数字:连续 ``[A-Za-z0-9]`` 为一词(允许内部撇号或连字符连接);
- 中文(CJK 统一表意文字):按单字切分,并额外产生相邻两字组成的
  「双字组合」(可选,捕捉常见汉语词);
- 其余字符(标点、空白)忽略。

默认把英文转小写计数(``lower=False`` 可保留原样);停用词以集合传入。
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Optional

_TOKEN_RE = re.compile(r"([A-Za-z0-9]+(?:['\-][A-Za-z]+)*)|([\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+)")


def tokenize(text: str, *, cjk_bigrams: bool = True, min_len: int = 1,
             lower: bool = True) -> list:
    """把文本切分为 token 序列(保序)。

    :param cjk_bigrams: 中文相邻两字额外组成双字组合
    :param min_len: token 最短长度(按字符数;中文单字为 1)
    :param lower: 英文转小写计数
    """
    if not isinstance(text, str):
        raise TypeError(f"text 必须是字符串,得到:{type(text).__name__}")
    if min_len < 1:
        raise ValueError(f"min_len 至少为 1:{min_len}")

    tokens: list = []
    for english, cjk_run in _TOKEN_RE.findall(text):
        if english:
            word = english.lower() if lower else english
            tokens.append(word)
            continue
        run = list(cjk_run)
        tokens.extend(run)
        if cjk_bigrams:
            tokens.extend(a + b for a, b in zip(run, run[1:]))
    if min_len > 1:
        tokens = [t for t in tokens if len(t) >= min_len]
    return tokens


def frequencies(text: str, *, cjk_bigrams: bool = True, min_len: int = 1,
                lower: bool = True, stop: Optional[set] = None) -> list:
    """词频列表 ``[(token, count), ...]``,按次数降序、同次数字典序。"""
    tokens = tokenize(text, cjk_bigrams=cjk_bigrams, min_len=min_len, lower=lower)
    if stop:
        stop_lower = {s.lower() for s in stop}
        tokens = [t for t in tokens if t.lower() not in stop_lower]
    counter = Counter(tokens)
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def load_stopwords(path) -> set:
    """从文本文件读取停用词(每行一个,``#`` 开头为注释)。"""
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"停用词文件不存在:{file}")
    stop = set()
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        word = line.strip()
        if word and not word.startswith("#"):
            stop.add(word)
    return stop
