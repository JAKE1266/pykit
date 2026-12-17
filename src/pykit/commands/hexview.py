"""hexview 命令行入口。

::

    hexview file.bin                       # 整个文件
    hexview file.bin --offset 16 --limit 64
    some_command | hexview --width 8
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..hexview_dump import dump_rows, to_text


def _configure_standard_streams() -> None:
    for stream, errors in ((sys.stdin, "strict"), (sys.stdout, "replace"),
                           (sys.stderr, "replace")):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=errors)


def cmd_dump(args) -> int:
    if args.file:
        from pathlib import Path

        file = Path(args.file)
        if not file.is_file():
            raise FileNotFoundError(f"文件不存在:{file}")
        data = file.read_bytes()
        source = str(file)
    else:
        data = sys.stdin.buffer.read()
        source = "(标准输入)"

    total = len(data)
    if args.offset > total:
        print(f"(偏移 {args.offset} 超出范围,文件共 {total} 字节,无数据显示)")
        return 0
    data = data[args.offset:]
    if args.limit is not None:
        data = data[:args.limit]

    rows = dump_rows(data, width=args.width, offset=args.offset)

    if args.json:
        print(json.dumps({
            "source": source,
            "total": total,
            "offset": args.offset,
            "shown": len(data),
            "width": args.width,
            "rows": rows,
        }, ensure_ascii=False, indent=2))
        return 0

    print(f"偏移 0x{args.offset:08x} · 显示 {len(data)} / 共 {total} 字节 · "
          f"每行 {args.width} 字节")
    print(to_text(rows))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hexview",
        description="hexview —— 零依赖的十六进制查看器:偏移 + 十六进制 + ASCII(xxd 风格)",
    )
    parser.add_argument("--version", action="version", version=f"hexview {__version__}")
    parser.add_argument("file", nargs="?", default=None,
                        help="目标文件(缺省读标准输入)")
    parser.add_argument("-s", "--offset", type=int, default=0,
                        help="起始字节偏移(默认 0)")
    parser.add_argument("-n", "--limit", type=int, default=None,
                        help="最多显示的字节数(默认全部)")
    parser.add_argument("-w", "--width", type=int, default=16,
                        help="每行字节数(默认 16,1-128)")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.offset < 0:
        print("错误:--offset 不能为负", file=sys.stderr)
        return 1
    if args.limit is not None and args.limit < 0:
        print("错误:--limit 不能为负", file=sys.stderr)
        return 1
    try:
        return cmd_dump(args)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
