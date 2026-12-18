"""CSV → Markdown 管道表格转换(纯函数)。

规则:

- 首行默认为表头(可用 ``has_header=False`` 关闭,此时自动生成列名);
- 单元格内的 ``\\`` 先加倍为 ``\\\\``,``|`` 转义为 ``\\|``,防止破坏 Markdown 表格结构;
- 单元格内的换行转换为 ``<br>``,保持单行表格结构;
- 对齐行由 ``aligns`` 控制(left/center/right),缺省全部左对齐;
- 行内单元格数不齐时,短的补空、长的截断(以表头列数为准)。
"""

from __future__ import annotations

import csv
import io

_ALIGN_VALID = ("left", "center", "right")
_DELIMS = (",", ";", "\t", "|")


def _sniff_delimiter(text: str) -> str:
    try:
        return csv.Sniffer().sniff(text[:4096], delimiters="".join(_DELIMS)).delimiter
    except csv.Error:
        return ","


def _escape_cell(cell: str) -> str:
    return (cell.replace("\\", "\\\\")
            .replace("\r\n", "<br>").replace("\r", "<br>")
            .replace("\n", "<br>").replace("|", "\\|"))


def _align_mark(align: str) -> str:
    if align == "center":
        return ":---:"
    if align == "right":
        return "---:"
    return "---"


def csv_to_markdown(text: str, *, delimiter: str | None = None,
                    has_header: bool | None = None,
                    aligns: list | None = None) -> str:
    """把 CSV 文本渲染为 Markdown 管道表格。

    :param delimiter: 分隔符(缺省自动嗅探,回退逗号)
    :param has_header: 首行是否为表头;None 自动判断
        (首行与次行结构一致且首行不含纯数字时视为表头——简化规则:
        默认按有表头处理,传 False 则自动生成「列1/列2」表头)
    :param aligns: 每列对齐(left / center / right),缺省全部 left
    """
    if not isinstance(text, str):
        raise TypeError(f"text 必须是字符串,得到:{type(text).__name__}")
    text = text.removeprefix("\ufeff")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    delim = delimiter or _sniff_delimiter(text.strip() or ",")
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = [[cell.strip() for cell in row] for row in reader if row]
    if not rows:
        raise ValueError("CSV 内容为空")

    if has_header is False:
        width = len(rows[0])
        header = [f"列{i + 1}" for i in range(width)]
        body = rows
    else:
        header = rows[0]
        body = rows[1:]

    ncols = len(header)
    body = [row[:ncols] + [""] * max(0, ncols - len(row)) for row in body]

    if aligns is None:
        aligns = ["left"] * ncols
    if len(aligns) != ncols:
        raise ValueError(f"aligns 数量({len(aligns)})与列数({ncols})不一致")
    for align in aligns:
        if align not in _ALIGN_VALID:
            raise ValueError(f"对齐只支持 {'/'.join(_ALIGN_VALID)}:{align!r}")

    escaped_header = [_escape_cell(c) for c in header]
    lines = ["| " + " | ".join(escaped_header) + " |",
             "| " + " | ".join(_align_mark(a) for a in aligns) + " |"]
    for row in body:
        escaped = [_escape_cell(c) for c in row]
        lines.append("| " + " | ".join(escaped) + " |")
    return "\n".join(lines)
