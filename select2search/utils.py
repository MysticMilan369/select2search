"""Shared utility functions — environment detection, URL encoding, text validation."""

import os
import sys
import tempfile
import urllib.parse
from pathlib import Path

from .logger import get_logger

log = get_logger("utils")

# ── Secure temp directory ────────────────────────────────
# Use a private temp directory instead of predictable /tmp paths.
# Created with mode 0700 — only readable by the current user.
_TEMP_DIR: Path | None = None


def _get_temp_dir() -> Path:
    """Return (and lazily create) the private temp directory in ~/.cache."""
    global _TEMP_DIR
    if _TEMP_DIR is None or not _TEMP_DIR.exists():
        # Use ~/.cache instead of /tmp because GNOME Shell DBus services
        # (like gnome-screenshot) often fail to write to /tmp due to 
        # systemd PrivateTmp or namespace isolation.
        cache_dir = Path(os.path.expanduser("~/.cache/select2search"))
        cache_dir.mkdir(parents=True, exist_ok=True)
        _TEMP_DIR = Path(tempfile.mkdtemp(prefix="tmp_", dir=str(cache_dir)))
        log.debug("Created temp directory: %s", _TEMP_DIR)
    return _TEMP_DIR


def get_screenshot_path() -> Path:
    return _get_temp_dir() / "screenshot.png"


def get_region_path() -> Path:
    return _get_temp_dir() / "region.png"


def get_image_upload_path() -> Path:
    return _get_temp_dir() / "image.png"


# Legacy aliases — kept so unchanged imports still work,
# but now they are functions, not module-level constants.
# Modules that import these directly should use the functions above.
SCREENSHOT_PATH = property(lambda self: get_screenshot_path())
REGION_PATH = property(lambda self: get_region_path())
IMAGE_UPLOAD_PATH = property(lambda self: get_image_upload_path())


# Selection modes
MODE_TEXT = "text"
MODE_IMAGE = "image"


def is_wayland() -> bool:
    """Check if running under a Wayland session."""
    session = os.environ.get("XDG_SESSION_TYPE", "")
    return session == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY"))


def is_gnome() -> bool:
    """Check if running under a GNOME desktop environment."""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    return "gnome" in desktop


def url_encode(text: str) -> str:
    """URL-encode a string for use in search queries."""
    return urllib.parse.quote_plus(text)


def is_text_meaningful(text: str) -> bool:
    """Determine if OCR output is meaningful text vs garbage.

    Returns True if the text contains real words rather than
    random symbols that Tesseract sometimes produces on images.
    """
    if not text or len(text) < 2:
        return False

    char_count = 0
    total_chars = 0
    word_count = 0
    in_word = False

    for ch in text:
        total_chars += 1
        if ch.isalpha():
            char_count += 1
            if not in_word:
                word_count += 1
                in_word = True
        elif ch.isspace():
            in_word = False
        else:
            in_word = False

    # At least 1 word with 2+ alphabetic characters
    if word_count >= 1 and char_count >= 2:
        return True
    # Or 3+ chars with >40% being letters
    if total_chars >= 3 and char_count * 5 > total_chars * 2:
        return True

    return False


def check_single_instance():
    """Temporarily disable instance checking."""
    return


def cleanup_temp_files():
    """Remove the entire private temp directory created during this session."""
    import shutil
    global _TEMP_DIR
    if _TEMP_DIR and _TEMP_DIR.exists():
        try:
            shutil.rmtree(_TEMP_DIR, ignore_errors=True)
            log.debug("Cleaned up temp directory: %s", _TEMP_DIR)
        except OSError:
            pass
        _TEMP_DIR = None