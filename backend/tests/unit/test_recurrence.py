"""Recurrencia, recordatorios y fechas especiales: lógica pura (riesgo R-06: bisiestos, fin de mes, cambios de hora)."""

import datetime as dt
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from app.core.recurrence import (
    Frequency,
    MonthlyMode,
    Recurrence,
    RecurrenceError,
    fire_at,
    occurrence_starts,
    parse_rrule_text,
    special_date_in_year,
    special_date_occurrences,
    to_rrule_text,
    years_on,
)

BOGOTA = ZoneInfo("America/Bogota")
NEW_YORK = ZoneInfo(
    "America/New_York"
)  # tiene horario de verano: prueba que la hora de pared es estable
UTC = dt.UTC


def local(
    year: int, month: int, day: int, hour: int = 10, minute: int = 0, zone: ZoneInfo = BOGOTA
) -> dt.datetime:
    return dt.datetime(year, month, day, hour, minute, tzinfo=zone).astimezone(UTC)


def expand(
    starts_at: dt.datetime,
    rule: Recurrence | None,
    first: dt.datetime,
    last: dt.datetime,
    zone: ZoneInfo = BOGOTA,
    duration: dt.timedelta = dt.timedelta(0),
) -> list[dt.datetime]:
    text = to_rrule_text(rule, starts_at.astimezone(zone).replace(tzinfo=None)) if rule else None
    return list(
        occurrence_starts(
            starts_at=starts_at,
            rule_text=text,
            zone=zone,
            window_start=first,
            window_end=last,
            duration=duration,
        )
    )


def local_days(values: list[dt.datetime], zone: ZoneInfo = BOGOTA) -> list[str]:
    return [v.astimezone(zone).strftime("%Y-%m-%d %H:%M") for v in values]


# ---------------------------------------------------------------------------------------------- texto RRULE
def test_rrule_text_round_trips() -> None:
    rule = Recurrence(Frequency.WEEKLY, interval=2, weekdays=(6, 2), until=dt.date(2027, 12, 31))
    text = to_rrule_text(rule, dt.datetime(2026, 1, 4, 10, 0))
    assert text == "FREQ=WEEKLY;INTERVAL=2;BYDAY=WE,SU;UNTIL=20271231T235959"
    assert parse_rrule_text(text) == rule


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "FREQ=DAILY",
        "FREQ=WEEKLY;BYSETPOS=1",
        "FREQ=WEEKLY;INTERVAL=0",
        "FREQ=WEEKLY;INTERVAL=99",
        "FREQ=WEEKLY;COUNT=5000",
        "FREQ=WEEKLY;FREQ=MONTHLY",
        "FREQ=WEEKLY;BYDAY=XX",
        "FREQ=WEEKLY;UNTIL=20271231T235959;COUNT=3",
        "FREQ=MONTHLY;UNTIL=basura",
    ],
)
def test_unsupported_or_malformed_rules_are_rejected(bad: str) -> None:
    with pytest.raises(RecurrenceError):
        parse_rrule_text(bad)


def test_rule_objects_validate_their_own_limits() -> None:
    invalid: list[dict[str, Any]] = [
        {"interval": 0},
        {"interval": 13},
        {"count": 0},
        {"count": 1001},
        {"count": 3, "until": dt.date(2027, 1, 1)},
        {"weekdays": (7,)},
        {"weekdays": (1, 1)},
    ]
    for kwargs in invalid:
        with pytest.raises(RecurrenceError):
            Recurrence(Frequency.WEEKLY, **kwargs)
    with pytest.raises(RecurrenceError):  # días de la semana solo en semanal
        Recurrence(Frequency.MONTHLY, weekdays=(1,))


def test_until_cannot_precede_the_start_nor_exceed_ten_years() -> None:
    start = dt.datetime(2026, 5, 10, 9, 0)
    with pytest.raises(RecurrenceError):
        to_rrule_text(Recurrence(Frequency.YEARLY, until=dt.date(2026, 5, 9)), start)
    with pytest.raises(RecurrenceError):
        to_rrule_text(Recurrence(Frequency.YEARLY, until=dt.date(2037, 1, 1)), start)
    assert to_rrule_text(Recurrence(Frequency.YEARLY, until=dt.date(2036, 12, 31)), start)


# ---------------------------------------------------------------------------------------------- expansión
def test_a_single_event_appears_only_inside_the_window() -> None:
    start = local(2026, 3, 1)
    assert expand(start, None, local(2026, 3, 1, 0), local(2026, 3, 2, 0)) == [start]
    assert expand(start, None, local(2026, 3, 2, 0), local(2026, 3, 9, 0)) == []


