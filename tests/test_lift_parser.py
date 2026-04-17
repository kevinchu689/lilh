from __future__ import annotations

import pytest

from wellness.domain.parsers.lift_parser import parse_lift_notation


def test_parse_lift_notation_builds_each_set() -> None:
    parsed = parse_lift_notation("BenchPress 3x8 @60kg")

    assert len(parsed) == 3
    assert parsed[0].exercise == "BenchPress"
    assert parsed[0].set_index == 1
    assert parsed[2].set_index == 3
    assert parsed[0].reps == 8
    assert parsed[0].weight_kg == 60.0


def test_parse_lift_notation_rejects_invalid_input() -> None:
    with pytest.raises(ValueError):
        parse_lift_notation("bad input")
