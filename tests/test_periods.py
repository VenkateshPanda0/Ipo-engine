from datetime import date

import pytest

from ipo_engine.extract.periods import Period, fiscal_key, parse_period, period_key


@pytest.mark.parametrize(
    ("header", "end", "months", "instant"),
    [
        ("For the year ended March 31, 2026", date(2026, 3, 31), 12, False),
        ("For the year ended 31 March 2025", date(2025, 3, 31), 12, False),
        ("Year ended 31-Mar-2024", date(2024, 3, 31), 12, False),
        ("For the year ended 31-03-2023", date(2023, 3, 31), 12, False),
        ("For the year ended 31.03.2022", date(2022, 3, 31), 12, False),
        ("Fiscal 2026", date(2026, 3, 31), 12, False),
        ("FY 2025", date(2025, 3, 31), 12, False),
        ("FY2021", date(2021, 3, 31), 12, False),
        ("Fiscal Year 2024-25", date(2025, 3, 31), 12, False),
        ("FY 2023-24", date(2024, 3, 31), 12, False),
        ("For the three month period ended June 30, 2026", date(2026, 6, 30), 3, False),
        ("For the six months ended September 30, 2025", date(2025, 9, 30), 6, False),
        ("For the nine month period ended December 31, 2025", date(2025, 12, 31), 9, False),
        ("As at March 31, 2026", date(2026, 3, 31), None, True),
        ("As on 31st March 2025", date(2025, 3, 31), None, True),
        ("As at and for FY 2021", date(2021, 3, 31), 12, False),
        ("31-Mar-22", date(2022, 3, 31), None, False),
        ("AS AT 31-Mar-22", date(2022, 3, 31), None, True),
        ("AS AT 30- Sept-22", date(2022, 9, 30), None, True),
        ("As on Sept. 30, 2022", date(2022, 9, 30), None, True),
        ("30-Jun-2025", date(2025, 6, 30), None, False),
        ("For the year ended 31-Mar-99", date(1999, 3, 31), 12, False),
    ],
)
def test_parse_period(header: str, end: date, months: int | None, instant: bool) -> None:
    p = parse_period(header)
    assert p is not None, header
    assert (p.end, p.months, p.instant) == (end, months, instant)


@pytest.mark.parametrize("header", ["", "Particulars", "Note", "Amount", "(Rs. in million)", "%"])
def test_parse_period_none(header: str) -> None:
    assert parse_period(header) is None


def test_date_only_header_has_unknown_duration() -> None:
    p = parse_period("March 31, 2026")
    assert p == Period(end=date(2026, 3, 31), months=None, instant=False)


def test_first_date_wins_when_header_lists_several() -> None:
    p = parse_period("For the year ended March 31, 2026 and 2025")
    assert p is not None
    assert p.end == date(2026, 3, 31)


@pytest.mark.parametrize(
    ("header", "key"),
    [
        ("For the year ended March 31, 2026", "FY2026"),
        ("Fiscal 2025", "FY2025"),
        ("For the three month period ended June 30, 2026", "3M-2026-06-30"),
        ("As at March 31, 2026", "AT-2026-03-31"),
        ("March 31, 2026", "?-2026-03-31"),
        ("For the year ended December 31, 2024", "12M-2024-12-31"),  # non-March year end
    ],
)
def test_period_key(header: str, key: str) -> None:
    p = parse_period(header)
    assert p is not None
    assert period_key(p) == key


def test_fiscal_key_aligns_year_end_figures_however_the_header_dated_them() -> None:
    """Varyaa prints an income statement under an "As at 31-March-2023" header; a flow cannot be an
    instant, so it still belongs to FY2023 and must line up with the other tables' FY2023."""
    mar = date(2026, 3, 31)
    assert fiscal_key(Period(end=mar, months=12, instant=False)) == "FY2026"
    assert fiscal_key(Period(end=mar, months=None, instant=True)) == "FY2026"
    assert fiscal_key(Period(end=mar, months=None, instant=False)) == "FY2026"
    # a nine-month stub or a quarter is not a fiscal year
    assert fiscal_key(Period(end=mar, months=3, instant=False)) == period_key(
        Period(end=mar, months=3, instant=False)
    )
    dec = Period(end=date(2023, 12, 31), months=None, instant=False)
    assert fiscal_key(dec) == period_key(dec)


def test_fiscal_year_range_written_backwards_is_the_later_year_not_the_next_century() -> None:
    """Synoptics heads a cash-flow column "FY 2022-21" (a typo for 2021-22); it must not become
    31 March 2121."""
    p = parse_period("FY 2022-21")
    assert p is not None
    assert p.end == date(2022, 3, 31)
    q = parse_period("FY 1999-00")  # the century really does turn over here
    assert q is not None
    assert q.end == date(2000, 3, 31)


def test_a_header_is_parsed_once_however_often_it_is_asked_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same header strings come back for every table and row of a filing; parse each once."""
    from ipo_engine.extract import periods

    periods.parse_period.cache_clear()
    calls = {"n": 0}
    real = periods._first_date

    def counting(text: str):  # type: ignore[no-untyped-def]
        calls["n"] += 1
        return real(text)

    monkeypatch.setattr(periods, "_first_date", counting)
    for _ in range(40):
        assert parse_period("For the year ended March 31, 2026") is not None
        assert parse_period("not a date at all") is None
    assert calls["n"] == 2, calls  # one per distinct header, not 80


def test_the_cached_period_is_immutable_so_sharing_it_is_safe() -> None:
    p = parse_period("As at March 31, 2024")
    assert p is not None
    with pytest.raises(Exception):  # noqa: B017 - pydantic's frozen-model error
        p.months = 3  # type: ignore[misc]
    again = parse_period("As at March 31, 2024")
    assert again == p and again is p
