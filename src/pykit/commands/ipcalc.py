"""ipcalc 命令行入口。

::

    ipcalc 192.168.1.0/24
    ipcalc 10.0.0.0/8 --split 12
    ipcalc 10.0.0.0/8 --contains 10.1.2.3
    ipcalc 2001:db8::/32 --json
"""

from __future__ import annotations

import argparse
import json
import sys

from .. import __version__
from .._vendor.cjktable import pad
from ..ipcalc_network import contains, network_info, split_network


def _render_info(info: dict) -> str:
    """信息字典 → 对齐文本行(CJK 标签对齐来自 cjktable)。"""
    labels = (
        ("网络", f"{info['network']}/{info['prefix']}"),
        ("网络地址", info["network"]),
        ("广播地址", info["broadcast"]),
        ("子网掩码", info["netmask"]),
        ("反掩码", info["hostmask"]),
        ("地址族", f"IPv{info['version']}"),
        ("地址总数", f"{info['total_addresses']:,}"),
        ("可用主机", f"{info['usable_hosts']:,}"),
        ("主机范围", f"{info['first_host']} → {info['last_host']}"
         if info["first_host"] else "(无可用主机)"),
        ("私网", "是" if info["is_private"] else "否"),
    )
    lines = [pad(label, 12) + value for label, value in labels]
    return chr(10).join(lines)


def cmd_info(args) -> int:
    try:
        info = network_info(args.cidr)
        subnets = split_network(args.cidr, args.split) if args.split else None
    except (ValueError, TypeError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1

    if args.json:
        payload = {**info}
        if subnets is not None:
            payload["split_prefix"] = args.split
            payload["subnets"] = subnets[:args.limit]
            payload["subnet_count"] = len(subnets)
        if args.contains:
            try:
                payload["contains"] = contains(args.cidr, args.contains)
            except ValueError as exc:
                payload["contains_error"] = str(exc)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print(_render_info(info))
    if args.contains:
        try:
            inside = contains(args.cidr, args.contains)
            print(f"包含 {args.contains}:{'是' if inside else '否'}")
        except ValueError as exc:
            print(f"包含检查:{exc}")
    if subnets is not None:
        shown = subnets[:args.limit]
        print(f"\n◆ 切分为 /{args.split}(共 {len(subnets)} 个,显示前 {len(shown)} 个)")
        for subnet in shown:
            print(f"  {subnet}")
        if len(subnets) > args.limit:
            print(f"  …其余 {len(subnets) - args.limit} 个未显示")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ipcalc",
        description="ipcalc —— 零依赖的子网计算器:网络/广播/掩码/可用主机/切分"
                    "(标准库 ipaddress,支持 IPv4 与 IPv6)",
    )
    parser.add_argument("--version", action="version", version=f"ipcalc {__version__}")
    parser.add_argument("cidr", help="网络 CIDR,如 192.168.1.0/24 或 2001:db8::/32")
    parser.add_argument("--split", type=int, default=None, metavar="前缀",
                        help="切分为指定前缀的子网并列举")
    parser.add_argument("--contains", default=None, metavar="地址",
                        help="判断某地址是否落在网络内")
    parser.add_argument("--limit", type=int, default=32,
                        help="--split 最多列举的子网数(默认 32)")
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
    if args.limit < 1:
        print("错误:--limit 至少为 1", file=sys.stderr)
        return 1
    try:
        return cmd_info(args)
    except KeyboardInterrupt:
        print("\n已取消。")
        return 130
    except BrokenPipeError:
        return 0
    except (ValueError, TypeError, OSError) as exc:
        print(f"错误:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
