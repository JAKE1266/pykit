"""envcheck 命令行入口。

::

    envcheck .env                          # 完整审计
    envcheck .env --require DB_HOST API_KEY
    envcheck .env --compare                # 与当前进程环境比对
    envcheck .env --json
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..envcheck_audit import audit
from ..envcheck_parse import read_env_file


def _render(report: dict) -> str:
    lines = []
    if report["ok"]:
        lines.append(f"[OK] 审计通过:{report['keys']} 个键 / {report['entries']} 行,无硬性问题")
    else:
        lines.append("[!!] 审计发现问题:")
    if report["duplicates"]:
        lines.append("  重复键:")
        for item in report["duplicates"]:
            lines.append(f"    {item['key']}  出现在行 {', '.join(map(str, item['lines']))}")
    if report["naming_issues"]:
        lines.append("  命名不规范(建议大写字母+数字+下划线):")
        for item in report["naming_issues"]:
            lines.append(f"    {item['key']}(行 {item['line']})")
    if report["missing_required"]:
        lines.append("  缺少必填键:" + ", ".join(report["missing_required"]))
    if report["empty_values"]:
        keys = ", ".join(item["key"] for item in report["empty_values"])
        lines.append(f"  空值键(提示):{keys}")
    if report["missing_in_environment"]:
        keys = ", ".join(report["missing_in_environment"])
        lines.append(f"  未在当前环境中设置(提示):{keys}")
    return "\n".join(lines)


def cmd_check(args) -> int:
    entries = read_env_file(args.file)
    report = audit(entries, required=args.require,
                   compare_environment=args.compare)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1
    print(_render(report))
    return 0 if report["ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="envcheck",
        description="envcheck —— 零依赖的 .env 环境变量文件校验:"
                    "重复键 / 空值 / 命名规范 / 必填键 / 与当前环境比对",
    )
    parser.add_argument("--version", action="version", version=f"envcheck {__version__}")
    parser.add_argument("file", help=".env 文件路径")
    parser.add_argument("--require", action="append", default=None, metavar="键名",
                        help="必须存在的键(可重复)")
    parser.add_argument("--compare", action="store_true",
                        help="与当前进程环境变量比对(报告未设置的键)")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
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
    try:
        return cmd_check(args)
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
