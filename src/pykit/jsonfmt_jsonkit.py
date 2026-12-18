"""JSON 解析、路径取值与结构画像。

纯函数:解析不修改输入;``format_json`` / ``minify_json`` 返回新
字符串;``get_path`` 只读访问。

解析错误带**行/列定位**(:mod:`json` 的 ``JSONDecodeError`` 自带
lineno/colno,转成对用户友好的结构);路径语法支持点号键、数组
下标与含空格键的引号写法(``a.b[0]["my key"]``)。
"""

from __future__ import annotations

import json
import re

_TOKEN_RE = re.compile(r'\.([^.\[\]]+)|\[(?:"((?:[^"\\]|\\.)*)"|(\d+))\]')


def load_json(text: str) -> tuple:
    """解析 JSON 文本,返回 ``(对象, None)`` 或 ``(None, 错误信息)``。

    错误信息是 ``{"message", "line", "column", "position"}`` 字典,
    行列从 1 起数(与编辑器一致)。
    """
    try:
        return json.loads(text), None
    except json.JSONDecodeError as exc:
        return None, {"message": exc.msg, "line": exc.lineno,
                      "column": exc.colno, "position": exc.pos}


def format_json(obj, *, indent: int = 2, sort_keys: bool = False,
                ensure_ascii: bool = False) -> str:
    """美化输出;``indent`` 至少为 0(0 视为紧凑单行)。"""
    if indent < 0:
        raise ValueError("indent 不能为负")
    if indent == 0:
        return json.dumps(obj, ensure_ascii=ensure_ascii,
                          sort_keys=sort_keys, separators=(",", ":"))
    return json.dumps(obj, ensure_ascii=ensure_ascii, sort_keys=sort_keys,
                      indent=indent)


def minify_json(obj, *, sort_keys: bool = False,
                ensure_ascii: bool = False) -> str:
    """紧凑单行输出(无空白分隔符)。"""
    return json.dumps(obj, ensure_ascii=ensure_ascii, sort_keys=sort_keys,
                      separators=(",", ":"))


def parse_path(path: str) -> list:
    """把点路径解析为键/下标序列。

    语法:``a.b[0].c``、``["my key"]``(引号键,可为空格)、``[2]``
    (数组下标)。顶层键可省略前导点。空路径返回空列表。

    :raises ValueError: 语法不合法(如悬空的 ``[``)
    """
    cleaned = path.strip()
    if not cleaned:
        return []
    if cleaned.startswith("."):
        cleaned = cleaned[1:]
    if not cleaned:
        return []
    # 顶层裸键(a.b 的 a)统一补前导点,便于逐段匹配
    if not cleaned.startswith("["):
        cleaned = "." + cleaned

    tokens: list = []
    position = 0
    while position < len(cleaned):
        match = _TOKEN_RE.match(cleaned, position)
        if match is None:
            raise ValueError(f"路径语法错误:{path!r}(位置 {position} 附近)")
        key, quoted, index = match.groups()
        if match.group(0).startswith("["):
            tokens.append(int(index) if index is not None
                          else json.loads(f'"{quoted}"'))
        else:
            tokens.append(key)
        position = match.end()
    return tokens


def get_path(obj, path: str):
    """按点路径取值,只读。

    :raises KeyError: 中途遇到缺失的字典键
    :raises TypeError: 在标量/列表上按字典键访问
    :raises IndexError: 数组下标越界
    """
    current = obj
    for token in parse_path(path):
        if isinstance(token, int):
            if not isinstance(current, list):
                raise TypeError(f"路径段 {token!r} 需要数组,"
                                f"实际是 {type(current).__name__}")
            current = current[token]
        else:
            if not isinstance(current, dict):
                raise TypeError(f"路径段 {token!r} 需要字典,"
                                f"实际是 {type(current).__name__}")
            if token not in current:
                raise KeyError(token)
            current = current[token]
    return current


def describe(obj) -> dict:
    """结构画像:根类型、节点总数、最大深度、顶层键。"""
    root_type = ({dict: "object", list: "array", str: "string",
                  bool: "boolean", int: "number", float: "number",
                  type(None): "null"}.get(type(obj), "other"))
    nodes = 0
    max_depth = 0

    def walk(value, depth: int) -> None:
        nonlocal nodes, max_depth
        nodes += 1
        max_depth = max(max_depth, depth)
        if isinstance(value, dict):
            for child in value.values():
                walk(child, depth + 1)
        elif isinstance(value, list):
            for child in value:
                walk(child, depth + 1)

    walk(obj, 1)
    return {"type": root_type, "nodes": nodes, "depth": max_depth,
            "top_keys": list(obj) if isinstance(obj, dict) else None}
