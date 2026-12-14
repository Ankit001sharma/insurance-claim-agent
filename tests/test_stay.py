from backend.rules.stay import stay_facts


def test_times_give_exact_hours():
    s = stay_facts("2006-04-16 13:42", "2006-04-17 10:41")
    assert s["hours"] == 21.0 and s["met_24h"] is False


def test_next_day_dates_only_is_unknown():
    s = stay_facts("2009-08-18", "2009-08-19")
    assert s["met_24h"] is None and "CANNOT" in s["text"]


def test_two_days_apart_is_enough():
    assert stay_facts("2009-10-01", "2009-10-05")["met_24h"] is True


def test_recorded_hours_win():
    assert stay_facts(None, None, 25)["met_24h"] is True
