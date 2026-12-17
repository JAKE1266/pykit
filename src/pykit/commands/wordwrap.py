"""wordwrap 命令行入口(排版内核内嵌自同系列微库 cjktable,见 ``_vendor``)。

::

    wordwrap 文章.txt --columns 40
    some_command | wordwrap --columns 30 --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import __version__
from .._vendor.cjktable import wrap


def wrap_text(text: str, columns: int) -> list:
    """按显示宽度把文本换行,返回行列表(薄封装,内核在 cjktable)。"""
    return wrap(text, columns=columns)


def cmd_wrap(args) -> int:
    if args.file:
        file = Path(args.file)
        if not file.is_file():
            raise FileNotFoundError(f"文件不存在:{file}")
        text = file.read_text(encoding="utf-8-sig", errors="replace")
        source = str(file)
    else:
        text = sys.stdin.read()
        source = "(标准输入)"
        if not text.strip():
            print("错误:标准输入没有内容(也可以传文件路径)", file=sys.stderr)
            return 1

    lines = wrap_text(text, columns=args.columns)

    if args.json:
        print(json.dumps({"source": source, "columns": args.columns,
                          "count": len(lines), "lines": lines},
                         ensure_ascii=False, indent=2))
        return 0
    print("\n".join(lines))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wordwrap",
        description="wordwrap —— 零依赖的按显示宽度换行:"
                    "中文按 2 列计、组合字符不拆开(内嵌 cjktable 内核)",
    )
    parser.add_argument("--version", action="version", version=f"wordwrap {__version__}")
    parser.add_argument("file", nargs="?", default=None,
                        help="文本文件(缺省读标准输入)")
    parser.add_argument("-c", "--columns", type=int, default=72,
                        help="每行显示宽度(默认 72)")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser


def _configure_standard_streams() -> None:
    """旧编码控制台(如 cp1252)下保证中文正常输出。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.columns < 1:
        print("错误:--columns 至少为 1", file=sys.stderr)
        return 1
    try:
        return cmd_wrap(args)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, TypeError, FileNotFoundError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
