"""Screen capture — multi-backend support for GNOME, wlroots, and X11.

Capture priority on Wayland:
  1. XDG Desktop Portal (org.freedesktop.portal.Screenshot) — standard,
     works on GNOME, KDE, and most modern desktops.
  2. grim — wlroots compositors (Sway, Hyprland, etc.)

On X11:
  1. Gdk.pixbuf_get_from_window() — native, always works.

NOTE: On GNOME Wayland, Gdk.pixbuf_get_from_window() returns a BLACK image
because Wayland's security model prevents apps from reading other windows.
The XDG Portal is the only reliable method on GNOME Wayland.
"""

import os
import shutil
import subprocess
import sys

import gi
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib

import urllib.parse
from .utils import get_screenshot_path, is_wayland, is_gnome
from .logger import get_logger

log = get_logger("capture")

# Check for dbus-python (needed for portal screenshot)
try:
    import dbus
    import dbus.mainloop.glib
    DBUS_AVAILABLE = True
except ImportError:
    DBUS_AVAILABLE = False


def capture_screen() -> GdkPixbuf.Pixbuf:
    """Auto-detect display server and capture the full screen.

    Returns the original (full-brightness) screenshot as a GdkPixbuf.
    """
    if is_wayland():
        log.info("Wayland session detected")
        return _capture_wayland()
    else:
        log.info("X11 session detected, using Gdk for screen capture")
        return _capture_x11()


def create_dimmed_pixbuf(original: GdkPixbuf.Pixbuf) -> GdkPixbuf.Pixbuf:
    """Create a 50% dimmed copy of a pixbuf for the overlay background.

    Uses Cairo compositing for near-instant performance instead of
    iterating over every pixel in Python.
    """
    import cairo

    width = original.get_width()
    height = original.get_height()

    # Create a Cairo surface from the original pixbuf
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(surface)

    # Draw the original pixbuf
    Gdk.cairo_set_source_pixbuf(cr, original, 0, 0)
    cr.paint()

    # Overlay a 50% black layer to dim
    cr.set_source_rgba(0, 0, 0, 0.5)
    cr.rectangle(0, 0, width, height)
    cr.fill()

    # Convert Cairo surface back to GdkPixbuf
    return Gdk.pixbuf_get_from_surface(surface, 0, 0, width, height)


# ── Wayland Capture Chain ────────────────────────────────

def _capture_wayland() -> GdkPixbuf.Pixbuf:
    """Try multiple capture backends in order until one succeeds."""
    errors: list[str] = []

    # 0. GNOME Shell D-Bus (Instant, no prompt)
    if is_gnome():
        log.info("Trying GNOME Shell D-Bus (instant capture)...")
        try:
            return _capture_gnome_dbus()
        except Exception as e:
            errors.append(f"gnome-dbus: {e}")
            log.debug("GNOME D-Bus capture failed: %s", e)

    # 1. grim — instant, no GTK/D-Bus needed, works on wlroots AND GNOME Wayland.
    #    We try this first so the screenshot fires at the exact moment the app
    #    launches (before any GTK window is created), giving an accurate capture.
    if shutil.which("grim"):
        log.info("Trying grim (instant capture)...")
        try:
            return _capture_grim()
        except Exception as e:
            errors.append(f"grim: {e}")
            log.debug("grim capture failed: %s", e)

    # Make sure DBus is initialized WITH the GLib main loop BEFORE creating
    # the SessionBus. This prevents the "D-Bus connections must be attached
    # to a main loop" error if multiple DBus backends are tried.
    if DBUS_AVAILABLE:
        dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)

    # 2. XDG Desktop Portal — standard Wayland capture.
    #    On GNOME Wayland, this will prompt the user with a "Share this screen?"
    #    dialog the first time, which is required by their security model.
    if DBUS_AVAILABLE:
        log.info("Trying XDG Desktop Portal screenshot...")
        try:
            return _capture_portal()
        except Exception as e:
            errors.append(f"Portal: {e}")
            log.debug("Portal capture failed: %s", e)
    else:
        errors.append("Portal: dbus-python not installed")
        log.debug("dbus-python not available, skipping portal")

    # All methods failed
    log.error("All screen capture methods failed:")
    for err in errors:
        log.error("  - %s", err)

    if is_gnome():
        log.error(
            "\nOn GNOME Wayland, the XDG Desktop Portal is required.\n"
            "Make sure these are installed:\n"
            "  sudo dnf install xdg-desktop-portal xdg-desktop-portal-gnome python3-dbus"
        )
    else:
        log.error(
            "\nFor wlroots compositors (Sway/Hyprland), install grim:\n"
            "  sudo dnf install grim"
        )

    sys.exit(1)


