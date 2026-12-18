"""词频表格渲染(对齐借助同系列微库 cjktable)。"""

from __future__ import annotations

from typing import Optional

from ._vendor.cjktable import table as cjk_table

_BAR_WIDTH = 20


def render_table(counts: list, top: Optional[int] = None) -> str:
    """词频列表 → 对齐表格(词 / 次数 / 占比 / 分布条形)。"""
    if top is not None and top < 0:
        raise ValueError("top 不能为负")
    if any(count < 0 for _, count in counts):
        raise ValueError("count 不能为负")
    total = sum(count for _, count in counts) or 1
    if top is not None and top > 0:
        counts = counts[:top]
    largest = max((count for _, count in counts), default=0) or 1
    rows = []
    for token, count in counts:
        blocks = max(1, round(count / largest * _BAR_WIDTH)) if count else 0
        rows.append([token, count, f"{count / total * 100:.1f}%", "█" * blocks])
    return cjk_table(["词", "次数", "占比", "分布"], rows,
                     aligns=["left", "right", "right", "left"], max_col_width=30)
