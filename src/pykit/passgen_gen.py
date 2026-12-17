"""密码与口令短语生成。

随机源:默认 ``random.SystemRandom``(操作系统熵源,与 ``secrets`` 同级);
测试可注入种子化的 ``random.Random`` 以获得确定性输出。

字符类保证:每个启用的类别至少出现一次,其余位从全部允许字符均匀
抽取,最后 Fisher-Yates 洗牌——任何一位都不泄序类别信息。
"""

from __future__ import annotations

import math
import random
from itertools import combinations

from .passgen_words import WORDS

LOWER = "abcdefghijklmnopqrstuvwxyz"
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIGITS = "0123456789"
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?/"
# 去掉易混淆字符(0/O/o、1/l/I、|、`、'" 等)后的"无歧义"子集
AMBIGUOUS = set("0Oo1lI|`'\"")

DEFAULT_RNG = random.SystemRandom()


def _character_classes(*, upper: bool, lower: bool, digits: bool,
                       symbols: bool, exclude_ambiguous: bool) -> list[str]:
    classes = []
    for enabled, alphabet in ((upper, UPPER), (lower, LOWER),
                              (digits, DIGITS), (symbols, SYMBOLS)):
        if not enabled:
            continue
        chars = alphabet
        if exclude_ambiguous:
            chars = "".join(c for c in chars if c not in AMBIGUOUS)
            if not chars:
                raise ValueError(f"排除歧义字符后类别为空:{alphabet!r}")
        classes.append(chars)
    return classes


def generate_password(length: int, *, upper: bool = True, lower: bool = True,
                      digits: bool = True, symbols: bool = True,
                      exclude_ambiguous: bool = False,
                      rng=None) -> str:
    """生成 ``length`` 位密码;每个启用的字符类至少出现一次。

    :param rng: 注入随机源(需提供 ``choice`` 与 ``shuffle``);默认系统熵源
    :raises ValueError: 长度小于启用类别数,或未启用任何类别,
        或排除歧义字符后某类别字符集为空
    """
    rand = rng if rng is not None else DEFAULT_RNG
    classes = _character_classes(upper=upper, lower=lower, digits=digits,
                                 symbols=symbols,
                                 exclude_ambiguous=exclude_ambiguous)
    if not classes:
        raise ValueError("至少要启用一个字符类别")
    if length < len(classes):
        raise ValueError(f"长度 {length} 小于启用的类别数 {len(classes)}")

    pool = "".join(classes)
    picks = [rand.choice(chars) for chars in classes]
    picks += [rand.choice(pool) for _ in range(length - len(classes))]
    rand.shuffle(picks)
    return "".join(picks)


def generate_passphrase(num_words: int, *, sep: str = "-",
                        capitalize: bool = False, rng=None) -> str:
    """从内嵌 256 词表生成口令短语(每词恰 8 比特熵)。

    :param num_words: 词数(≥2)
    :raises ValueError: 词数小于 2(单词短语抗猜测能力不足)
    """
    rand = rng if rng is not None else DEFAULT_RNG
    if num_words < 2:
        raise ValueError("口令短语至少 2 个词")
    picked = [rand.choice(WORDS) for _ in range(num_words)]
    if capitalize:
        picked = [w.capitalize() for w in picked]
    return sep.join(picked)


def strength_bits(length: int, pool_size: int) -> float:
    """估算无额外约束的字符池熵:``log2(pool_size) × length`` 比特。

    口令短语熵 = 8 × 词数(词表恰 256 词)。
    """
    if length <= 0 or pool_size <= 1:
        return 0.0
    return math.log2(pool_size) * length


def password_strength_bits(length: int, *, upper: bool = True,
                           lower: bool = True, digits: bool = True,
                           symbols: bool = True,
                           exclude_ambiguous: bool = False) -> float:
    """估算字符类保底密码的候选空间强度(支持集上界)。

    用容斥原理排除缺少任一启用类别的字符串;无效配置返回 0。
    """
    classes = _character_classes(upper=upper, lower=lower, digits=digits,
                                 symbols=symbols,
                                 exclude_ambiguous=exclude_ambiguous)
    if not classes or length < len(classes):
        return 0.0
    sizes = [len(chars) for chars in classes]
    valid = 0
    for count in range(len(sizes) + 1):
        for excluded in combinations(sizes, count):
            valid += (-1) ** count * (sum(sizes) - sum(excluded)) ** length
    return math.log2(valid) if valid > 1 else 0.0


def pool_size(*, upper: bool = True, lower: bool = True, digits: bool = True,
              symbols: bool = True, exclude_ambiguous: bool = False) -> int:
    """与 ``generate_password`` 相同参数下的字符集大小(供熵估算)。"""
    classes = _character_classes(upper=upper, lower=lower, digits=digits,
                                 symbols=symbols,
                                 exclude_ambiguous=exclude_ambiguous)
    return sum(len(chars) for chars in classes)
