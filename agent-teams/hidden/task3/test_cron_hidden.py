from datetime import datetime as T
import pytest
from depot.cron import parse, next_run, runs_between
def test_sunday_seven_and_names():
    assert parse("0 0 * * 7").weekdays == {0}
    assert parse("0 0 * jan-mar sun").months == {1, 2, 3}
def test_range_step_and_list_items():
    assert parse("0-10/5,30 * * * *").minutes == {0, 5, 10, 30}
@pytest.mark.parametrize("bad", ["* * * *", "60 * * * *", "* 24 * * *", "* * 0 * *", "* * * 13 *", "5-1 * * * *",
                                 "*/0 * * * *", "1,,2 * * * *", "* * * * 8", "a * * * *", "5/15 * * * *"])
def test_bad(bad):
    with pytest.raises(ValueError):
        parse(bad)
def test_strictly_after_and_seconds_ignored():
    assert next_run("* * * * *", T(2026, 12, 9, 10, 0, 59)) == T(2026, 12, 9, 10, 1)
    assert next_run("0 10 * * *", T(2026, 12, 9, 10, 0)) == T(2026, 12, 10, 10, 0)
def test_dom_or_dow_when_both_restricted():
    # the 13th OR any Friday: after Wed 2026-12-09 the next is Fri 12-11
    assert next_run("0 0 13 * FRI", T(2026, 12, 9)) == T(2026, 12, 11, 0, 0)
def test_dom_and_dow_when_one_is_star():
    assert next_run("0 0 13 * *", T(2026, 12, 9)) == T(2026, 12, 13, 0, 0)
def test_month_and_year_rollover():
    assert next_run("0 0 1 JAN *", T(2026, 12, 9)) == T(2027, 1, 1, 0, 0)
    assert next_run("0 0 29 2 *", T(2026, 12, 9)) == T(2028, 2, 29, 0, 0)
def test_impossible():
    with pytest.raises(ValueError):
        next_run("0 0 31 2 *", T(2026, 1, 1))
def test_runs_between():
    assert runs_between("0 */6 * * *", T(2026, 12, 9, 0, 0), T(2026, 12, 9, 18, 0)) == [
        T(2026, 12, 9, 6), T(2026, 12, 9, 12), T(2026, 12, 9, 18)]
def test_runs_between_too_many():
    with pytest.raises(ValueError):
        runs_between("* * * * *", T(2026, 12, 9), T(2026, 12, 10))
