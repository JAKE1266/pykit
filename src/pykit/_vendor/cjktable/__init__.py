"""cjktable —— CJK 感知的终端表格与文本排版微库(wordwrap 内嵌副本)。

让含中文/日文/韩文与 emoji 的文本在等宽终端里真正对齐::

    from wordwrap._vendor.cjktable import table, bars, width, pad, truncate, wrap

    print(table(
        ["商品", "数量", "单价"],
        [["键盘", 99, 514.32], ["显示器", 7, 1299]],
    ))
"""

# 内嵌自 https://github.com/JAKE1266/cjktable v0.2.0;改用相对导入,不占用顶层包名。
from .core import char_width, pad, truncate, width, wrap
from .render import bars, table

__version__ = "0.2.0"

__all__ = [
    "bars",
    "char_width",
    "pad",
    "table",
    "truncate",
    "width",
    "wrap",
    "__version__",
]
