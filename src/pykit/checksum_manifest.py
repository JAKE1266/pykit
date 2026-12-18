"""校验和清单:生成、解析与校验(标准库 hashlib,分块读取)。

清单文本采用 sha256sum 兼容格式::

    <十六进制摘要>  <文件路径>

(两个空格分隔;路径含空格也不需转义,按最后两个空格切分解析。)
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

SUPPORTED = ("sha256", "sha1", "md5")

_CHUNK = 64 * 1024
_LINE_RE = re.compile(r"^([0-9a-fA-F]{32,128})  (.+)$")


@dataclass(frozen=True)
class ManifestEntry:
    digest: str
    path: str


def file_digest(path, algo: str = "sha256") -> str:
    """计算文件摘要(分块读取,内存占用恒定)。算法不支持时抛 ``ValueError``。"""
    algo = algo.lower()
    if algo not in SUPPORTED:
        raise ValueError(f"不支持的算法 {algo!r},可选:{', '.join(SUPPORTED)}")
    file = Path(path)
    if not file.is_file():
        raise FileNotFoundError(f"文件不存在:{file}")
    digest = hashlib.new(algo)
    with open(file, "rb") as fp:
        for chunk in iter(lambda: fp.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def generate_manifest(paths: list, algo: str = "sha256") -> list:
    """对多个文件生成清单条目 ``[{"path", "digest", "algo"}]``。"""
    if algo not in SUPPORTED:
        raise ValueError(f"不支持的算法 {algo!r},可选:{', '.join(SUPPORTED)}")
    result = []
    for path in paths:
        result.append({"path": str(path), "algo": algo,
                       "digest": file_digest(path, algo)})
    return result


def format_manifest_line(digest: str, path: str) -> str:
    """单行清单文本(sha256sum 兼容:两个空格分隔)。"""
    return f"{digest}  {path}"


def parse_manifest_text(text: str) -> list:
    """解析清单文本,返回 ``[ManifestEntry]``;格式非法的行报 ``ValueError``。"""
    entries: list = []
    for line_no, raw in enumerate(text.replace("\r\n", "\n").split("\n"), start=1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = _LINE_RE.match(raw.lstrip())
        if not match:
            raise ValueError(f"第 {line_no} 行不是合法清单行:{raw!r}")
        entries.append(ManifestEntry(digest=match.group(1).lower(),
                                     path=match.group(2)))
    return entries


def verify_manifest(entries: list) -> dict:
    """逐条校验清单:文件缺失或摘要不符都会记录,返回可 JSON 化的报告。

    ``ok`` 为 True 表示全部通过;``checked`` 为实际校验的条数;
    ``missing`` / ``failed`` 分别为缺失与校验失败条目。
    """
    checked = 0
    missing: list = []
    failed: list = []
    for entry in entries:
        file = Path(entry.path)
        if not file.is_file():
            missing.append({"path": entry.path, "expected": entry.digest})
            continue
        actual = file_digest(file, _algo_from_digest(entry.digest))
        checked += 1
        if actual != entry.digest.lower():
            failed.append({"path": entry.path,
                           "expected": entry.digest.lower(), "actual": actual})
    return {"ok": not (missing or failed), "checked": checked,
            "missing": missing, "failed": failed}


def _algo_from_digest(digest: str) -> str:
    length = len(digest)
    return {32: "md5", 40: "sha1", 64: "sha256"}.get(
        length, "sha256") if length in (32, 40, 64) else "sha256"
