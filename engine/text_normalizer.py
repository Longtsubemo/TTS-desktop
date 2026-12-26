"""Small offline normalizations for common English date and time formats."""

from __future__ import annotations

import calendar
import re
from datetime import date

from num2words import num2words


_ISO_DATE = re.compile(r"(?<!\d)(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})(?!\d)")
_US_DATE = re.compile(r"(?<![\d/])(?P<month>\d{1,2})/(?P<day>\d{1,2})/(?P<year>\d{4})(?![\d/])")
_WRITTEN_DATE = re.compile(
    r"(?i)(?<!\w)(?P<month>January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?"
    r"(?:,\s*|\s+)(?P<year>\d{4})(?!\d)"
)
_TIME = re.compile(
    r"(?<![\w:])(?P<hour>\d{1,2}):(?P<minute>[0-5]\d)"
    r"(?:\s*(?P<meridian>[AaPp]\.?[Mm]))?(?![\w:])"
)


def _year_words(year: int) -> str:
    return num2words(year, to="year")


def _spoken_date(year: int, month: int, day: int) -> str | None:
    try:
        date(year, month, day)
    except ValueError:
        return None
    month_word = calendar.month_name[month]
    return f"{month_word} {num2words(day, to='ordinal')}, {_year_words(year)}"


def _replace_iso_date(match: re.Match[str]) -> str:
    spoken = _spoken_date(
        int(match["year"]), int(match["month"]), int(match["day"])
    )
    return spoken if spoken is not None else match[0]


def _replace_us_date(match: re.Match[str]) -> str:
    spoken = _spoken_date(
        int(match["year"]), int(match["month"]), int(match["day"])
    )
    return spoken if spoken is not None else match[0]


def _replace_written_date(match: re.Match[str]) -> str:
    month = next(
        index
        for index, name in enumerate(calendar.month_name)
        if name.lower() == match["month"].lower()
    )
    spoken = _spoken_date(int(match["year"]), month, int(match["day"]))
    return spoken if spoken is not None else match[0]


def _replace_time(match: re.Match[str]) -> str:
    hour = int(match["hour"])
    minute = int(match["minute"])
    meridian = match["meridian"]

    if meridian and not 1 <= hour <= 12:
        return match[0]
    if not meridian and hour > 23:
        return match[0]

    spoken_hour = num2words(hour)
    if minute == 0:
        spoken_minute = "o'clock"
    elif minute < 10:
        spoken_minute = f"oh {num2words(minute)}"
    else:
        spoken_minute = num2words(minute)

    suffix = f" {meridian[0].upper()}{meridian[-1].upper()}" if meridian else ""
    return f"{spoken_hour} {spoken_minute}{suffix}"


def normalize_english_text(text: str) -> str:
    """Expand common US, ISO, written dates and clock times for English G2P.

    Slash dates are interpreted as month/day/year. Unsupported or invalid
    forms are left intact so the strict offline G2P can report them.
    """
    text = _ISO_DATE.sub(_replace_iso_date, text)
    text = _US_DATE.sub(_replace_us_date, text)
    text = _WRITTEN_DATE.sub(_replace_written_date, text)
    return _TIME.sub(_replace_time, text)
