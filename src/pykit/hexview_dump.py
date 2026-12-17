"""十六进制转储渲染(纯函数):bytes → 行结构 → 文本。

行结构::

    {"offset": 起始字节地址(int), "bytes": [字节值], "hex": 十六进制列,
     "ascii": 可打印字符列(其余为 ".")}

- hex 列每 ``width`` 字节为一行,不足的槽位以空白占位保持列对齐,
  每第 8 字节后追加一个空格分组(xxd 风格);
- 偏移列以 8 位十六进制展示(基址可通过 ``offset`` 参数指定);
- ASCII 列:0x20-0x7E 原样显示,其余为 "."。
"""

from __future__ import annotations


def _printable(byte: int) -> str:
    return chr(byte) if 0x20 <= byte <= 0x7E else "."


def _hex_column(chunk: bytes, width: int) -> str:
    """十六进制列:不足的槽位补空白;每 8 字节一组,组间双空格。"""
    parts = [f"{byte:02x}" for byte in chunk] + ["  "] * (width - len(chunk))
    groups = [parts[i:i + 8] for i in range(0, width, 8)]
    return " ".join(" ".join(group) for group in groups)


def dump_rows(data: bytes, width: int = 16, offset: int = 0) -> list:
    """把字节序列切成转储行,返回可 JSON 化的字典列表。"""
    if width < 1 or width > 128:
        raise ValueError(f"width 必须在 1-128 之间:{width}")
    if offset < 0:
        raise ValueError(f"offset 不能为负:{offset}")
    rows = []
    for index in range(0, len(data), width):
        chunk = data[index:index + width]
        rows.append({
            "offset": offset + index,
            "bytes": list(chunk),
            "hex": _hex_column(chunk, width),
            "ascii": "".join(_printable(byte) for byte in chunk),
        })
    return rows


def to_text(rows: list) -> str:
    """行列表 → xxd 风格文本(偏移 8 位十六进制 + hex 列 + |ascii| 列)。"""
    if not rows:
        return "(无数据)"
    lines = []
    for row in rows:
        lines.append(f"{row['offset']:08x}  {row['hex']}  |{row['ascii']}|")
    return "\n".join(lines)
