"""Search & Translate operations."""

import os
import re
import select
import socket
import subprocess
import time
import webbrowser

import gi
gi.require_version("Gdk", "3.0")
from gi.repository import GdkPixbuf

from .utils import get_image_upload_path, url_encode
from .logger import get_logger

log = get_logger("search")

# ── track child processes so we can kill them all on exit ──────────────────────
_child_procs: list[subprocess.Popen] = []


def _open_url(url: str):
    """Open a URL in the default browser."""
    try:
        p = subprocess.Popen(
            ["xdg-open", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _child_procs.append(p)
        return
    except FileNotFoundError:
        pass
    webbrowser.open(url)


def cleanup_all_processes():
    """Terminate every child process started by this module (call on app exit)."""
    for p in _child_procs:
        try:
            p.terminate()
        except Exception:
            pass
    _child_procs.clear()


# ── Text search ────────────────────────────────────────────────────────────────

def search_text(query: str):
    """Open Google Search in the default browser."""
    url = f"https://www.google.com/search?q={url_encode(query)}"
    _open_url(url)
    log.info("Opened Google Search for: %s", query)


# ── Google Lens ────────────────────────────────────────────────────────────────

def search_image_lens_tunnel(image_path: str) -> bool:
    """Upload image via a temporary SSH reverse-tunnel to serveo.net.

    Returns True if the tunnel was established and Lens was opened,
    False on failure (caller should fall back to clipboard mode).
    """
    log.info("Starting local HTTP server + SSH tunnel for Lens search...")

    # Pick a free port
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("", 0))
    port = s.getsockname()[1]
    s.close()

    img_dir  = os.path.dirname(image_path)
    img_name = os.path.basename(image_path)

    # Local HTTP server
    server_proc = subprocess.Popen(
        ["python3", "-m", "http.server", str(port)],
        cwd=img_dir,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _child_procs.append(server_proc)

    # SSH tunnel
    tunnel_proc = subprocess.Popen(
        [
            "ssh", "-o", "StrictHostKeyChecking=no",
            "-o", "ConnectTimeout=8",
            "-R", f"80:localhost:{port}", "serveo.net",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    _child_procs.append(tunnel_proc)

    # Wait for the HTTPS URL in serveo's output
    public_url = None
    deadline = time.time() + 12
    while time.time() < deadline:
        reads, _, _ = select.select([tunnel_proc.stdout], [], [], 1.0)
        if tunnel_proc.stdout in reads:
            line = tunnel_proc.stdout.readline()
            if not line:
                break
            m = re.search(r"https://[^\s]+", line)
            if m:
                public_url = m.group(0)
                break

    if not public_url:
        log.error("Could not establish SSH tunnel to serveo.net")
        server_proc.terminate()
        tunnel_proc.terminate()
        return False

    full_image_url = f"{public_url}/{img_name}"
    lens_url = f"https://lens.google.com/uploadbyurl?url={url_encode(full_image_url)}"
    log.info("Lens URL via tunnel: %s", lens_url)
    _open_url(lens_url)

    # Keep the server alive long enough for Lens to fetch the image
    def _delayed_cleanup():
        time.sleep(8)
        server_proc.terminate()
        tunnel_proc.terminate()

    import threading
    t = threading.Thread(target=_delayed_cleanup, daemon=True)
    t.start()

    return True


def search_image_lens_clipboard(image_path: str):
    """Copy image to clipboard and open Google Lens for manual paste."""
    from .clipboard import copy_image_to_clipboard
    copy_image_to_clipboard(image_path)
    _open_url("https://lens.google.com")
    log.info("Image copied to clipboard; opened Google Lens (manual paste)")


def search_image_lens(image_path: str, use_tunnel: bool = True) -> bool:
    """Route Lens search to tunnel or clipboard mode based on settings.

    Returns True if tunnel succeeded (or clipboard was used as intended),
    False if tunnel was requested but failed.
    """
    if use_tunnel:
        success = search_image_lens_tunnel(image_path)
        if not success:
            # Fallback to clipboard so the user can still search
            log.warning("Tunnel failed — falling back to clipboard mode")
            search_image_lens_clipboard(image_path)
            return False
        return True
    else:
        search_image_lens_clipboard(image_path)
        return True


# ── Translate ──────────────────────────────────────────────────────────────────

def open_translate(text: str, lang: str = "en"):
    """Open Google Translate in browser with text pre-filled."""
    url = f"https://translate.google.com/?sl=auto&tl={lang}&text={url_encode(text)}"
    _open_url(url)
    log.info("Opened Google Translate for: %s", text)


def translate_text_live(text: str, target_lang: str = "en") -> str | None:
    """Translate text using Google Translate's public API."""
    try:
        import requests
    except ImportError:
        log.warning("requests not installed — live translation unavailable")
        return None

    url = (
        f"https://translate.googleapis.com/translate_a/single"
        f"?client=gtx&sl=auto&tl={target_lang}&dt=t&q={url_encode(text)}"
    )
    try:
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            data = r.json()
            return "".join(sentence[0] for sentence in data[0])
    except Exception as exc:
        log.error("Live translation failed: %s", exc)
    return None
