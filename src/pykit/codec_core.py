"""base64 / hex / url 编解码。

解码**宽容**:base64 接受缺 padding 与任意空白;hex 接受空格/
冒号/0x 前缀;url 的 ``+`` 是否还原为空格可切换(表单编码与
纯 percent-encoding 两种语义)。编码输出严格规范。

检测是启发式:按字符集与解码尝试的代价排序,只报候选不作保证。
"""

from __future__ import annotations

import base64
import binascii
import re
from urllib.parse import quote, unquote, unquote_plus

_HEX_CLEAN = re.compile(r"^(0x)?[0-9a-fA-F\s:]+$")
_B64_CLEAN = re.compile(r"^[A-Za-z0-9+/\-_=\s]+$")


def b64_encode(data: bytes, *, urlsafe: bool = False,
               padding: bool = True) -> str:
    """base64 编码;``urlsafe`` 用 ``-_`` 字母表,``padding`` 可去 ``=``。"""
    if urlsafe:
        text = base64.urlsafe_b64encode(data).decode("ascii")
    else:
        text = base64.b64encode(data).decode("ascii")
    return text.rstrip("=") if not padding else text


def b64_decode(text: str, *, urlsafe: bool = False) -> bytes:
    """base64 解码;忽略空白,缺 padding 自动补齐。

    :raises ValueError: 含字母表外字符,或去掉空白后长度非法
    """
    cleaned = "".join(text.split())
    if cleaned and not _B64_CLEAN.match(cleaned):
        raise ValueError("base64 含非法字符(字母表外)")
    if urlsafe:
        cleaned = cleaned.replace("+", "-").replace("/", "_")
    padding = "=" * (-len(cleaned) % 4)
    try:
        if urlsafe:
            return base64.urlsafe_b64decode(cleaned + padding)
        return base64.b64decode(cleaned + padding, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"base64 解码失败:{exc}") from exc


def hex_encode(data: bytes, *, uppercase: bool = False,
               sep: str = "") -> str:
    """hex 编码;``sep`` 可指定字节间分隔符(如空格或冒号)。"""
    text = data.hex()
    if uppercase:
        text = text.upper()
    if sep:
        text = sep.join(text[i:i + 2] for i in range(0, len(text), 2))
    return text


def hex_decode(text: str) -> bytes:
    """hex 解码;忽略空格/冒号与 ``0x`` 前缀,大小写不限。

    :raises ValueError: 含非十六进制字符,或有效长度为奇数
    """
    cleaned = text.strip().lower().replace("0x", "")
    cleaned = "".join(cleaned.split()).replace(":", "")
    if not cleaned:
        return b""
    if not re.fullmatch(r"[0-9a-f]+", cleaned):
        raise ValueError(f"hex 含非法字符:{text!r}")
    if len(cleaned) % 2:
        raise ValueError(f"hex 有效长度为奇数:{text!r}")
    return bytes.fromhex(cleaned)


def url_encode(text: str, *, safe: str = "", plus_space: bool = False) -> str:
    """URL 编码(UTF-8)。

    :param safe: 不转义的额外字符(默认全部转义,含 ``/``)
    :param plus_space: 用 ``+`` 表示空格(表单语义;默认 ``%20``)
    """
    if plus_space:
        return quote(text, safe=safe + " ").replace(" ", "+")
    return quote(text, safe=safe)


def url_decode(text: str, *, plus_space: bool = True) -> str:
    """URL 解码(UTF-8);``plus_space`` 决定 ``+`` 是否还原为空格。

    :raises ValueError: 含不完整的转义序列
    """
    try:
        return unquote_plus(text) if plus_space else unquote(text,
                                                             errors="strict")
    except ValueError as exc:
        raise ValueError(f"url 解码失败:{exc}") from exc


def detect(text: str) -> list:
    """启发式检测编码格式,返回候选列表(按可能性排序)。

    每个候选是 ``{"format": "base64"|"hex"|"url", "decoded": 预览}``;
    只做特征筛选与代价最低的解码尝试,不保证正确。
    """
    candidates = []
    cleaned = "".join(text.split())
    stripped = text.strip()

    if _HEX_CLEAN.match(stripped) and len(cleaned.replace("0x", "")) % 2 == 0:
        try:
            data = hex_decode(stripped)
            candidates.append({"format": "hex",
                               "decoded": _preview(data)})
        except ValueError:
            pass

    if "%" in stripped:
        try:
            candidates.append({"format": "url",
                               "decoded": url_decode(stripped)[:_PREVIEW]})
        except ValueError:
            pass

    if cleaned and _B64_CLEAN.match(cleaned) and len(cleaned) % 4 != 1:
        for urlsafe in (False, True):
            try:
                data = b64_decode(cleaned, urlsafe=urlsafe)
                candidates.append({"format": "base64(urlsafe)" if urlsafe
                                   else "base64",
                                   "decoded": _preview(data)})
                break
            except ValueError:
                continue

    return candidates


_PREVIEW = 80


def _preview(data: bytes) -> str:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return hex_encode(data[:_PREVIEW // 2], sep=" ") + " …(二进制)"
    return text[:_PREVIEW] + ("…" if len(text) > _PREVIEW else "")
