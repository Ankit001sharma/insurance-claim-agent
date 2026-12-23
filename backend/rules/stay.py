"""Length of stay, worked out by plain code (never by the model)."""
from datetime import datetime


def _parse(value: str | None):
    if not value:
        return None, False
    for fmt, has_time in (("%Y-%m-%d %H:%M", True), ("%Y-%m-%d", False)):
        try:
            return datetime.strptime(value.strip(), fmt), has_time
        except ValueError:
            continue
    return None, False


def stay_facts(admission: str | None, discharge: str | None, hours_given=None) -> dict:
    """Returns {"hours": float|None, "known": bool, "met_24h": bool|None, "text": str}."""
    a, a_time = _parse(admission)
    d, d_time = _parse(discharge)
    if hours_given is not None:
        h = float(hours_given)
        text = f"{h:g} hours in hospital (recorded)"
        if a and d and d.date() >= a.date():     # the dates allow from (days - 1) x 24 to (days + 1) x 24 hours
            days = (d.date() - a.date()).days
            low, high = max(0, (days - 1) * 24), (days + 1) * 24
            if not low <= h <= high:
                text += (f", but the admission and discharge dates allow {low} to {high} hours: "
                         "check the records")
        return {"hours": h, "known": True, "met_24h": h >= 24, "text": text}
    if a and d and d.date() < a.date():
        return {"hours": None, "known": False, "met_24h": None,
                "text": "discharge date is before admission date: the dates look wrong, check the records"}
    if a and d and a_time and d_time:
        h = round((d - a).total_seconds() / 3600, 1)
        if h < 0:
            return {"hours": None, "known": False, "met_24h": None,
                    "text": "discharge time is before admission time: the times look wrong, check the records"}
        return {"hours": h, "known": True, "met_24h": h >= 24,
                "text": f"{h:g} hours in hospital (calculated from admission and discharge times)"}
    if a and d:
        days = (d.date() - a.date()).days
        if days == 0:
            return {"hours": None, "known": False, "met_24h": False,
                    "text": "admitted and discharged the same day: under 24 hours in hospital"}
        if days >= 2:
            return {"hours": None, "known": False, "met_24h": True,
                    "text": f"{days} calendar days apart; at least 24 hours in hospital (times not recorded)"}
        return {"hours": None, "known": False, "met_24h": None,
                "text": "discharged the next day and times not recorded: "
                        "whether the stay reached 24 hours CANNOT be confirmed"}
    return {"hours": None, "known": False, "met_24h": None,
            "text": "admission and discharge times not both recorded: length of stay unknown"}
