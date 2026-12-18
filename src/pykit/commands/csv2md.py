"""csv2md 命令行入口。

::

    csv2md data.csv
    csv2md data.tsv -d ";" --aligns right,left,right
    some_command | csv2md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import __version__
from ..csv2md_convert import csv_to_markdown


def _configure_standard_streams() -> None:
    for stream, errors in ((sys.stdin, "strict"), (sys.stdout, "replace"),
                           (sys.stderr, "replace")):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=errors)


def cmd_convert(args) -> int:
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

    aligns = args.aligns.split(",") if args.aligns else None
    markdown = csv_to_markdown(text, delimiter=args.delimiter,
                               has_header=args.header, aligns=aligns)
    if args.json:
        print(json.dumps({"source": source, "markdown": markdown},
                         ensure_ascii=False, indent=2))
        return 0
    print(markdown)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv2md",
        description="csv2md —— 零依赖的 CSV → Markdown 表格转换器"
                    "(分隔符自动嗅探,管道字符安全转义)",
    )
    parser.add_argument("--version", action="version", version=f"csv2md {__version__}")
    parser.add_argument("file", nargs="?", default=None,
                        help="CSV 文件(缺省读标准输入)")
    parser.add_argument("-d", "--delimiter", default=None,
                        help="分隔符(缺省自动嗅探:逗号/分号/制表符/竖线)")
    parser.add_argument("--aligns", default=None, metavar="left,center,...",
                        help="每列对齐方式,逗号分隔(默认全部 left)")
    parser.add_argument("--no-header", dest="header", action="store_false",
                        default=True, help="首行不是表头(自动生成「列N」)")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return cmd_convert(args)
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
