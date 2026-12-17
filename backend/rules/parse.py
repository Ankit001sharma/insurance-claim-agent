"""Reading dates and rupee amounts out of letter text, by plain code (never by the model).

    parse_date("3rd January 2025")  -> date(2025, 1, 3)      (None if it is not a clear date)
    date_text("Dated 3rd January 2025.") -> "3rd January 2025"
    parse_amounts("Rs. 30,000/- only") -> [30000.0]
Indian letters write numeric dates day first: 03/01/2025 is 3 January 2025.
"""
import re
from datetime import date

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
        m = re.search(pattern, text or "", re.I)
        if m:
            return m.group(0)
    return None


def parse_date(text: str | None) -> date | None:
    """The first clear date in the text, or None."""
    for pattern, order in _DATE_PATTERNS:
        m = re.search(pattern, text or "", re.I)
        if not m:
            continue
        parts = dict(zip(order.replace("M", "m"), m.groups()))
        month = _MONTHS[parts["m"][:3].lower()] if not parts["m"].isdigit() else int(parts["m"])
        year = int(parts["y"]) + (2000 if len(parts["y"]) == 2 else 0)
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
        for m in re.finditer(pattern, text, re.I):
            whole, paise, lakh = m.group(1), m.group(2), m.group(3)
            value = float(whole.replace(",", "") + (f".{paise}" if paise else ""))
            found.append((m.start(), value * 100_000 if lakh else value))
    return list(dict.fromkeys(v for _, v in sorted(found)))
