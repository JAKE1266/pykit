"""datecalc 命令行入口。

::

    datecalc add 2026-11-28 30d          # 30 天后
    datecalc add 2026-01-31 1mo          # 月末钳位 → 2026-02-28
    datecalc diff 2026-01-01 2026-11-28  # 相差天数
    datecalc workdays 2026-11-02 2026-11-28
    datecalc weekday 2026-11-28          # 周几
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from ..datecalc_dates import (add, diff_days, is_workday, next_workday, parse_date,
                         parse_duration, weekday_name, workdays_between)


def _out(args, payload: dict, text: str) -> int:
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(text)
    return 0


def cmd_add(args) -> int:
    try:
        base = parse_date(args.date)
        duration = parse_duration(args.duration)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    result = add(base, days=duration["days"], months=duration["months"],
                 years=duration["years"])
    return _out(args, {"base": str(base), "result": str(result)},
                f"{base} + {args.duration.strip()} = {result}({weekday_name(result)})")


def cmd_diff(args) -> int:
    try:
        a = parse_date(args.start)
        b = parse_date(args.end)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    days = diff_days(a, b)
    workdays = workdays_between(a, b)
    return _out(args, {"start": str(a), "end": str(b), "days": days,
                       "workdays": workdays},
                f"{a} → {b}:相差 {days} 天(其中工作日 {workdays} 天)")


def cmd_workdays(args) -> int:
    try:
        a = parse_date(args.start)
        b = parse_date(args.end)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    count = workdays_between(a, b)
    return _out(args, {"start": str(a), "end": str(b), "workdays": count},
                f"{a} → {b}:工作日 {count} 天(含两端,跳过周末)")


def cmd_weekday(args) -> int:
    try:
        day = parse_date(args.date)
    except ValueError as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1
    name = weekday_name(day)
    note = "" if is_workday(day) else "(周末)"
    following = next_workday(day)
    tail = "" if is_workday(day) else f";下一个工作日 {following}"
    return _out(args, {"date": str(day), "weekday": name,
                       "is_workday": is_workday(day)},
                f"{day} 是{name}{note}{tail}")


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="以 JSON 输出")

    parser = argparse.ArgumentParser(
        prog="datecalc",
        description="datecalc —— 零依赖的日期计算:"
        "加减(月末钳位)/差值/工作日/星期,支持 today/明天 等相对词",
    )
    parser.add_argument("--version", action="version",
                        version=f"datecalc {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("add", parents=[common], help="日期加减时长")
    p_add.add_argument("date", metavar="日期", help="如 2026-11-28 或 today")
    p_add.add_argument("duration", metavar="时长",
                       help="如 30d / 2w / 3mo / 1y2mo / -10d")
    p_add.set_defaults(func=cmd_add)

    p_diff = sub.add_parser("diff", parents=[common],
                            help="两日期相差天数与工作日数")
    p_diff.add_argument("start", metavar="起始")
    p_diff.add_argument("end", metavar="结束")
    p_diff.set_defaults(func=cmd_diff)

    p_work = sub.add_parser("workdays", parents=[common],
                            help="区间内工作日天数(含两端)")
    p_work.add_argument("start", metavar="起始")
    p_work.add_argument("end", metavar="结束")
    p_work.set_defaults(func=cmd_workdays)

    p_week = sub.add_parser("weekday", parents=[common], help="某天是周几")
    p_week.add_argument("date", metavar="日期")
    p_week.set_defaults(func=cmd_weekday)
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
