"""namecase 命令行入口。

::

    namecase user_profile_id
    namecase userID --style camel
    namecase "数据导入" --json
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..namecase_convert import STYLES, convert, convert_all


def cmd_convert(args) -> int:
    if args.style:
        value = convert(args.name, args.style)
        if args.json:
            print(json.dumps({"name": args.name, args.style: value},
                             ensure_ascii=False, indent=2))
        else:
            print(value)
        return 0

    result = convert_all(args.name)
    if args.json:
        print(json.dumps({"name": args.name, **result},
                         ensure_ascii=False, indent=2))
        return 0
    for style in STYLES:
        print(f"{style:<7} {result[style]}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="namecase",
        description="namecase —— 零依赖的命名风格转换器:"
                    "snake / camel / Pascal / kebab / UPPER_SNAKE 互转",
    )
    parser.add_argument("--version", action="version", version=f"namecase {__version__}")
    parser.add_argument("name", help="任意风格的标识符或短语")
    parser.add_argument("-s", "--style", choices=STYLES, default=None,
                        help="只输出指定风格(缺省输出全部五种)")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser


def _configure_standard_streams() -> None:
    for stream, errors in ((sys.stdin, "strict"), (sys.stdout, "replace"),
                           (sys.stderr, "replace")):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=errors)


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
    except (ValueError, TypeError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
