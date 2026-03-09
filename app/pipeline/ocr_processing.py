"""OCR processing of slide frames using Tesseract."""
import logging
from pathlib import Path

from config import settings

logger = logging.getLogger("app.pipeline.ocr_processing")


def ocr_frames(frame_paths: list[str]) -> list[str]:
    """
    Run Tesseract OCR on each frame image.

    Returns:
        List of extracted text strings (one per frame, empty string if no text).
    """
    try:
        import pytesseract  # type: ignore[import]
        from PIL import Image  # type: ignore[import]
    except ImportError as exc:
        raise RuntimeError(
            "pytesseract and Pillow are required. Run: pip install pytesseract Pillow"
        ) from exc

    if settings.tesseract_cmd and settings.tesseract_cmd != "tesseract":
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

    results: list[str] = []
    for path in frame_paths:
        try:
            img = Image.open(path)
            text = pytesseract.image_to_string(img, config="--psm 6")
            cleaned = _clean_ocr(text)
            results.append(cleaned)
            logger.debug("OCR %s → %d chars", path, len(cleaned))
        except Exception as exc:
            logger.warning("OCR failed for %s: %s", path, exc)
            results.append("")

    logger.info("OCR complete: %d frames processed", len(results))
    return results


def ocr_single(image_path: str) -> str:
    """Run OCR on a single image; returns the extracted text."""
    out = ocr_frames([image_path])
    return out[0] if out else ""


def _clean_ocr(text: str) -> str:
    """Remove noise lines (very short or only whitespace)."""
    lines = [ln.strip() for ln in text.splitlines()]
    meaningful = [ln for ln in lines if len(ln) > 2]
    return "\n".join(meaningful).strip()
