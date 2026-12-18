"""jsonfmt 命令行入口。

::

    jsonfmt data.json                        # 校验 + 美化
    jsonfmt data.json --indent 4 --sort
    jsonfmt data.json --minify               # 压缩单行
    jsonfmt data.json --get a.b[0].name      # 点路径取值
    jsonfmt data.json --check                # 只校验退出码
    cat data.json | jsonfmt -                # stdin
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..jsonfmt_jsonkit import describe, format_json, get_path, load_json


def _read_source(args) -> str:
    if args.file == "-":
        return sys.stdin.read()
    with open(args.file, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def cmd_run(args) -> int:
    try:
        text = _read_source(args)
    except OSError as exc:
        print(f"错误:无法读取文件:{exc}", file=sys.stderr)
        return 1

    obj, error = load_json(text)
    if error is not None:
        print(f"错误:JSON 无效(第 {error['line']} 行第 {error['column']} 列,"
              f"位置 {error['position']}):{error['message']}", file=sys.stderr)
        return 1

    if args.check:
        stats = describe(obj)
        print(f"有效 JSON:类型 {stats['type']},"
              f"{stats['nodes']} 个节点,深度 {stats['depth']}")
        return 0

    if args.get is not None:
        try:
            value = get_path(obj, args.get)
        except (KeyError, TypeError, IndexError, ValueError) as exc:
            print(f"错误:路径取值失败:{exc}", file=sys.stderr)
            return 1
        if isinstance(value, (dict, list)):
            print(format_json(value, indent=args.indent,
                              sort_keys=args.sort_keys,
                              ensure_ascii=args.ascii_out))
        else:
            print(json.dumps(value, ensure_ascii=args.ascii_out))
        return 0

    print(format_json(obj, indent=args.indent, sort_keys=args.sort_keys,
                      ensure_ascii=args.ascii_out))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jsonfmt",
        description="jsonfmt —— 零依赖的 JSON 校验与格式化:"
        "精准报错定位(行/列)、美化/压缩/键排序、点路径取值、结构画像",
    )
    parser.add_argument("--version", action="version",
                        version=f"jsonfmt {__version__}")
    parser.add_argument("file", metavar="文件",
                        help="JSON 文件路径;- 表示读 stdin")
    parser.add_argument("-i", "--indent", type=int, default=2, metavar="N",
                        help="缩进空格数(默认 2;0 为紧凑单行)")
    parser.add_argument("-s", "--sort", dest="sort_keys", action="store_true",
                        help="键按字典序排序")
    parser.add_argument("-m", "--minify", action="store_true",
                        help="压缩为单行(等效 --indent 0)")
    parser.add_argument("--ascii", dest="ascii_out", action="store_true",
                        help="非 ASCII 转义为 \\uXXXX(默认保留原文)")
    parser.add_argument("-g", "--get", default=None, metavar="路径",
                        help="点路径取值,如 a.b[0][\"my key\"]")
    parser.add_argument("-c", "--check", action="store_true",
                        help="只校验并输出结构画像,不输出内容")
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
    if args.indent < 0:
        print("错误:--indent 不能为负", file=sys.stderr)
        return 1
    if args.minify:
        args.indent = 0
    try:
        return cmd_run(args)
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, TypeError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