def test_weekly_on_selected_weekdays_keeps_the_wall_clock() -> None:
    start = local(2026, 1, 4, 10)  # domingo
    rule = Recurrence(Frequency.WEEKLY, weekdays=(2, 6))  # miércoles y domingo
    got = expand(start, rule, local(2026, 2, 1, 0), local(2026, 2, 15, 0))
    assert local_days(got) == [
        "2026-02-01 10:00",
        "2026-02-04 10:00",
        "2026-02-08 10:00",
        "2026-02-11 10:00",
    ]


def test_weekly_without_weekdays_repeats_the_start_weekday() -> None:
    start = local(2026, 1, 7, 19, 30)  # miércoles
    got = expand(start, Recurrence(Frequency.WEEKLY), local(2026, 1, 1, 0), local(2026, 1, 29, 0))
    assert local_days(got) == [
        "2026-01-07 19:30",
        "2026-01-14 19:30",
        "2026-01-21 19:30",
        "2026-01-28 19:30",
    ]


def test_biweekly_interval() -> None:
    start = local(2026, 1, 4)
    got = expand(
        start, Recurrence(Frequency.WEEKLY, interval=2), local(2026, 1, 1, 0), local(2026, 2, 10, 0)
    )
    assert local_days(got) == ["2026-01-04 10:00", "2026-01-18 10:00", "2026-02-01 10:00"]


def test_monthly_same_day_skips_months_that_lack_it() -> None:
    start = local(2026, 1, 31)
    got = expand(start, Recurrence(Frequency.MONTHLY), local(2026, 1, 1, 0), local(2026, 6, 30, 0))
    # RFC 5545: febrero, abril y junio no tienen día 31 y se omiten (no se mueven al 28/30).
    assert local_days(got) == ["2026-01-31 10:00", "2026-03-31 10:00", "2026-05-31 10:00"]


def test_monthly_by_weekday_position_is_second_sunday() -> None:
    start = local(2026, 1, 11)  # segundo domingo de enero
    rule = Recurrence(Frequency.MONTHLY, monthly_mode=MonthlyMode.WEEKDAY_POSITION)
    got = expand(start, rule, local(2026, 1, 1, 0), local(2026, 4, 30, 0))
    assert local_days(got) == [
        "2026-01-11 10:00",
        "2026-02-08 10:00",
        "2026-03-08 10:00",
        "2026-04-12 10:00",
    ]


def test_monthly_fifth_weekday_means_the_last_one() -> None:
    start = local(2026, 3, 29)  # quinto domingo de marzo 2026
    rule = Recurrence(Frequency.MONTHLY, monthly_mode=MonthlyMode.WEEKDAY_POSITION)
    got = expand(start, rule, local(2026, 3, 1, 0), local(2026, 6, 30, 0))
    assert local_days(got) == [
        "2026-03-29 10:00",
        "2026-04-26 10:00",
        "2026-05-31 10:00",
        "2026-06-28 10:00",
    ]


def test_yearly_feb_29_only_in_leap_years_for_events() -> None:
    start = local(2024, 2, 29)
    got = expand(start, Recurrence(Frequency.YEARLY), local(2024, 1, 1, 0), local(2033, 1, 1, 0))
    assert local_days(got) == ["2024-02-29 10:00", "2028-02-29 10:00", "2032-02-29 10:00"]


def test_count_and_until_bound_the_series() -> None:
    start = local(2026, 1, 4)
    wide = (local(2025, 1, 1, 0), local(2030, 1, 1, 0))
    assert len(expand(start, Recurrence(Frequency.WEEKLY, count=4), *wide)) == 4
    got = expand(start, Recurrence(Frequency.WEEKLY, until=dt.date(2026, 1, 18)), *wide)
    assert local_days(got) == ["2026-01-04 10:00", "2026-01-11 10:00", "2026-01-18 10:00"]


def test_until_is_inclusive_of_the_whole_last_day() -> None:
    start = local(2026, 1, 4, 22, 0)
    got = expand(
        start,
        Recurrence(Frequency.WEEKLY, until=dt.date(2026, 1, 11)),
        local(2026, 1, 1, 0),
        local(2026, 3, 1, 0),
    )
    assert local_days(got) == ["2026-01-04 22:00", "2026-01-11 22:00"]


