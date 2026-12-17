"""unitconv 命令行入口。

::

    unitconv 100 m ft          # 100 米 = ? 英尺
    unitconv 37 C F            # 体温换算
    unitconv 1.5 GB MB         # 数据(1024 进位)
    unitconv --list            # 全部类别与单位
"""

from __future__ import annotations

import argparse
import sys

from .. import __version__
from ..unitconv_units import UnitError, categories, convert, units_in


def _fmt(value: float, precision: int) -> str:
    """按有效精度输出,去掉多余的尾零。"""
    text = f"{value:.{precision}g}"
    if text in ("nan", "inf", "-inf"):
        return str(value)
    return text


def cmd_convert(args) -> int:
    try:
        value = float(args.value.replace(",", ""))  # 允许 1,000 写法
        result = convert(value, args.from_unit, args.to_unit)
    except UnitError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"错误:数值无法解析:{args.value!r}", file=sys.stderr)
        return 1
    print(f"{args.value} {args.from_unit} = "
          f"{_fmt(result, args.precision)} {args.to_unit}")
    return 0


def cmd_list(_args) -> int:
    for category in categories():
        print(f"{category}:{'  '.join(units_in(category))}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="unitconv",
        description="unitconv —— 零依赖的单位换算:"
        "长度/质量/温度/数据/面积/体积/速度,温度走开尔文锚定",
    )
    parser.add_argument("--version", action="version",
                        version=f"unitconv {__version__}")
    parser.add_argument("value", nargs="?", metavar="数值",
                        help="要换算的数值(支持 1,000 写法)")
    parser.add_argument("from_unit", nargs="?", metavar="源单位",
                        help="源单位,如 m / C / GB / km/h")
    parser.add_argument("to_unit", nargs="?", metavar="目标单位",
                        help="目标单位")
    parser.add_argument("-p", "--precision", type=int, default=6,
                        metavar="位", help="有效数字位数(默认 6)")
    parser.add_argument("-l", "--list", action="store_true",
                        help="列出全部类别与单位")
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
    try:
        if args.list:
            return cmd_list(args)
        if args.value is None or args.from_unit is None or args.to_unit is None:
            parser.print_usage(sys.stderr)
            print("错误:需要 数值 源单位 目标单位,或 --list", file=sys.stderr)
            return 1
        return cmd_convert(args)
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, TypeError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
