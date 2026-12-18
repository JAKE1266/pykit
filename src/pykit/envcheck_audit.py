"""审计:重复键、空值、命名规范、必填键、与当前环境的比对。

命名规范:推荐 ``大写字母 + 数字 + 下划线`` 且以字母/下划线开头
(``^[A-Z][A-Z0-9_]*$``)——与主流 dotenv 约定一致。

``ok`` 判定只包含硬性问题(重复键 / 命名问题 / 缺失必填键);
空值与「未在当前环境设置」属提示信息,不影响 ``ok``。
"""

from __future__ import annotations

import os
import re

from .envcheck_parse import EnvEntry

_NAME_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def audit(entries: list, *, required: list | None = None,
          compare_environment: bool = False,
          environment: dict | None = None) -> dict:
    """审计条目列表,返回可 JSON 化的报告。

    :param required: 必须存在的键名列表
    :param compare_environment: 是否与进程环境(或传入的 ``environment``)比对
    :param environment: 用于比对的环境字典(缺省取 ``os.environ``)
    """
    duplicates: list = []
    empty_values: list = []
    naming_issues: list = []
    seen: dict = {}

    for entry in entries:
        seen.setdefault(entry.key, []).append(entry.line)
        if entry.value == "":
            empty_values.append({"key": entry.key, "line": entry.line})
        if not _NAME_RE.match(entry.key):
            naming_issues.append({"key": entry.key, "line": entry.line})
    for key, lines in sorted(seen.items()):
        if len(lines) > 1:
            duplicates.append({"key": key, "lines": lines})

    keys = set(seen)
    required = list(required or [])
    missing_required = sorted(k for k in required if k not in keys)

    missing_in_environment: list = []
    if compare_environment:
        env = environment if environment is not None else dict(os.environ)
        missing_in_environment = sorted(k for k in keys if k not in env)

    ok = not (duplicates or naming_issues or missing_required)
    return {
        "keys": len(keys),
        "entries": len(entries),
        "ok": ok,
        "duplicates": duplicates,
        "empty_values": empty_values,
        "naming_issues": naming_issues,
        "missing_required": missing_required,
        "missing_in_environment": missing_in_environment,
    }