def test_wall_clock_is_stable_across_a_daylight_saving_change() -> None:
    # Nueva York adelanta la hora el 8-mar-2026: «domingo 10:00» sigue siendo las 10:00 locales (UTC cambia).
    start = local(2026, 3, 1, 10, zone=NEW_YORK)
    got = expand(
        start,
        Recurrence(Frequency.WEEKLY),
        local(2026, 3, 1, 0, zone=NEW_YORK),
        local(2026, 3, 23, 0, zone=NEW_YORK),
        NEW_YORK,
    )
    assert local_days(got, NEW_YORK) == [
        "2026-03-01 10:00",
        "2026-03-08 10:00",
        "2026-03-15 10:00",
        "2026-03-22 10:00",
    ]
    assert got[0].hour == 15 and got[1].hour == 14  # el instante UTC sí cambia


def test_long_series_started_years_ago_is_still_expanded_by_range_only() -> None:
    start = local(2020, 1, 5)
    got = expand(start, Recurrence(Frequency.WEEKLY), local(2026, 6, 1, 0), local(2026, 6, 15, 0))
    assert local_days(got) == ["2026-06-07 10:00", "2026-06-14 10:00"]


def test_an_event_that_started_before_the_window_but_lasts_into_it_is_included() -> None:
    start = local(2026, 1, 4, 22, 0)
    duration = dt.timedelta(hours=6)  # termina a las 04:00 del día 5
    got = expand(start, None, local(2026, 1, 5, 0), local(2026, 1, 6, 0), duration=duration)
    assert got == [start]


# ---------------------------------------------------------------------------------------------- recordatorios
@pytest.mark.parametrize(
    ("offset", "expected"),
    [
        (0, "2026-03-15 07:00"),
        (1, "2026-03-14 07:00"),
        (7, "2026-03-08 07:00"),
        (30, "2026-02-13 07:00"),
    ],
)
def test_fire_at_is_local_date_minus_offset_at_reminder_time(offset: int, expected: str) -> None:
    occurrence = local(2026, 3, 15, 19, 30)
    fired = fire_at(occurrence, offset, BOGOTA, dt.time(7, 0))
    assert fired.astimezone(BOGOTA).strftime("%Y-%m-%d %H:%M") == expected


def test_fire_at_uses_the_local_date_not_the_utc_date() -> None:
    # 21:00 en Bogotá es 02:00 UTC del día siguiente: el aviso «mismo día» debe ser el día LOCAL.
    occurrence = local(2026, 3, 15, 21, 0)
    assert occurrence.date() == dt.date(2026, 3, 16)
    fired = fire_at(occurrence, 0, BOGOTA, dt.time(7, 0))
    assert fired.astimezone(BOGOTA).date() == dt.date(2026, 3, 15)


def test_fire_at_follows_daylight_saving_in_the_wall_clock() -> None:
    occurrence = local(2026, 3, 9, 10, zone=NEW_YORK)  # ya con horario de verano
    fired = fire_at(occurrence, 7, NEW_YORK, dt.time(7, 0))  # 2-mar: sin horario de verano
    assert fired.astimezone(NEW_YORK).strftime("%Y-%m-%d %H:%M") == "2026-03-02 07:00"


# ---------------------------------------------------------------------------------------------- fechas especiales
def test_feb_29_is_celebrated_on_the_28th_in_non_leap_years_d04() -> None:
    assert special_date_in_year(2, 29, 2027) == dt.date(2027, 2, 28)
    assert special_date_in_year(2, 29, 2028) == dt.date(2028, 2, 29)
    assert special_date_in_year(3, 1, 2027) == dt.date(2027, 3, 1)


def test_annual_special_dates_expand_across_years() -> None:
    got = special_date_occurrences(
        month=2,
        day=29,
        year=2000,
        recurs_annually=True,
        first=dt.date(2026, 1, 1),
        last=dt.date(2028, 12, 31),
    )
    assert got == [dt.date(2026, 2, 28), dt.date(2027, 2, 28), dt.date(2028, 2, 29)]


def test_special_dates_do_not_occur_before_their_origin_year() -> None:
    got = special_date_occurrences(
        month=5,
        day=1,
        year=2027,
        recurs_annually=True,
        first=dt.date(2026, 1, 1),
        last=dt.date(2028, 12, 31),
    )
    assert got == [dt.date(2027, 5, 1), dt.date(2028, 5, 1)]


def test_one_off_special_dates_occur_once() -> None:
    def occurrences(first: dt.date) -> list[dt.date]:
        return special_date_occurrences(
            month=6, day=15, year=2026, recurs_annually=False, first=first, last=dt.date(2030, 1, 1)
        )

    assert occurrences(dt.date(2026, 1, 1)) == [dt.date(2026, 6, 15)]
    assert occurrences(dt.date(2027, 1, 1)) == []


def test_years_on_is_none_without_an_origin_year() -> None:
    assert years_on(dt.date(2026, 5, 1), 1990) == 36
    assert years_on(dt.date(2026, 5, 1), None) is None
