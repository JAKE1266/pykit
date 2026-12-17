"""日期计算:解析、加减、差值、工作日。

纯函数:全部围绕不可变的 :class:`datetime.date` 运算,不修改输入。

解析宽容:``YYYY-MM-DD`` / ``YYYY/MM/DD`` / ``YYYYMMDD`` / `` today``/
``yesterday`` / ``tomorrow`` 都认。

加月/加年做**末日钳位**:1 月 31 日加一个月是 2 月 28/29 日,
而不是静默溢出到 3 月;闰年 2 月 29 日加一年落回 2 月 28 日。
"""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

_WEEKDAY_ZH = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")

_DATE_RE = re.compile(r"^(\d{4})[-/年]?(\d{1,2})[-/月]?(\d{1,2})日?$")
_WORDS = {"today": 0, "今天": 0, "yesterday": -1, "昨天": -1,
          "tomorrow": 1, "明天": 1}
_DURATION_RE = re.compile(r"-?\d+(?:y|w|mo|d)")


def parse_date(text: str, *, base: date | None = None) -> date:
    """把日期字符串解析为 :class:`datetime.date`。

    支持 ``YYYY-MM-DD``、``YYYY/MM/DD``、``YYYYMMDD``、中文
    ``YYYY年M月D日``,以及相对词 ``today`` / ``yesterday`` /
    ``tomorrow``(相对 ``base``,默认今天)。

    :raises ValueError: 无法识别或日期不存在(如 2 月 30 日)
    """
    cleaned = text.strip().lower()
    if cleaned in _WORDS:
        return (base or date.today()) + timedelta(days=_WORDS[cleaned])

    match = _DATE_RE.match(text.strip())
    if not match:
        raise ValueError(f"无法识别的日期:{text!r}(示例 2026-11-28)")
    year, month, day = (int(g) for g in match.groups())
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise ValueError(f"日期不存在:{text!r}({exc})") from exc


def parse_duration(text: str) -> dict:
    """把时长字符串解析为 ``{"days", "months", "years"}``。

    支持 ``30d`` / ``2w`` / ``3mo`` / ``1y`` 及任意组合 ``1y2mo3d``、
    ``-10d``(负数前移),整串必须是合法 token 序列。

    :raises ValueError: 格式不对或数量不是整数
    """
    cleaned = text.strip().replace(" ", "")
    tokens = _DURATION_RE.findall(cleaned)
    if not tokens or "".join(tokens) != cleaned:
        raise ValueError(f"无法识别的时长:{text!r}(示例 30d / 2w / 3mo / 1y)")
    result = {"days": 0, "months": 0, "years": 0}
    for token in tokens:
        unit = "mo" if token.endswith("mo") else token[-1]
        quantity = int(token[:-2] if unit == "mo" else token[:-1])
        if unit == "d":
            result["days"] += quantity
        elif unit == "w":
            result["days"] += quantity * 7
        elif unit == "mo":
            result["months"] += quantity
        else:
            result["years"] += quantity
    return result


def _clamped(year: int, month: int, day: int) -> date:
    """把 day 钳位到该月最后一天(如 1 月 31 日 + 1 月 → 2 月 28 日)。"""
    day = min(day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def add(base: date, *, days: int = 0, months: int = 0,
        years: int = 0) -> date:
    """从 ``base`` 加/减年、月、日;月末日钳位,年月可为负。"""
    total_month = base.month + months + years * 12
    year = base.year + (total_month - 1) // 12
    month = (total_month - 1) % 12 + 1
    return _clamped(year, month, base.day) + timedelta(days=days)


def diff_days(a: date, b: date) -> int:
    """``b - a`` 的整天数(b 在后为正)。"""
    return (b - a).days


def is_workday(day: date) -> bool:
    """是否工作日(周一至周五;不含法定节假日数据)。"""
    return day.weekday() < 5


def next_workday(day: date) -> date:
    """下一个工作日(含当天:若当天已是工作日则原样返回)。"""
    candidate = day
    while not is_workday(candidate):
        candidate += timedelta(days=1)
    return candidate


def workdays_between(a: date, b: date) -> int:
    """a 与 b 之间(含两端)的工作日天数;b 在 a 之前返回负值。

    倒序段按对称区间计算再取负,长度不随跨度增长。
    """
    if a == b:
        return 1 if is_workday(a) else 0
    if b < a:
        return -workdays_between(b, a)
    full_weeks, remainder = divmod((b - a).days + 1, 7)
    count = full_weeks * 5
    start_weekday = a.weekday()
    for offset in range(remainder):
        if (start_weekday + offset) % 7 < 5:
            count += 1
    return count


def weekday_name(day: date) -> str:
    """星期几的中文名(周一…周日)。"""
    return _WEEKDAY_ZH[day.weekday()]


def today() -> date:
    """今天。"""
    return date.today()


WEEKDAY_NAMES = _WEEKDAY_ZH
