"""Reading dates and rupee amounts out of letter text, by plain code (never by the model).

    parse_date("3rd January 2025")  -> date(2025, 1, 3)      (None if it is not a clear date)
    date_text("Dated 3rd January 2025.") -> "3rd January 2025"
    parse_amounts("Rs. 30,000/- only") -> [30000.0]
    parse_amount("48,500.00")       -> 48500.0               (a bare number, e.g. from a bill's total)
    parse_time("03/01/2025 10:30 PM") -> time(22, 30)
    parse_hours("about 36 hours")   -> 36.0
Indian letters write numeric dates day first: 03/01/2025 is 3 January 2025.
"""
import re
from datetime import date, time

from backend.core.clock import today

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_DATE_PATTERNS = [   # (regex, order of the groups: d=day, m=month, y=year)
    (r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", "ymd"),
    (r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b", "dmy"),
    (rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?{_MONTH},?\s+(\d{{4}})\b", "dMy"),
    (rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", "Mdy"),
]


def date_text(text: str | None) -> str | None:
    """The words parse_date reads its date from, exactly as written (None if there are none)."""
    for pattern, _ in _DATE_PATTERNS:
        m = re.search(pattern, text or "", re.IGNORECASE)
        if m:
            return m.group(0)
    return None


def parse_date(text: str | None) -> date | None:
    """The first clear date in the text, or None."""
    for pattern, order in _DATE_PATTERNS:
        m = re.search(pattern, text or "", re.IGNORECASE)
        if not m:
            continue
        parts = dict(zip(order.replace("M", "m"), m.groups()))
        month = _MONTHS[parts["m"][:3].lower()] if not parts["m"].isdigit() else int(parts["m"])
        year = int(parts["y"])
        if len(parts["y"]) == 2:                 # "05/02/99": 1999, not 2099; "05/02/25": 2025
            year += 2000 if 2000 + year <= today().year + 1 else 1900
        try:
            return date(year, month, int(parts["d"]))
        except ValueError:
            return None
    return None


_NUMBER = r"(\d{1,3}(?:,\d{2,3})+|\d+)(?:\.(\d{1,2}))?"


def parse_amounts(text: str | None) -> list[float]:
    """Rupee amounts written in the text (Rs/INR/₹ before, or '/-' or 'rupees' after; 'lakh' understood)."""
    text, found = text or "", []
    patterns = [rf"(?:\brs\b\.?|\binr\b|₹|\brupees\b)\s*{_NUMBER}(\s*lakhs?)?",
                rf"\b{_NUMBER}(\s*lakhs?)?\s*(?:/-|\brupees\b)"]
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            whole, paise, lakh = m.group(1), m.group(2), m.group(3)
            value = float(whole.replace(",", "") + (f".{paise}" if paise else ""))
            found.append((m.start(), value * 100_000 if lakh else value))
    return list(dict.fromkeys(v for _, v in sorted(found)))


def parse_amount(text: str | None) -> float | None:
    """The one amount in the text: rupees as parse_amounts reads them, or a bare number. None if unclear."""
    found = parse_amounts(text)
    if found:
        return found[0] if len(found) == 1 else None
    m = re.fullmatch(_NUMBER, (text or "").strip())
    return float(m.group(1).replace(",", "") + (f".{m.group(2)}" if m.group(2) else "")) if m else None


def parse_time(text: str | None) -> time | None:
    """The one clear time of day in the text (its date, if any, is ignored): 10:30 AM, 2.15 pm, 14:20, 1420 hrs.
    A bare "10.30" is not clear. None if there is no time, or more than one."""
    text = text or ""
    written = date_text(text)
    if written:
        text = text.replace(written, " ")
    found = []
    for m in re.finditer(r"(?<![\d:.])(\d{1,2})(?:([:.]?)(\d{2}))?(?::\d{2})?\s*(a\.?m\b|p\.?m\b|hrs\b|hours\b)?", text, re.IGNORECASE):
        hour, sep, minute, suffix = int(m.group(1)), m.group(2), m.group(3), (m.group(4) or "").lower()
        half = suffix[:1] if suffix[:1] in ("a", "p") else ""
        if not (half or (minute and (sep == ":" or suffix))):
            continue
        if half:
            if not 1 <= hour <= 12:
                return None
            hour = hour % 12 + (12 if half == "p" else 0)
        if hour > 23 or int(minute or 0) > 59:
            return None
        found.append(time(hour, int(minute or 0)))
    return found[0] if len(found) == 1 else None


def parse_hours(text: str | None) -> float | None:
    """A length of time written in hours ("36 hours", "22.5 hrs"). None if there is not exactly one."""
    found = re.findall(r"(?<![\d:.])(\d{1,4}(?:\.\d+)?)\s*(?:hours?|hrs?)\b", text or "", re.IGNORECASE)
    return float(found[0]) if len(found) == 1 else None
