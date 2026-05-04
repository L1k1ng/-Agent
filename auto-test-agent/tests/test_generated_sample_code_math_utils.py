from __future__ import annotations

import pytest
import sample_code.math_utils as target


def test_module_imports_successfully():
    assert target is not None

def test_add_adds_numbers():
    assert target.add(2, 3) == 5
    assert target.add(-1, 1) == 0

def test_divide_divides_numbers():
    assert target.divide(10, 2) == 5
    assert target.divide(-9, 3) == -3

def test_divide_raises_on_zero_denominator():
    with pytest.raises(ValueError):
        target.divide(1, 0)

def test_clamp_returns_value_inside_bounds():
    assert target.clamp(5, 0, 10) == 5

def test_clamp_returns_minimum_when_value_too_low():
    assert target.clamp(-1, 0, 10) == 0

def test_clamp_returns_maximum_when_value_too_high():
    assert target.clamp(11, 0, 10) == 10

def test_clamp_raises_when_minimum_greater_than_maximum():
    with pytest.raises(ValueError):
        target.clamp(5, 10, 0)

def test_is_even_boolean_cases():
    assert target.is_even(2) is True
    assert target.is_even(3) is False
