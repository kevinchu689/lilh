from __future__ import annotations

from pathlib import Path

from wellness.domain.models import FoodEstimate


def analyze_food_photo(image_path: Path) -> FoodEstimate:
    raise NotImplementedError(f"Local vision inference is not wired yet for {image_path}")
