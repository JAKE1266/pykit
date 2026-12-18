"""colortool 命令行入口。

::

    colortool convert #ff8800            # hex/rgb/hsl 三种表示
    colortool contrast #ffffff #000000   # WCAG 对比度
    colortool text #ff8800               # 文字用色建议
    colortool lighten #ff8800 20         # 提亮 20%
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..colortool_color import (best_text_color, contrast_ratio, darken, lighten,
                         parse_color, rgb_to_hsl, rgb_to_hex)


def cmd_convert(args) -> int:
    try:
        rgb = parse_color(args.color)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    h, s, l = rgb_to_hsl(rgb)
    payload = {"hex": rgb_to_hex(rgb), "rgb": list(rgb),
               "hsl": [h, s, l]}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
        return 0
    print(f"hex:{payload['hex']}")
    print(f"rgb:rgb({rgb[0]}, {rgb[1]}, {rgb[2]})")
    print(f"hsl:hsl({h}, {s}%, {l}%)")
    return 0


def cmd_contrast(args) -> int:
    try:
        a = parse_color(args.color_a)
        b = parse_color(args.color_b)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    ratio = contrast_ratio(a, b)
    level = ("AAA" if ratio >= 7 else "AA" if ratio >= 4.5
             else "AA Large" if ratio >= 3 else "不合格")
    if args.json:
        print(json.dumps({"ratio": round(ratio, 2), "level": level,
                          "aa": ratio >= 4.5, "aaa": ratio >= 7}))
        return 0
    print(f"{rgb_to_hex(a)} × {rgb_to_hex(b)}:对比度 {ratio:.2f}"
          f"(WCAG {level};AA 正文需 ≥ 4.5)")
    return 0


def cmd_text(args) -> int:
    try:
        background = parse_color(args.background)
        choice = best_text_color(background)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    white = contrast_ratio(background, (255, 255, 255))
    black = contrast_ratio(background, (0, 0, 0))
    if args.json:
        print(json.dumps({"background": rgb_to_hex(background),
                          "text": choice,
                          "white_ratio": round(white, 2),
                          "black_ratio": round(black, 2)}))
        return 0
    print(f"背景 {rgb_to_hex(background)} → 文字用 {choice}"
          f"(白 {white:.2f} / 黑 {black:.2f})")
    return 0


def _cmd_shift(args, direction: str) -> int:
    try:
        rgb = parse_color(args.color)
        func = lighten if direction == "lighten" else darken
        result = func(rgb, args.amount)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    print(rgb_to_hex(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="以 JSON 输出")

    parser = argparse.ArgumentParser(
        prog="colortool",
        description="colortool —— 零依赖的颜色换算与对比度:"
        "hex/rgb/hsl 互转、WCAG 对比度、文字用色建议、明暗调整",
    )
    parser.add_argument("--version", action="version",
                        version=f"colortool {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_conv = sub.add_parser("convert", parents=[common],
                            help="显示颜色的三种表示")
    p_conv.add_argument("color", metavar="颜色")
    p_conv.set_defaults(func=cmd_convert)

    p_ratio = sub.add_parser("contrast", parents=[common],
                             help="两色 WCAG 对比度与等级")
    p_ratio.add_argument("color_a", metavar="颜色A")
    p_ratio.add_argument("color_b", metavar="颜色B")
    p_ratio.set_defaults(func=cmd_contrast)

    p_text = sub.add_parser("text", parents=[common],
                            help="给背景色推荐黑/白文字")
    p_text.add_argument("background", metavar="背景色")
    p_text.set_defaults(func=cmd_text)

    p_light = sub.add_parser("lighten", help="提亮(0-100)")
    p_light.add_argument("color", metavar="颜色")
    p_light.add_argument("amount", type=float, metavar="百分比")
    p_light.set_defaults(func=lambda a: _cmd_shift(a, "lighten"))

    p_dark = sub.add_parser("darken", help="调暗(0-100)")
    p_dark.add_argument("color", metavar="颜色")
    p_dark.add_argument("amount", type=float, metavar="百分比")
    p_dark.set_defaults(func=lambda a: _cmd_shift(a, "darken"))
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
        return args.func(args)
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
