"""Small, predictable parser for leave details (works without any AI key)."""
import re
from datetime import date, timedelta

MONTHS = "january february march april may june july august september october november december".split()
WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"


def _make(day: int, month: str, year: str | None, today: date) -> date | None:
    number = next(i for i, m in enumerate(MONTHS, 1) if m.startswith(month))
    try:
        value = date(int(year) if year else today.year, number, day)
        if not year and value < today - timedelta(days=30):
            value = value.replace(year=today.year + 1)
        return value
    except ValueError:
        return None


def find_dates(text: str, today: date) -> list[date]:
    text = text.lower()
    found: list[tuple[int, date]] = []
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
        try:
            found.append((m.start(), date(*map(int, m.groups()))))
        except ValueError:
            pass
    # "5 to 7 january"
    for m in re.finditer(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:to|-|and)\s*(?=\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH}(?:\s+(\d{{4}}))?)", text):
        value = _make(int(m[1]), m[2], m[3], today)
        if value:
            found.append((m.start(), value))
    for m in re.finditer(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}\b(?:\s+(\d{{4}}))?", text):
        value = _make(int(m[1]), m[2], m[3], today)
        if value:
            found.append((m.start(), value))
    for m in re.finditer(r"\bday after tomorrow\b|\btomorrow\b|\btoday\b", text):
        found.append((m.start(), today + timedelta({"today": 0, "tomorrow": 1}.get(m[0], 2))))
    for m in re.finditer(r"\bnext (" + "|".join(WEEKDAYS) + r")\b", text):
        ahead = (WEEKDAYS.index(m[1]) - today.weekday()) % 7 or 7
        found.append((m.start(), today + timedelta(ahead)))
    return [value for _, value in sorted(found)]


def parse(text: str, today: date) -> dict:
    slots: dict = {}
    lower = text.lower()
    for kind in ("casual", "sick", "earned"):
        if re.search(rf"\b{kind}\b", lower):
            slots["leave_type"] = kind
    dates = find_dates(text, today)
    if dates:
        slots["start_date"] = dates[0].isoformat()
        if len(dates) > 1:
            slots["end_date"] = dates[1].isoformat()
        elif re.search(r"\b(one day|1 day|on|tomorrow|today)\b", lower):
            slots["end_date"] = dates[0].isoformat()
    reason = re.search(r"\b(?:because|reason[: ]|due to|as i)\s*(.+)$", text, re.I | re.S)
    if reason:
        slots["reason"] = reason[1].strip(" .")[:500]
    return slots
