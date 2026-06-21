"""Clipboard support — Wayland (wl-copy) and X11 (xclip)."""

import subprocess

from .utils import is_wayland
from .logger import get_logger

log = get_logger("clipboard")


def copy_to_clipboard(text: str) -> bool:
    """Copy text to the system clipboard.

    Uses wl-copy on Wayland, xclip on X11.
    Returns True on success, False on failure.
    """
    cmd = ["wl-copy"] if is_wayland() else ["xclip", "-selection", "clipboard"]

    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        proc.communicate(input=text.encode("utf-8"))
        log.info("Text copied to clipboard: %s", text)
        return True
    except FileNotFoundError:
        tool = cmd[0]
        log.error(
            "Failed to copy: '%s' not found. "
            "Install with: sudo dnf install %s",
            tool,
            "wl-clipboard" if is_wayland() else "xclip",
        )
        return False

def copy_image_to_clipboard(image_path: str) -> bool:
    """Copy an image file to the system clipboard."""
    cmd = (
        ["wl-copy", "-t", "image/png"]
        if is_wayland()
        else ["xclip", "-selection", "clipboard", "-t", "image/png", "-i"]
    )
    
    try:
        with open(image_path, "rb") as f:
            proc = subprocess.Popen(
                cmd,
                stdin=f,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            proc.communicate()
        log.info("Image copied to clipboard: %s", image_path)
        return True
    except FileNotFoundError:
        tool = cmd[0]
        log.error("Failed to copy image: '%s' not found.", tool)
        return False
