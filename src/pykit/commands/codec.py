"""codec 命令行入口。

::

    codec b64 encode "hello"          # aGVsbG8=
    codec b64 decode aGVsbG8=
    codec hex encode "hello" --sep " "
    codec hex decode "48 65 6c 6c 6f"
    codec url encode "中文 参数"
    codec url decode "%E4%B8%AD%E6%96%87+%E5%8F%82%E6%95%B0"
    codec detect aGVsbG8=
    echo hello | codec b64 encode -
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..codec_core import (b64_decode, b64_encode, detect, hex_decode,
                         hex_encode, url_decode, url_encode)

FORMATS = ("b64", "hex", "url")


def _read_input(args) -> str:
    if args.text == "-":
        return sys.stdin.read()
    return args.text


def _decoded_to_text(data: bytes, raw: bool) -> str:
    if raw:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        return ""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"解码结果不是合法 UTF-8 文本"
                         f"(用 --raw 输出二进制):{exc}") from exc


def cmd_run(args) -> int:
    try:
        if args.mode == "b64":
            if args.action == "encode":
                text = b64_encode(_read_input(args).encode("utf-8"),
                                  urlsafe=args.urlsafe)
            else:
                text = _decoded_to_text(
                    b64_decode(_read_input(args), urlsafe=args.urlsafe),
                    args.raw)
        elif args.mode == "hex":
            if args.action == "encode":
                text = hex_encode(_read_input(args).encode("utf-8"),
                                  uppercase=args.uppercase, sep=args.sep)
            else:
                text = _decoded_to_text(hex_decode(_read_input(args)),
                                        args.raw)
        else:  # url
            if args.action == "encode":
                text = url_encode(_read_input(args),
                                  safe=args.safe,
                                  plus_space=bool(args.plus_space))
            else:
                # 解码的 +→空格是表单语义,默认开启(--no-plus-space 关闭)
                text = url_decode(_read_input(args),
                                  plus_space=True if args.plus_space is None
                                  else args.plus_space)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    if text:
        print(text)
    return 0


def cmd_detect(args) -> int:
    text = _read_input(args)
    candidates = detect(text)
    if args.json:
        print(json.dumps(candidates, ensure_ascii=False, indent=2))
        return 0
    if not candidates:
        print("无法识别编码格式(候选为空)。")
        return 1
    for candidate in candidates:
        print(f"[{candidate['format']}] {candidate['decoded']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codec",
        description="codec —— 零依赖的编解码工具:"
        "base64 / hex / url 编码与解码,宽容输入,格式自动检测",
    )
    parser.add_argument("--version", action="version",
                        version=f"codec {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for mode in FORMATS:
        p = sub.add_parser(mode, help=f"{mode} 编码/解码")
        p.add_argument("action", choices=["encode", "decode"])
        p.add_argument("text", nargs="?", default=None, metavar="文本",
                       help="要处理的内容;- 表示读 stdin")
        if mode == "b64":
            p.add_argument("-u", "--urlsafe", action="store_true",
                           help="使用 URL 安全字母表(-_)")
        elif mode == "hex":
            p.add_argument("-U", "--uppercase", action="store_true",
                           help="输出大写 hex")
            p.add_argument("--sep", default="", metavar="S",
                           help="字节间分隔符(如空格或冒号)")
        else:
            p.add_argument("--safe", default="", metavar="字符",
                           help="编码时不转义的额外字符")
            p.add_argument("--plus-space", action="store_true",
                           dest="plus_space", default=None,
                           help="编码时空格用 +;解码时 + 还原为空格(默认开)")
            p.add_argument("--no-plus-space", dest="plus_space",
                           action="store_false",
                           help="解码时保留 + 原样")
        p.add_argument("--raw", action="store_true",
                       help="解码结果按二进制直接输出")
        p.set_defaults(func=cmd_run, mode=mode)

    p_detect = sub.add_parser("detect", help="检测输入的编码格式")
    p_detect.add_argument("text", nargs="?", default=None, metavar="文本")
    p_detect.add_argument("--json", action="store_true", help="以 JSON 输出")
    p_detect.set_defaults(func=cmd_detect)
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
    if getattr(args, "text", None) is None and args.cmd != "detect":
        args.text = "-"
    if args.cmd == "detect" and args.text is None:
        args.text = "-"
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
