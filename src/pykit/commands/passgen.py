"""passgen 命令行入口。

::

    passgen                      # 20 位默认强密码
    passgen 32 --count 5         # 5 个 32 位密码
    passgen --phrase 5           # 五词口令短语
    passgen 16 --no-symbols --exclude-ambiguous
"""

from __future__ import annotations

import argparse
import sys

from .. import __version__
from ..passgen_gen import (generate_passphrase, generate_password,
                       password_strength_bits)


def cmd_gen(args) -> int:
    try:
        if args.phrase:
            items = [generate_passphrase(args.phrase, sep=args.sep,
                                         capitalize=args.capitalize)
                     for _ in range(args.count)]
            bits = args.phrase * 8
        else:
            items = [generate_password(args.length, upper=not args.no_upper,
                                       lower=not args.no_lower,
                                       digits=not args.no_digits,
                                       symbols=not args.no_symbols,
                                       exclude_ambiguous=args.exclude_ambiguous)
                     for _ in range(args.count)]
            bits = password_strength_bits(args.length,
                                          upper=not args.no_upper,
                                          lower=not args.no_lower,
                                          digits=not args.no_digits,
                                          symbols=not args.no_symbols,
                                          exclude_ambiguous=args.exclude_ambiguous)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    for item in items:
        print(item)
    print(f"\n熵估算:{bits:.0f} 比特", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="passgen",
        description="passgen —— 零依赖的密码/口令短语生成:"
        "系统熵源,字符类保证,256 词表口令短语,熵估算",
    )
    parser.add_argument("--version", action="version",
                        version=f"passgen {__version__}")
    parser.add_argument("length", nargs="?", type=int, default=20,
                        metavar="长度", help="密码长度(默认 20;给 --phrase 时忽略)")
    parser.add_argument("-c", "--count", type=int, default=1, metavar="N",
                        help="一次生成几条(默认 1)")
    parser.add_argument("--no-upper", action="store_true", help="不含大写字母")
    parser.add_argument("--no-lower", action="store_true", help="不含小写字母")
    parser.add_argument("--no-digits", action="store_true", help="不含数字")
    parser.add_argument("--no-symbols", action="store_true", help="不含符号")
    parser.add_argument("-A", "--exclude-ambiguous", action="store_true",
                        help="排除易混淆字符(0/O/o/1/l/I 等)")
    parser.add_argument("-P", "--phrase", type=int, default=0, metavar="词数",
                        help="改为生成口令短语,指定词数(≥2)")
    parser.add_argument("--sep", default="-", metavar="S",
                        help="口令短语分隔符(默认 -)")
    parser.add_argument("--capitalize", action="store_true",
                        help="口令短语各词首字母大写")
    return parser


def _configure_standard_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.count <= 0:
        print("错误:--count 必须为正整数", file=sys.stderr)
        return 1
    if not args.phrase and args.length <= 0:
        print("错误:长度必须为正整数", file=sys.stderr)
        return 1
    try:
        return cmd_gen(args)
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