def _capture_portal() -> GdkPixbuf.Pixbuf:
    """Capture full screen via the XDG Desktop Portal Screenshot interface.

    This is the standard, sandboxing-aware method that works on GNOME,
    KDE Plasma, and other modern Wayland desktops. It uses D-Bus to
    request a screenshot through the compositor's portal backend.
    """
    bus = dbus.SessionBus()

    # Build the expected response handle path using the D-Bus sender name
    sender = bus.get_unique_name().lstrip(":").replace(".", "_")
    token = "select2search"
    expected_handle = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

    result_holder: dict = {}
    loop = GLib.MainLoop()

    def on_response(response, results):
        result_holder["response"] = int(response)
        result_holder["results"] = dict(results)
        loop.quit()

    # Register the signal handler BEFORE making the portal call
    bus.add_signal_receiver(
        on_response,
        signal_name="Response",
        dbus_interface="org.freedesktop.portal.Request",
        path=expected_handle,
    )

    # Call the portal Screenshot method
    portal = bus.get_object(
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
    )
    iface = dbus.Interface(portal, "org.freedesktop.portal.Screenshot")

    _handle = iface.Screenshot("", {
        "handle_token": dbus.String(token),
        "interactive": dbus.Boolean(False),
    })

    # Timeout after 10 seconds
    timed_out = [False]

    def on_timeout():
        timed_out[0] = True
        loop.quit()
        return False

    GLib.timeout_add_seconds(10, on_timeout)
    loop.run()

    if timed_out[0]:
        raise RuntimeError("Portal screenshot timed out (10s)")

    response_code = result_holder.get("response", -1)
    if response_code == 1:
        raise RuntimeError("Screenshot was cancelled by the user")
    if response_code != 0:
        raise RuntimeError(f"Portal returned error code {response_code}")

    uri = result_holder.get("results", {}).get("uri", "")
    if not uri:
        raise RuntimeError("Portal returned no URI in response")

    # Convert file:// URI to filesystem path
    filepath = str(uri)
    if filepath.startswith("file://"):
        filepath = filepath[7:]
    
    # GNOME returns URL-encoded paths (e.g. %20 for spaces)
    filepath = urllib.parse.unquote(filepath)

    if not os.path.exists(filepath):
        raise RuntimeError(f"Screenshot file not found: {filepath}")

    pixbuf = GdkPixbuf.Pixbuf.new_from_file(filepath)

    # Verify the image has actual content (not all black)
    _verify_pixbuf_content(pixbuf)

    # Clean up the screenshot file (portal saves to ~/Pictures)
    try:
        os.unlink(filepath)
    except OSError:
        pass

    log.info(
        "Captured via XDG Portal (%dx%d)",
        pixbuf.get_width(), pixbuf.get_height(),
    )
    return pixbuf


def _verify_pixbuf_content(pixbuf: GdkPixbuf.Pixbuf):
    """Verify the screenshot has actual visual content (not all black).

    Raises RuntimeError if the image appears to be blank/black.
    """
    pixels = pixbuf.get_pixels()
    # Sample a few hundred bytes from different parts of the image
    sample_size = min(len(pixels), 3000)
    total = sum(pixels[:sample_size])
    if total == 0:
        raise RuntimeError(
            "Screenshot is all black — capture method returned blank content"
        )


def _capture_grim() -> GdkPixbuf.Pixbuf:
    """Capture full screen on Wayland using grim (wlroots compositors)."""
    screenshot_path = get_screenshot_path()

    result = subprocess.run(
        ["grim", str(screenshot_path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip()
        raise RuntimeError(stderr or f"grim exited with code {result.returncode}")

    pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(screenshot_path))
    screenshot_path.unlink(missing_ok=True)

    log.info("Captured via grim (%dx%d)", pixbuf.get_width(), pixbuf.get_height())
    return pixbuf

def _capture_gnome_dbus() -> GdkPixbuf.Pixbuf:
    """Capture full screen on Wayland using GNOME Shell D-Bus API.
    This avoids the XDG portal 'Share this screen?' prompt.
    """
    screenshot_path = get_screenshot_path()

    result = subprocess.run(
        ["gdbus", "call", "--session",
         "--dest", "org.gnome.Shell.Screenshot",
         "--object-path", "/org/gnome/Shell/Screenshot",
         "--method", "org.gnome.Shell.Screenshot.Screenshot",
         "false", "false", str(screenshot_path)],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        stderr = result.stderr.strip()
        raise RuntimeError(stderr or f"gdbus exited with code {result.returncode}")

    if not screenshot_path.exists():
        raise RuntimeError("GNOME screenshot D-Bus succeeded but no file created")

    pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(screenshot_path))
    screenshot_path.unlink(missing_ok=True)

    log.info("Captured via GNOME D-Bus (%dx%d)", pixbuf.get_width(), pixbuf.get_height())
    return pixbuf


# ── X11 Capture ──────────────────────────────────────────

def _capture_x11() -> GdkPixbuf.Pixbuf:
    """Capture full screen using native Gdk (X11 only, NOT Wayland)."""
    display = Gdk.Display.get_default()
    if display is None:
        raise RuntimeError("No display available")

    screen = Gdk.Screen.get_default()
    if screen is None:
        raise RuntimeError("No default screen")

    root_window = screen.get_root_window()
    width = screen.get_width()
    height = screen.get_height()

    pixbuf = Gdk.pixbuf_get_from_window(root_window, 0, 0, width, height)
    if not pixbuf:
        raise RuntimeError("Gdk.pixbuf_get_from_window returned None")

    # Verify it's not a black image (can happen on some configurations)
    _verify_pixbuf_content(pixbuf)

    log.info("Captured via Gdk (%dx%d)", width, height)
    return pixbuf
