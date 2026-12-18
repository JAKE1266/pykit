"""jakewordfreq 命令行入口。

::

    jakewordfreq article.md --top 10
    cat chat.log | jakewordfreq --no-bigrams --min-len 2
    jakewordfreq text.txt --stop stopwords.txt --json
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..wordfreq_counts import frequencies, load_stopwords
from ..wordfreq_render import render_table


def _configure_standard_streams() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def cmd_count(args) -> int:
    if args.file:
        from pathlib import Path

        file = Path(args.file)
        if not file.is_file():
            raise FileNotFoundError(f"文件不存在:{file}")
        text = file.read_text(encoding="utf-8-sig", errors="replace")
    else:
        text = sys.stdin.read()
        if not text.strip():
            print("错误:标准输入没有内容(也可以传文件路径)", file=sys.stderr)
            return 1

    stop = load_stopwords(args.stop) if args.stop else None
    counts = frequencies(text, cjk_bigrams=not args.no_bigrams,
                         min_len=args.min_len, lower=not args.case, stop=stop)

    if args.json:
        print(json.dumps({
            "count": len(counts),
            "tokens": [{"token": token, "count": count} for token, count in counts],
        }, ensure_ascii=False, indent=2))
        return 0

    if not counts:
        print("(没有统计到任何词)")
        return 0
    print(render_table(counts, top=args.top))
    shown = min(args.top, len(counts)) if args.top else len(counts)
    print(f"\n共 {len(counts)} 个不同的词(显示前 {shown} 个)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jakewordfreq",
        description="jakewordfreq —— 零依赖的中英混排词频统计:"
                    "英文按词、中文单字+双字组合,表格输出可与 termplot 联动",
    )
    parser.add_argument("--version", action="version", version=f"jakewordfreq {__version__}")
    parser.add_argument("file", nargs="?", default=None,
                        help="文本文件(缺省读标准输入)")
    parser.add_argument("--top", type=int, default=20, metavar="N",
                        help="只显示前 N 个词(默认 20)")
    parser.add_argument("--min-len", type=int, default=1, metavar="N",
                        help="token 最短长度(默认 1;中文单字计 1)")
    parser.add_argument("--no-bigrams", action="store_true",
                        help="不生成中文双字组合(只统计单字)")
    parser.add_argument("--stop", default=None, metavar="文件",
                        help="停用词文件(每行一个,# 为注释)")
    parser.add_argument("--case", action="store_true",
                        help="保留英文大小写(默认合并计数)")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    return parser


def main(argv=None) -> int:
    _configure_standard_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.top < 0:
        print("错误:--top 不能为负", file=sys.stderr)
        return 1
    if args.min_len < 1:
        print("错误:--min-len 至少为 1", file=sys.stderr)
        return 1
    try:
        return cmd_count(args)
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
