"""Entry point — python -m select2search"""

import sys
import signal
import time

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

from . import VERSION
from .logger import setup_logging, get_logger
from .utils import check_single_instance, cleanup_temp_files
from .capture import capture_screen
from .overlay import OverlayWindow
from .settings import SettingsWindow


def main():
    """Main entry point for select2search."""
    GLib.set_prgname("select2search")
    GLib.set_application_name("Select2Search")
    
    args = sys.argv[1:]

    if "-v" in args or "--version" in args:
        print(f"select2search version {VERSION}")
        sys.exit(0)

    if "--settings" in args or "-s" in args:
        Gtk.init(sys.argv[:1])
        sw = SettingsWindow()
        Gtk.main()
        sys.exit(0)

    verbose = "--verbose" in args or "-d" in args
    quiet   = "--quiet"   in args or "-q" in args

    if "--help" in args or "-h" in args:
        print(
            f"select2search {VERSION}\n\n"
            "Usage: select2search [OPTIONS]\n\n"
            "  (no args)       Show capture prompt\n"
            "  --settings, -s  Open settings window\n"
            "  --version, -v   Print version\n"
            "  --verbose, -d   Debug logging\n"
            "  --quiet,   -q   Suppress info logs\n"
            "  --help,    -h   This message"
        )
        sys.exit(0)

    setup_logging(verbose=verbose, quiet=quiet)
    log = get_logger("main")
    check_single_instance()

    try:
        Gtk.init(sys.argv[:1])
        signal.signal(signal.SIGINT, lambda *_: Gtk.main_quit())

        # ── Instant Capture ──────────────────────────────────────────────────
        # Since we injected our permission into the XDG portal, we no longer
        # need a 'Ready' click to bypass Wayland focus restrictions.
        log.info("Capturing screen instantly...")
        try:
            pixbuf = capture_screen()
        except Exception as e:
            log.error("Screen capture failed: %s", e)
            sys.exit(1)

        log.info("Screen captured successfully — showing overlay")
        global _ACTIVE_OVERLAY
        _ACTIVE_OVERLAY = OverlayWindow(pixbuf)

        Gtk.main()

    except KeyboardInterrupt:
        log.info("Interrupted")
    except Exception as e:
        log.error("Fatal error: %s", e)
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)
    finally:
        cleanup_temp_files()
        log.info("Done.")

if __name__ == "__main__":
    _ACTIVE_OVERLAY = None
    main()
