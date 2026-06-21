"""OCR module — extracts text from a selected region using Tesseract."""

import subprocess

import gi
gi.require_version("Gdk", "3.0")
from gi.repository import GdkPixbuf

from .utils import get_region_path
from .logger import get_logger

log = get_logger("ocr")

# Optional dependency — OCR is disabled gracefully if missing
try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    log.warning(
        "pytesseract or Pillow not found. OCR (text mode) will be disabled. "
        "Install with: pip install pytesseract Pillow"
    )
    OCR_AVAILABLE = False


def _detect_tesseract_languages() -> list[str]:
    """Query Tesseract for installed language packs.

    Returns a list of available language codes (e.g. ['eng', 'ara']).
    """
    if not OCR_AVAILABLE:
        return []

    try:
        result = subprocess.run(
            ["tesseract", "--list-langs"],
            capture_output=True, text=True, timeout=5,
        )
        # Output format: first line is a header, rest are language codes
        langs = [
            line.strip()
            for line in result.stdout.strip().splitlines()[1:]
            if line.strip()
        ]
        log.debug("Tesseract languages available: %s", langs)
        return langs
    except Exception as e:
        log.debug("Could not detect Tesseract languages: %s", e)
        return ["eng"]  # Safe default


# Detect available languages once at import time
_AVAILABLE_LANGS = _detect_tesseract_languages()


def _build_lang_string() -> str:
    """Build the best Tesseract language string from available languages.

    Prefers multi-language detection if multiple packs are installed.
    """
    if not _AVAILABLE_LANGS:
        return "eng"

    # Preferred order: combine all available, with eng first
    preferred = []
    if "eng" in _AVAILABLE_LANGS:
        preferred.append("eng")
    # Add other common languages if available
    for lang in _AVAILABLE_LANGS:
        if lang not in preferred and lang != "osd":
            preferred.append(lang)

    # Tesseract performs best with 1-3 languages
    return "+".join(preferred[:3])


def extract_text_from_region(
    pixbuf: GdkPixbuf.Pixbuf,
    x: int, y: int, w: int, h: int,
) -> str | None:
    """Run Tesseract OCR on a rectangular region of the screenshot.

    Auto-detects available language packs and uses the best combination.
    Returns stripped text or None if nothing meaningful was detected.
    """
    if not OCR_AVAILABLE:
        return None
    if w <= 0 or h <= 0:
        return None

    region_path = get_region_path()

    # Crop the region from the full screenshot
    region = GdkPixbuf.Pixbuf.new(
        GdkPixbuf.Colorspace.RGB,
        pixbuf.get_has_alpha(),
        8, w, h,
    )
    pixbuf.copy_area(x, y, w, h, region, 0, 0)

    # Save to temp file for pytesseract
    region.savev(str(region_path), "png", [], [])

    try:
        text = _run_tesseract(str(region_path))
        return text.strip() if text and text.strip() else None
    except Exception as e:
        log.error("OCR error: %s", e)
        return None
    finally:
        region_path.unlink(missing_ok=True)


def _run_tesseract(image_path: str) -> str | None:
    """Run Tesseract with auto-detected language configuration."""
    img = Image.open(image_path)

    # Try multi-language with available packs, then fall back to English only
    lang_string = _build_lang_string()
    attempts = [lang_string]
    if "+" in lang_string:
        # Also try English-only as fallback
        attempts.append("eng")

    for lang in attempts:
        try:
            log.debug("Running Tesseract with lang=%s", lang)
            return pytesseract.image_to_string(img, lang=lang, config="--psm 3")
        except pytesseract.TesseractError as e:
            log.debug("Tesseract failed with lang=%s: %s", lang, e)
            continue

    return None
