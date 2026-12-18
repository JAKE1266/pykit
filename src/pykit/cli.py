"""pykit 命令行入口:分发到各子命令。"""

from __future__ import annotations

import argparse
import importlib
import sys

COMMANDS = {
    "codec": ("pykit.commands.codec", "编解码 base64/hex/url"),
    "unitconv": ("pykit.commands.unitconv", "单位换算"),
    "datecalc": ("pykit.commands.datecalc", "日期计算"),
    "hexview": ("pykit.commands.hexview", "十六进制查看"),
    "wordwrap": ("pykit.commands.wordwrap", "按显示宽度换行"),
    "passgen": ("pykit.commands.passgen", "密码/口令生成"),
    "namecase": ("pykit.commands.namecase", "命名风格转换"),
    "jsonfmt": ("pykit.commands.jsonfmt", "JSON 校验与格式化"),
    "envcheck": ("pykit.commands.envcheck", ".env 校验"),
    "checksum": ("pykit.commands.checksum", "校验和清单生成与校验"),
    "colortool": ("pykit.commands.colortool", "颜色换算与对比度"),
    "ipcalc": ("pykit.commands.ipcalc", "子网计算"),
    "csv2md": ("pykit.commands.csv2md", "CSV → Markdown 表格"),
    "zhnum": ("pykit.commands.zhnum", "中文数字转换"),
    "diff-mini": ("pykit.commands.diff-mini", "文本对比(统一/并排/词级)"),
    "cron-mini": ("pykit.commands.cron-mini", "cron 表达式解析与调度计算"),
    "toml-checker": ("pykit.commands.toml-checker", "TOML 校验与结构摘要"),
    "wordfreq": ("pykit.commands.wordfreq", "中英混排词频统计"),
}

HELP = """pykit — 零依赖 Python 工具箱

用法:
  pykit <子命令> [参数...]
  pykit --list
  pykit <子命令> --help

子命令:
{commands}
"""


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(HELP.format(commands="\n".join(
            f"  {name:<12} {desc}" for name, (_, desc) in COMMANDS.items()
        )))
        return 0
    if argv[0] == "--list":
        for name, (_, desc) in COMMANDS.items():
            print(f"{name}\t{desc}")
        return 0
    if argv[0] in ("--version", "-v"):
        from pykit import __version__
        print(__version__)
        return 0

    name = argv[0]
    if name not in COMMANDS:
        print(f"未知子命令: {name}", file=sys.stderr)
        return 2
    module = importlib.import_module(COMMANDS[name][0])
    return module.main(argv[1:])


if __name__ == "__main__":
    sys.exit(main())
