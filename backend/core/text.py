"""Small text helpers shared by the agents, the scorer and the letters."""
from datetime import date


def norm(text: str | None) -> str:
    """Lower-case and collapse whitespace, so quotes can be compared with their sources."""
    return " ".join((text or "").lower().split())


def format_inr(amount) -> str:
    """Rupees with Indian digit grouping: 148500 -> 'Rs 1,48,500'; paise kept only when there are any."""
    amount = round(float(amount), 2)
    whole, paise = divmod(round(abs(amount) * 100), 100)
    digits = str(whole)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        pairs = [head[max(i - 2, 0):i] for i in range(len(head), 0, -2)][::-1]
        digits = ",".join(pairs + [tail])
    return f"Rs {'-' if amount < 0 else ''}{digits}" + (f".{paise:02d}" if paise else "")


def format_date(value) -> str:
    """'2025-01-03' (or a date) -> '3 January 2025'. A time after the date is ignored."""
    d = value if isinstance(value, date) else date.fromisoformat(str(value).strip()[:10])
    return f"{d.day} {d:%B %Y}"
