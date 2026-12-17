"""标识符切分与五种命名风格转换(纯函数)。

支持的输入:snake_case / kebab-case / camelCase / PascalCase / UPPER_SNAKE /
空格分隔短语,以及上述风格的混合。

切分规则:

- ``-`` ``_`` 与空白一律视为分隔符;
- 小写/数字后接大写视为驼峰边界(``userProfile`` → user / Profile);
- 连续大写后接「大写+小写」视为缩写词边界(``HTTPServer`` → HTTP / Server);
- 残留的非字母数字字符剔除;切不出任何词则报错。
"""

from __future__ import annotations

import re

STYLES = ("snake", "camel", "pascal", "kebab", "upper")

_BOUNDARY_RE = re.compile(
    r"([a-z0-9])([A-Z])"        # user Profile
    r"|([A-Z])([A-Z][a-z])"     # HTTP Server
)


def split_words(name: str) -> list:
    """把任意风格的标识符切分为小写词列表(保序)。"""
    if not isinstance(name, str):
        raise TypeError(f"name 必须是字符串,得到:{type(name).__name__}")
    text = name.strip()
    if not text:
        raise ValueError("输入为空,无法切分")

    text = re.sub(r"[-_\s]+", " ", text)
    text = _BOUNDARY_RE.sub(
        lambda m: (m.group(1) + " " + m.group(2)) if m.group(1)
        else (m.group(3) + " " + m.group(4)),
        text,
    )
    words = []
    for word in text.split(" "):
        cleaned = re.sub(r"[^a-z0-9]", "", word.lower())
        if cleaned:
            words.append(cleaned)
    if not words:
        raise ValueError(f"无法从输入中提取任何词:{name!r}")
    return words


def _capitalized(word: str) -> str:
    return word[:1].upper() + word[1:]


def to_snake(words: list) -> str:
    return "_".join(words)


def to_camel(words: list) -> str:
    return words[0] + "".join(_capitalized(w) for w in words[1:])


def to_pascal(words: list) -> str:
    return "".join(_capitalized(w) for w in words)


def to_kebab(words: list) -> str:
    return "-".join(words)


def to_upper(words: list) -> str:
    return "_".join(w.upper() for w in words)


_CONVERTERS = {"snake": to_snake, "camel": to_camel, "pascal": to_pascal,
               "kebab": to_kebab, "upper": to_upper}


def convert(name: str, style: str) -> str:
    """把标识符转换为指定风格。``style`` 非法时抛 ``ValueError``。"""
    if style not in _CONVERTERS:
        raise ValueError(f"未知风格 {style!r},可选:{', '.join(STYLES)}")
    return _CONVERTERS[style](split_words(name))


def convert_all(name: str) -> dict:
    """一次得到全部五种风格。"""
    words = split_words(name)
    return {style: converter(words) for style, converter in _CONVERTERS.items()}
