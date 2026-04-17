from __future__ import annotations

from pathlib import Path

from wellness.domain.models import InBodyOCRResult


def run_inbody_ocr(image_path: Path) -> InBodyOCRResult:
    raise NotImplementedError(f"InBody OCR is not wired yet for {image_path}")
