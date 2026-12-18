""".env 解析:KEY=VALUE、注释、引号值、``export`` 前缀。

规则:

- 空行与 ``#`` 开头的整行注释跳过;
- 可选 ``export `` 前缀;
- 第一个 ``=`` 分隔键值,键两侧空白去除;
- 值若被成对单引号/双引号包裹则去引号(引号内的 ``#`` 不视为注释);
- 未加引号的值中 `` # `` 之后视为行内注释并剔除;
- 键名不在这里强行纠正——命名问题交给审计层报告。
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class EnvEntry:
    """一条键值对(保留原始行号,便于报告定位)。"""

    key: str
    value: str
    line: int
    quoted: bool


def _strip_inline_comment(value: str) -> str:
    if " #" in value:
        return value.split(" #", 1)[0].rstrip()
    return value


def _parse_quoted_value(value: str, line_no: int) -> str:
    quote = value[0]
    escaped = False
    for index in range(1, len(value)):
        char = value[index]
        if char == quote and not escaped:
            remainder = value[index + 1:].strip()
            if remainder and not remainder.startswith("#"):
                raise ValueError(f"第 {line_no} 行引号值后存在多余内容")
            return value[1:index]
        escaped = not escaped if char == "\\" else False
    raise ValueError(f"第 {line_no} 行引号值未闭合")


def parse_env(text: str) -> list:
    """把 .env 文本解析为 :class:`EnvEntry` 列表(保持出现顺序)。"""
    if not isinstance(text, str):
        raise TypeError(f"text 必须是字符串,得到:{type(text).__name__}")
    entries: list = []
    for line_no, raw in enumerate(text.replace("\r\n", "\n").split("\n"), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            raise ValueError(f"第 {line_no} 行不是 KEY=VALUE 格式:{raw!r}")
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            raise ValueError(f"第 {line_no} 行缺少键名:{raw!r}")
        value = value.strip()
        if value.startswith(("'", '"')):
            value = _parse_quoted_value(value, line_no)
            quoted = True
        else:
            value = _strip_inline_comment(value).strip()
            quoted = False
        entries.append(EnvEntry(key=key, value=value, line=line_no, quoted=quoted))
    return entries


def read_env_file(path) -> list:
    """读取 .env 文件并解析(UTF-8,兼容 BOM)。"""
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"文件不存在:{file}")
    return parse_env(file.read_text(encoding="utf-8-sig"))
