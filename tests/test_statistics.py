import pytest

from app.constants import messages
from app.exceptions.statistics_error import StatisticsError
from app.services.statistics import calculate_statistics

CSV = "date,temperature,humidity\n2026-10-01,21.5,40\n2026-10-02,22.1,38\n2026-10-03,19.8,45\n2026-10-04,23.0,39\n"

@pytest.mark.parametrize(("column", "expected"), [
    ("temperature", {"count": 4, "min": 19.8, "max": 23.0, "mean": 21.6}),
    ("humidity", {"count": 4, "min": 38.0, "max": 45.0, "mean": 40.5}),
])
def test_statistics(column, expected):
    assert calculate_statistics(CSV, column) == expected

@pytest.mark.parametrize(("content", "column", "expected"), [
    ("", "value", messages.EMPTY_FILE),
    ("value\n", "value", messages.NO_DATA),
    (CSV, "pressure", messages.COLUMN_NOT_FOUND.format(column="pressure")),
    ("value\ntext\n", "value", messages.INVALID_VALUE.format(value="text", column="value")),
    ("id,value\n1\n", "value", messages.INVALID_VALUE.format(value=None, column="value")),
])
def test_invalid_csv(content, column, expected):
    with pytest.raises(StatisticsError) as error:
        calculate_statistics(content, column)
    assert str(error.value) == expected

@pytest.mark.parametrize("value", ["NaN", "inf", "+inf", "-inf", "Infinity", "1e309"])
def test_non_finite_values(value):
    with pytest.raises(StatisticsError) as error:
        calculate_statistics(f"value\n{value}\n", "value")
    assert str(error.value) == messages.NON_FINITE_VALUE.format(value=value, column="value")