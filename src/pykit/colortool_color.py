"""颜色数学:解析、hex/rgb/hsl 互转、WCAG 亮度与对比度。

纯函数:rgb 用 0-255 整数三元组,hsl 用 h∈[0,360)、s∈[0,100]、
l∈[0,100]。对比度按 W3C WCAG 2.x 相对亮度公式计算,白对黑恰为
21.0(整数域测试锚定)。解析支持 ``#rgb`` 简写、``#rrggbb``、
``rgb(r,g,b)``、``r,g,b`` 与常用 CSS 命名色;超界/非法输入
抛 :class:`ValueError`。
"""

from __future__ import annotations

import colorsys
import re

# 常用 CSS 命名色子集(覆盖界面文案常见用色)
NAMED_COLORS = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "lime": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
    "cyan": (0, 255, 255), "magenta": (255, 0, 255), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "silver": (192, 192, 192),
    "orange": (255, 165, 0), "green": (0, 128, 0), "navy": (0, 0, 128),
    "purple": (128, 0, 128), "brown": (165, 42, 42), "pink": (255, 192, 203),
    "gold": (255, 215, 0),
}

_HEX6 = re.compile(r"^#?([0-9a-fA-F]{6})$")
_HEX3 = re.compile(r"^#?([0-9a-fA-F]{3})$")
_RGB_FN = re.compile(r"^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$",
                     re.IGNORECASE)
_RGB_CSV = re.compile(r"^(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})$")


def _checked_rgb(r, g, b) -> tuple:
    for value in (r, g, b):
        if not 0 <= value <= 255:
            raise ValueError(f"通道值超出 0-255:{(r, g, b)}")
    return (r, g, b)


def parse_color(text: str) -> tuple:
    """把颜色字符串解析为 ``(r, g, b)`` 整数三元组。

    支持 ``#ff8800``、``#f80`` 简写、``rgb(255,136,0)``、
    ``255,136,0`` 与命名色(如 ``orange``;大小写不敏感)。

    :raises ValueError: 格式不识别或通道超出 0-255
    """
    cleaned = text.strip()
    lowered = cleaned.lower()

    match = _HEX6.match(cleaned) or _HEX6.match(f"#{cleaned.lstrip('#')}")
    if match and len(cleaned.lstrip("#")) == 6:
        digits = match.group(1)
        return _checked_rgb(int(digits[0:2], 16), int(digits[2:4], 16),
                            int(digits[4:6], 16))
    match = _HEX3.match(cleaned) or _HEX3.match(f"#{cleaned.lstrip('#')}")
    if match and len(cleaned.lstrip("#")) == 3:
        digits = match.group(1)
        return _checked_rgb(int(digits[0] * 2, 16), int(digits[1] * 2, 16),
                            int(digits[2] * 2, 16))

    match = _RGB_FN.match(cleaned) or _RGB_CSV.match(cleaned)
    if match:
        return _checked_rgb(int(match.group(1)), int(match.group(2)),
                            int(match.group(3)))

    if lowered in NAMED_COLORS:
        return NAMED_COLORS[lowered]

    raise ValueError(f"无法识别的颜色:{text!r}(示例 #ff8800 / #f80 / "
                     "rgb(255,136,0) / orange)")


def rgb_to_hex(rgb: tuple) -> str:
    """``(r, g, b)`` → ``#rrggbb`` 小写。"""
    r, g, b = _checked_rgb(*rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def rgb_to_hsl(rgb: tuple) -> tuple:
    """``(r, g, b)`` → ``(h 0-360, s 0-100, l 0-100)``。"""
    r, g, b = _checked_rgb(*rgb)
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return (round(h * 360) % 360, round(s * 100), round(l * 100))


def hsl_to_rgb(hsl: tuple) -> tuple:
    """``(h, s, l)`` → ``(r, g, b)``;越界值抛 ``ValueError``。"""
    h, s, l = hsl
    if not 0 <= h < 360:
        raise ValueError(f"色相需在 [0,360):{h}")
    if not 0 <= s <= 100 or not 0 <= l <= 100:
        raise ValueError(f"饱和度/亮度需在 [0,100]:{(s, l)}")
    r, g, b = colorsys.hls_to_rgb(h / 360, l / 100, s / 100)
    return (round(r * 255), round(g * 255), round(b * 255))


def _linear(channel: int) -> float:
    """WCAG 2.x 通道线性化:sRGB → 线性亮度分量。"""
    c = channel / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple) -> float:
    """WCAG 相对亮度(0-1)。"""
    r, g, b = _checked_rgb(*rgb)
    return (0.2126 * _linear(r) + 0.7152 * _linear(g)
            + 0.0722 * _linear(b))


def contrast_ratio(a, b) -> float:
    """两颜色的 WCAG 对比度(≥1;白对黑恰为 21)。"""
    la = relative_luminance(a)
    lb = relative_luminance(b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def best_text_color(background, *, threshold: float = 4.5) -> str:
    """给背景色挑可读的文字色(黑或白,取对比度更高者)。

    :param threshold: 达到该对比度才算"可读"(WCAG AA 正文标准 4.5)
    :raises ValueError: 背景过亮或过暗,黑白都不达标时抛出
    """
    black = contrast_ratio(background, (0, 0, 0))
    white = contrast_ratio(background, (255, 255, 255))
    best = "white" if white >= black else "black"
    if max(black, white) < threshold:
        raise ValueError(f"背景 {rgb_to_hex(background)} 与黑白的对比度"
                         f"均低于 {threshold}(白 {white:.2f} / 黑 {black:.2f})")
    return best


def _shift_lightness(rgb: tuple, delta: float) -> tuple:
    if not -100 <= delta <= 100:
        raise ValueError(f"亮度调整量需在 [-100,100]:{delta}")
    h, s, l = rgb_to_hsl(rgb)
    return hsl_to_rgb((h, s, max(0, min(100, l + delta))))


def lighten(rgb: tuple, amount: float) -> tuple:
    """按 HSL 亮度百分比提亮(0-100),越界钳位到纯白。"""
    return _shift_lightness(rgb, abs(amount))


def darken(rgb: tuple, amount: float) -> tuple:
    """按 HSL 亮度百分比调暗(0-100),越界钳位到纯黑。"""
    return _shift_lightness(rgb, -abs(amount))
