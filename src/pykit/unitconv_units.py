"""单位换算:七类单位表 + 温度仿射变换。

多数类别是线性单位:每个单位存"到基准单位的倍率",
换算即 ``value × from倍率 ÷ to倍率``。温度是仿射量,单独走
开尔文中转的加减乘除,0°C = 32°F = 273.15 K 锚定。

数据单位 KB/MB/GB 按二进制(1024 进位)解释——与操作系统
和内存语义一致;十进制(1000 进位)请自行换算后说明。

纯函数:不修改任何输入,只做数值运算。
"""

from __future__ import annotations

# 类别 → (单位 → 到基准单位的倍率)
_FACTORS = {
    "长度": {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
             "in": 0.0254, "ft": 0.3048, "yd": 0.9144,
             "mi": 1609.344, "nmi": 1852.0},
    "质量": {"mg": 1e-6, "g": 0.001, "kg": 1.0, "t": 1000.0,
             "oz": 0.028349523125, "lb": 0.45359237},
    "数据": {"B": 1.0, "KB": 1024.0, "MB": 1024.0 ** 2,
             "GB": 1024.0 ** 3, "TB": 1024.0 ** 4},
    "面积": {"m2": 1.0, "km2": 1e6, "ha": 1e4,
             "ft2": 0.09290304, "acre": 4046.8564224},
    "体积": {"ml": 0.001, "l": 1.0, "m3": 1000.0,
             "gal": 3.785411784, "qt": 0.946352946,
             "pt": 0.473176473, "cup": 0.2365882365,
             "floz": 0.0295735295625},
    "速度": {"m/s": 1.0, "km/h": 1.0 / 3.6, "mph": 0.44704,
             "knot": 1852.0 / 3600.0},
}

# 温度单位单独处理(仿射变换)
_TEMPERATURE = ("C", "F", "K")

# 大小写归一化映射(数据单位与温度单位大小写均可输入)
_CANONICAL = {
    "b": "B", "kb": "KB", "mb": "MB", "gb": "GB", "tb": "TB",
    "c": "C", "f": "F", "k": "K",
}

_KELVIN_OFFSET = 273.15


class UnitError(ValueError):
    """单位不存在或两类单位不能互转。"""


def _normalize(unit: str) -> str:
    """单位名归一化:去空白后统一小写,数据/温度单位映射回规范写法。"""
    lowered = unit.strip().lower()
    return _CANONICAL.get(lowered, lowered)


def _find_category(unit: str) -> str | None:
    for name, table in _FACTORS.items():
        if unit in table:
            return name
    if unit in _TEMPERATURE:
        return "温度"
    return None


def categories() -> list:
    """返回全部类别名(含温度)。"""
    return list(_FACTORS) + ["温度"]


def units_in(category: str) -> list:
    """返回某类别的全部单位名(温度按 C/F/K 排序)。"""
    if category == "温度":
        return sorted(_TEMPERATURE)
    if category not in _FACTORS:
        raise UnitError(f"未知类别:{category}")
    return list(_FACTORS[category])


def _to_kelvin(value: float, unit: str) -> float:
    if unit == "K":
        return value
    if unit == "C":
        return value + _KELVIN_OFFSET
    # F
    return (value - 32.0) * 5.0 / 9.0 + _KELVIN_OFFSET


def _from_kelvin(kelvin: float, unit: str) -> float:
    if unit == "K":
        return kelvin
    if unit == "C":
        return kelvin - _KELVIN_OFFSET
    # F
    return (kelvin - _KELVIN_OFFSET) * 9.0 / 5.0 + 32.0


def convert(value: float, from_unit: str, to_unit: str) -> float:
    """把 ``value`` 从 ``from_unit`` 换算到 ``to_unit``。

    :raises UnitError: 单位不存在,或两个单位不属于同一类别
    """
    src = _normalize(from_unit)
    dst = _normalize(to_unit)

    src_category = _find_category(src)
    if src_category is None:
        raise UnitError(f"未知单位:{from_unit!r}(--list 查看全部单位)")
    if src_category != _find_category(dst):
        raise UnitError(
            f"{from_unit!r} 属于「{src_category}」,无法与 {to_unit!r} 互换"
            f"(后者属于「{_find_category(dst) or '未知类别'}」)")

    if src_category == "温度":
        return _from_kelvin(_to_kelvin(value, src), dst)

    table = _FACTORS[src_category]
    return value * table[src] / table[dst]
