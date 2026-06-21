"""GTK3 fullscreen overlay — selection UI, buttons, and keyboard shortcuts."""

import math
import re

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango, PangoCairo

from .utils import MODE_TEXT, MODE_IMAGE, is_text_meaningful
from .capture import create_dimmed_pixbuf
from .ocr import extract_text_from_region, OCR_AVAILABLE
from .search import search_text, open_translate, translate_text_live
from .clipboard import copy_to_clipboard
from .logger import get_logger

log = get_logger("overlay")


# ── CSS Theme ─────────────────────────────────────────────
# Only style widgets that float *over* the screenshot (no window backgrounds).

_CSS = """
/* ── Overlay action buttons ───────────────────────────── */
.overlay-button {
    background: rgba(20, 20, 20, 0.82);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-radius: 10px;
    padding: 10px 22px;
    font-size: 14px;
    font-weight: 500;
    letter-spacing: 0.3px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.55);
}
.overlay-button:hover {
    background: rgba(55, 55, 60, 0.95);
    border-color: rgba(255,255,255,0.38);
    box-shadow: 0 6px 24px rgba(0,0,0,0.65);
}
.overlay-button:active { background: rgba(80,82,92,0.98); }

/* ── Accent (primary action) button ──────────────────── */
.accent-button {
    background: rgba(37, 99, 235, 0.92);
    color: #ffffff;
    border: 1px solid rgba(96, 165, 250, 0.45);
    border-radius: 10px;
    padding: 10px 22px;
    font-size: 14px;
    font-weight: 600;
    letter-spacing: 0.3px;
    box-shadow: 0 4px 18px rgba(37,99,235,0.45);
}
.accent-button:hover {
    background: rgba(59, 130, 246, 0.98);
    box-shadow: 0 6px 24px rgba(59,130,246,0.55);
}
.accent-button:active { background: rgba(29,78,216,0.98); }

/* ── Translate (green) button ────────────────────────── */
.translate-button {
    background: rgba(20, 20, 20, 0.82);
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-radius: 10px;
    padding: 10px 22px;
    font-size: 14px;
    font-weight: 500;
    box-shadow: 0 4px 16px rgba(0,0,0,0.55);
}
.translate-button:hover {
    background: rgba(22, 163, 74, 0.92);
    border-color: rgba(134, 239, 172, 0.5);
    box-shadow: 0 6px 24px rgba(22,163,74,0.45);
}

/* ── Link popup buttons ──────────────────────────────── */
.link-button {
    background: rgba(15, 25, 50, 0.90);
    border: 1px solid rgba(96, 165, 250, 0.40);
    border-radius: 8px;
    color: #bfdbfe;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 400;
}
.link-button:hover {
    background: rgba(30, 64, 175, 0.90);
    border-color: rgba(147, 197, 253, 0.65);
}

/* ── Combined Exit button ────────────────────────────── */
.exit-button-combined {
    background: rgba(20, 20, 25, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-radius: 10px;
    padding: 10px 20px;
    font-size: 14px;
    font-weight: 600;
    color: #e5e7eb;
    box-shadow: 0 4px 14px rgba(0,0,0,0.55);
}
.exit-button-combined:hover {
    background: rgba(60, 60, 65, 0.92);
    border-color: rgba(255, 255, 255, 0.40);
    color: #ffffff;
    box-shadow: 0 6px 18px rgba(0,0,0,0.60);
}

/* ── Hint / toast label ──────────────────────────────── */
.hint-label {
    color: #f3f4f6;
    font-size: 15px;
    font-weight: 500;
    letter-spacing: 0.2px;
    background: rgba(12, 12, 15, 0.88);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 10px;
    padding: 12px 24px;
    box-shadow: 0 6px 22px rgba(0,0,0,0.60);
}

/* ── Text result popup ───────────────────────────────── */
.text-popup {
    background: rgba(12, 12, 16, 0.92);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 8px;
    padding: 4px;
    box-shadow: 0 8px 28px rgba(0,0,0,0.60);
}
.text-popup textview {
    background-color: transparent;
}
.text-popup textview text {
    background-color: transparent;
    color: #f9fafb;
    font-size: 15px;
}

/* ── Language combo ──────────────────────────────────── */
.lang-combo {
    background: rgba(20, 20, 20, 0.82);
    color: #ffffff;
    border: 1px solid rgba(255,255,255,0.20);
    border-radius: 10px;
}
"""


class OverlayWindow:
    """Full-screen overlay — selection, OCR, Lens upload, translate, link detection."""

    def __init__(self, original_pixbuf: GdkPixbuf.Pixbuf):
        self.original = original_pixbuf
        self.dimmed = create_dimmed_pixbuf(original_pixbuf)

        # Selection state
        self.start_x = 0
        self.start_y = 0
        self.end_x = 0
        self.end_y = 0
        self.selecting = False
        self.selection_done = False
        self.force_image_mode = False

        # Detection results
        self.mode = MODE_IMAGE
        self.detected_text = None
        self.detected_links = []
        self.in_text_mode = False

        # Apply CSS
        css_provider = Gtk.CssProvider()
        css_provider.load_from_data(_CSS.encode("utf-8"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        self._build_ui()

    # ── UI Construction ──────────────────────────────────

    def _build_ui(self):
        self.window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.window.set_decorated(False)
        self.window.set_app_paintable(True)

        display = Gdk.Display.get_default()
        crosshair = Gdk.Cursor.new_from_name(display, "crosshair")

        def _on_realize(w):
            w.get_window().set_cursor(crosshair)
            # Fullscreen AFTER the window is realized so Wayland honors it
            w.fullscreen()

        self.window.connect("realize", _on_realize)

        overlay = Gtk.Overlay()
        self.window.add(overlay)

        # Canvas
        self.drawing_area = Gtk.DrawingArea()
        overlay.add(self.drawing_area)

        # ── Top-center Exit button (always visible) ──────
        exit_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        exit_box.set_halign(Gtk.Align.CENTER)
        exit_box.set_valign(Gtk.Align.START)
        exit_box.set_margin_top(14)

        self.exit_button = Gtk.Button(label="✕  Cancel (ESC)")
        self.exit_button.get_style_context().add_class("exit-button-combined")
        self.exit_button.connect("clicked", self._quit_clean)
        exit_box.pack_start(self.exit_button, False, False, 0)

        overlay.add_overlay(exit_box)
        overlay.set_overlay_pass_through(exit_box, False)

        self.hint_label = Gtk.Label(
            label="  Click and drag to select a region  ·  Ctrl+drag for image mode  "
        )
        self.hint_label.get_style_context().add_class("hint-label")
        self.hint_label.set_halign(Gtk.Align.CENTER)
        self.hint_label.set_valign(Gtk.Align.START)
        self.hint_label.set_margin_top(76)  # below exit box
        overlay.add_overlay(self.hint_label)
        overlay.set_overlay_pass_through(self.hint_label, True)

        # ── Bottom action button bar ──────────────────────
        self.button_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.button_box.set_halign(Gtk.Align.CENTER)
        self.button_box.set_valign(Gtk.Align.END)
        self.button_box.set_margin_bottom(40)
        overlay.add_overlay(self.button_box)

        def _make_btn(label, style_class):
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("overlay-button")
            btn.get_style_context().add_class(style_class)
            self.button_box.pack_start(btn, False, False, 0)
            btn.set_visible(False)
            return btn

        # Normal mode
        self.lens_button       = _make_btn("Lens Search",  "accent-button")
        self.copy_image_button = _make_btn("Copy Image",   "overlay-button")
        self.save_crop_button  = _make_btn("Save Crop",    "overlay-button")
        self.save_full_button  = _make_btn("Save Full",    "overlay-button")
        self.text_mode_button  = _make_btn("Select Text",  "overlay-button")

        # Text mode
        self.back_button      = _make_btn("Back",          "overlay-button")
        self.copy_button      = _make_btn("Copy",          "accent-button")

        # Language selector + translate button (text mode)
        from .settings import load_config as _load_cfg
        _saved_lang = _load_cfg().get("translate_lang", "ne")
        
        _lang_map = {
            "ne": "Nepali", "en": "English", "hi": "Hindi",
            "zh": "Chinese", "ja": "Japanese", "ko": "Korean",
            "fr": "French", "de": "German", "es": "Spanish"
        }
        _lang_name = _lang_map.get(_saved_lang, _saved_lang.upper())

        self.lang_combo = Gtk.ComboBoxText()
        self.lang_combo.append(_saved_lang, _lang_name)
        self.lang_combo.append("other", "Other…")
        self.lang_combo.set_active_id(_saved_lang)
        
        self.lang_combo.get_style_context().add_class("lang-combo")
        self.button_box.pack_start(self.lang_combo, False, False, 0)
        self.lang_combo.set_visible(False)

        self.translate_live_button = _make_btn("Translate", "translate-button")
        self.text_search_button    = _make_btn("Search",    "accent-button")

        # ── Floating link-popup layer ─────────────────────
        self.links_popup_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.links_popup_box.set_halign(Gtk.Align.START)
        self.links_popup_box.set_valign(Gtk.Align.START)
        overlay.add_overlay(self.links_popup_box)
        self.links_popup_box.set_visible(False)

        # ── Text popup over selection ─────────────────────
        self.text_view = Gtk.TextView()
        self.text_view.set_editable(False)
        self.text_view.set_cursor_visible(False)
        self.text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)

        self.scrolled = Gtk.ScrolledWindow()
        self.scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.scrolled.add(self.text_view)

        self.text_popup_box = Gtk.Box()
        self.text_popup_box.get_style_context().add_class("text-popup")
        self.text_popup_box.pack_start(self.scrolled, True, True, 0)
        self.text_popup_box.set_halign(Gtk.Align.START)
        self.text_popup_box.set_valign(Gtk.Align.START)
        overlay.add_overlay(self.text_popup_box)
        self.text_popup_box.set_visible(False)

        # ── Events ───────────────────────────────────────
        self.drawing_area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.window.connect("destroy", lambda _w: self._quit_clean())
        self.window.connect("key-press-event", self._on_key_press)
        self.drawing_area.connect("draw", self._on_draw)
        self.drawing_area.connect("button-press-event", self._on_button_press)
        self.drawing_area.connect("button-release-event", self._on_button_release)
        self.drawing_area.connect("motion-notify-event", self._on_motion_notify)

        self.lens_button.connect("clicked", self._on_lens_clicked)
        self.copy_image_button.connect("clicked", self._on_copy_image_clicked)
        self.save_crop_button.connect("clicked", self._on_save_crop_clicked)
        self.save_full_button.connect("clicked", self._on_save_full_clicked)
        self.text_mode_button.connect("clicked", self._on_text_mode_clicked)
        self.back_button.connect("clicked", self._on_back_clicked)
        self.copy_button.connect("clicked", self._on_copy_clicked)
        self.translate_live_button.connect("clicked", self._on_translate_live_clicked)
        self.text_search_button.connect("clicked", self._on_text_search_clicked)

        self.window.show_all()
        self.window.present()
        self.window.set_keep_above(True)
        self._hide_all_action_buttons()
        self.text_popup_box.set_visible(False)
        self.links_popup_box.set_visible(False)
        # Give focus to the drawing area so any stale keyboard events
        # (e.g. Enter from the ready-dialog) don't land on action buttons
        self.drawing_area.set_can_focus(True)
        self.drawing_area.grab_focus()
        self.drawing_area.queue_draw()

    # ── Button visibility helpers ─────────────────────────

    def _hide_all_action_buttons(self):
        for w in list(self.button_box.get_children()):
            w.set_visible(False)

    def _show_normal_mode_buttons(self):
        self._hide_all_action_buttons()
        self.lens_button.set_visible(True)
        self.copy_image_button.set_visible(True)
        self.save_crop_button.set_visible(True)
        self.save_full_button.set_visible(True)
        if self.mode == MODE_TEXT and self.detected_text:
            self.text_mode_button.set_visible(True)

    def _show_text_mode_buttons(self):
        self._hide_all_action_buttons()
        self.back_button.set_visible(True)
        self.copy_button.set_visible(True)
        self.lang_combo.set_visible(True)
        self.translate_live_button.set_visible(True)
        self.text_search_button.set_visible(True)

    # ── Drawing ──────────────────────────────────────────

    def _on_draw(self, widget, cr):
        Gdk.cairo_set_source_pixbuf(cr, self.dimmed, 0, 0)
        cr.paint()

        if not (self.selecting or self.selection_done):
            return False

        x, y, w, h = self._get_selection_rect()
        if w <= 0 or h <= 0:
            return False

        # Bright selected region
        cr.save()
        cr.rectangle(x, y, w, h)
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, self.original, 0, 0)
        cr.paint()
        cr.restore()

        # Border colour
        if self.selection_done:
            if self.mode == MODE_TEXT:
                cr.set_source_rgb(0.2, 0.6, 1.0)
            else:
                cr.set_source_rgb(1.0, 0.4, 0.2)
        else:
            cr.set_source_rgba(0.3, 0.7, 1.0, 0.8)

        cr.set_line_width(2.5)
        radius = 6
        self._rounded_rect(cr, x, y, w, h, radius)
        cr.stroke()

        # Outer glow
        if self.selection_done:
            if self.mode == MODE_TEXT:
                cr.set_source_rgba(0.2, 0.6, 1.0, 0.15)
            else:
                cr.set_source_rgba(1.0, 0.4, 0.2, 0.15)
            cr.set_line_width(8)
            self._rounded_rect(cr, x - 2, y - 2, w + 4, h + 4, radius + 2)
            cr.stroke()

        # Image mode label
        if self.selection_done and self.mode == MODE_IMAGE:
            self._draw_image_label(cr, x, y, w, h)

        return False

    def _draw_image_label(self, cr, x, y, w, h):
        label_y = (y - 38) if y > 50 else (y + h + 12)
        label = "📷  Lens Search"
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription.from_string("Sans Bold 13"))
        layout.set_text(label, -1)
        lw, lh = layout.get_pixel_size()
        pw, ph = lw + 24, lh + 14
        px = x + (w - pw) // 2
        cr.set_source_rgba(1.0, 0.35, 0.15, 0.92)
        self._rounded_rect(cr, px, label_y, pw, ph, 10)
        cr.fill()
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.move_to(px + 12, label_y + 7)
        PangoCairo.show_layout(cr, layout)

    @staticmethod
    def _rounded_rect(cr, x, y, w, h, r):
        cr.new_sub_path()
        cr.arc(x + w - r, y + r,     r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0,            math.pi / 2)
        cr.arc(x + r,     y + h - r, r, math.pi / 2,  math.pi)
        cr.arc(x + r,     y + r,     r, math.pi,       3 * math.pi / 2)
        cr.close_path()

    # ── Mouse Events ─────────────────────────────────────

    def _on_button_press(self, widget, event):
        if event.button == 1:
            self.start_x = int(event.x)
            self.start_y = int(event.y)
            self.end_x = int(event.x)
            self.end_y = int(event.y)
            self.selecting = True
            self.selection_done = False
            self.in_text_mode = False
            self.detected_text = None
            self.detected_links = []
            self.force_image_mode = bool(event.state & Gdk.ModifierType.CONTROL_MASK)

            self.hint_label.set_visible(False)
            self._hide_all_action_buttons()
            self.text_popup_box.set_visible(False)
            self.links_popup_box.set_visible(False)
            widget.queue_draw()
        return True

    def _on_button_release(self, widget, event):
        if event.button != 1 or not self.selecting:
            return True

        self.end_x = int(event.x)
        self.end_y = int(event.y)
        self.selecting = False
        self.selection_done = True

        x, y, w, h = self._get_selection_rect()
        if w < 10 or h < 10:
            self.selection_done = False
            self.hint_label.set_visible(True)
            widget.queue_draw()
            return True

        # ── QR / barcode detection ───────────────────────
        try:
            import pyzbar.pyzbar as pyzbar
            from PIL import Image

            region = GdkPixbuf.Pixbuf.new(
                GdkPixbuf.Colorspace.RGB,
                self.original.get_has_alpha(),
                8, w, h,
            )
            self.original.copy_area(x, y, w, h, region, 0, 0)

            has_alpha = region.get_has_alpha()
            rowstride = region.get_rowstride()
            pixels = region.get_pixels()
            mode = "RGBA" if has_alpha else "RGB"
            pil_image = Image.frombuffer(mode, (w, h), pixels, "raw", mode, rowstride, 1)

            decoded = pyzbar.decode(pil_image)
            for obj in decoded:
                data = obj.data.decode("utf-8").strip()
                urls = re.findall(r"https?://[^\s]+|www\.[^\s]+", data)
                if urls:
                    for u in urls:
                        if not u.startswith("http"):
                            u = "http://" + u
                        if u not in self.detected_links:
                            self.detected_links.append(u)
                else:
                    # Plain text QR
                    self.detected_text = (self.detected_text or "") + data + "\n"
        except Exception as e:
            log.debug("QR detection skipped: %s", e)

        # ── OCR ───────────────────────────────────────────
        if not self.force_image_mode and OCR_AVAILABLE:
            text = extract_text_from_region(self.original, x, y, w, h)
            if text and is_text_meaningful(text):
                self.detected_text = (self.detected_text or "") + text
                self.mode = MODE_TEXT

                # Extract URLs from OCR text
                raw_urls = re.findall(
                    r"https?://[^\s]+|www\.[^\s]+", text
                )
                for u in raw_urls:
                    u = u.rstrip(".,;:\"'()[]{}")
                    if not u.startswith("http"):
                        u = "http://" + u
                    if u not in self.detected_links:
                        self.detected_links.append(u)
            else:
                self.mode = MODE_IMAGE if not self.detected_text else MODE_TEXT
        else:
            self.mode = MODE_IMAGE if not self.detected_text else MODE_TEXT

        widget.queue_draw()
        self._show_normal_mode_buttons()

        # ── Link popup buttons just below the selection ───
        for child in self.links_popup_box.get_children():
            self.links_popup_box.remove(child)

        if self.detected_links:
            for link in self.detected_links:
                truncated = link if len(link) <= 60 else link[:57] + "…"
                btn = Gtk.Button(label=f"🔗  {truncated}")
                btn.get_style_context().add_class("overlay-button")
                btn.get_style_context().add_class("link-button")
                btn.connect("clicked", self._on_link_button_clicked, link)
                self.links_popup_box.pack_start(btn, False, False, 0)

            self.links_popup_box.show_all()

            # Position: centred below (or above) selection
            req = self.links_popup_box.get_preferred_size()[0]
            pw, ph = req.width, req.height
            px = x + (w - pw) // 2
            screen_w = self.window.get_screen().get_width()
            screen_h = self.window.get_screen().get_height()
            px = max(10, min(px, screen_w - pw - 10))

            popup_y = y + h + 12
            if popup_y + ph > screen_h - 60:   # would go off-screen bottom
                popup_y = max(10, y - ph - 12)

            self.links_popup_box.set_margin_start(px)
            self.links_popup_box.set_margin_top(popup_y)

        return True

    def _on_motion_notify(self, widget, event):
        if self.selecting:
            self.end_x = int(event.x)
            self.end_y = int(event.y)
            widget.queue_draw()
        return True

    # ── Keyboard Events ──────────────────────────────────

    def _on_key_press(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self._quit_clean()
            return True

        # Ctrl+C → copy text
        if (event.state & Gdk.ModifierType.CONTROL_MASK
                and event.keyval in (Gdk.KEY_c, Gdk.KEY_C)):
            if self.detected_text and self.in_text_mode:
                bounds = self.text_view.get_buffer().get_selection_bounds()
                text_to_copy = (
                    self.text_view.get_buffer().get_text(bounds[0], bounds[1], True)
                    if bounds else self.detected_text
                )
                copy_to_clipboard(text_to_copy)
                return True

        # Enter → trigger action
        if event.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.selection_done:
                if self.in_text_mode:
                    self._on_text_search_clicked(None)
                else:
                    self._on_lens_clicked(None)
            return True

        return False

    # ── Button Callbacks ─────────────────────────────────

    def _trigger_browser_action(self, action_func, message="  Opening in browser...  "):
        """Show a message, then hide the overlay and open the browser."""
        self.hint_label.set_text(message)
        self.hint_label.set_visible(True)
        self._hide_all_action_buttons()
        self.text_popup_box.set_visible(False)
        self.links_popup_box.set_visible(False)
        
        # Process events to show the label
        while Gtk.events_pending():
            Gtk.main_iteration()
            
        def _execute():
            self.window.hide()
            while Gtk.events_pending():
                Gtk.main_iteration()
            action_func()
            Gtk.main_quit()
            return False
            
        GLib.timeout_add(2500, _execute)  # Wait 2.5 seconds so the user can read the instruction

    def _on_lens_clicked(self, _button):
        if not self.selection_done:
            return
        log.info("Processing cropped selection for Lens search…")
        x, y, w, h = self._get_selection_rect()

        from .settings import load_config
        cfg = load_config()
        use_tunnel = cfg.get("auto_lens_upload", "true") == "true"

        if use_tunnel:
            toast = "  Connecting tunnel & uploading to Lens…  "
        else:
            toast = "  Opening Lens — paste your image with Ctrl+V  "

        def _lens_action():
            from .utils import get_image_upload_path
            from .search import search_image_lens

            path = get_image_upload_path()
            region = GdkPixbuf.Pixbuf.new(
                GdkPixbuf.Colorspace.RGB, self.original.get_has_alpha(), 8, w, h
            )
            self.original.copy_area(x, y, w, h, region, 0, 0)
            region.savev(str(path), "png", [], [])
            search_image_lens(str(path), use_tunnel=use_tunnel)

        self._trigger_browser_action(_lens_action, toast)

    def _quit_clean(self, *_args):
        """Terminate child processes then quit the GTK main loop."""
        try:
            from .search import cleanup_all_processes
            cleanup_all_processes()
        except Exception:
            pass
        Gtk.main_quit()

    def _auto_save_pixbuf(self, pixbuf, prefix):
        import os
        import time
        from pathlib import Path
        pics_dir = Path(os.path.expanduser("~/Pictures"))
        if not pics_dir.exists():
            pics_dir = Path(os.path.expanduser("~"))
            
        filename = f"select2search_{prefix}_{int(time.time())}.png"
        save_path = pics_dir / filename
        pixbuf.savev(str(save_path), "png", [], [])
        
        self.hint_label.set_text(f"  💾 Saved to {filename}  ")
        self.hint_label.set_visible(True)
        GLib.timeout_add_seconds(3, lambda: self.hint_label.set_visible(False) or False)

    def _on_save_crop_clicked(self, _button):
        if not self.selection_done:
            return
        x, y, w, h = self._get_selection_rect()
        region = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, self.original.get_has_alpha(), 8, w, h)
        self.original.copy_area(x, y, w, h, region, 0, 0)
        self._auto_save_pixbuf(region, "crop")

    def _on_save_full_clicked(self, _button):
        self._auto_save_pixbuf(self.original, "full")

    def _on_copy_image_clicked(self, _button):
        """Copy the cropped selection to clipboard for pasting into chatbots, editors, etc."""
        if not self.selection_done:
            return
        from .utils import get_image_upload_path
        from .clipboard import copy_image_to_clipboard

        x, y, w, h = self._get_selection_rect()
        path = get_image_upload_path()
        region = GdkPixbuf.Pixbuf.new(
            GdkPixbuf.Colorspace.RGB, self.original.get_has_alpha(), 8, w, h
        )
        self.original.copy_area(x, y, w, h, region, 0, 0)
        region.savev(str(path), "png", [], [])

        ok = copy_image_to_clipboard(str(path))
        msg = "  📋 Image copied! Paste anywhere with Ctrl+V  " if ok else "  ✗ Failed to copy image  "
        self.hint_label.set_text(msg)
        self.hint_label.set_visible(True)
        GLib.timeout_add_seconds(3, lambda: self.hint_label.set_visible(False) or False)

    def _on_text_mode_clicked(self, _button):
        if not self.detected_text:
            return
        self.in_text_mode = True
        self._show_text_mode_buttons()

        self.text_view.get_buffer().set_text(self.detected_text)
        self.text_popup_box.show_all()

        x, y, w, h = self._get_selection_rect()
        self.text_popup_box.set_margin_start(x)
        self.text_popup_box.set_margin_top(y)
        self.text_popup_box.set_size_request(w, h)

    def _on_back_clicked(self, _button):
        self.in_text_mode = False
        self.text_popup_box.set_visible(False)
        self._show_normal_mode_buttons()

    def _on_copy_clicked(self, _button):
        bounds = self.text_view.get_buffer().get_selection_bounds()
        text_to_copy = (
            self.text_view.get_buffer().get_text(bounds[0], bounds[1], True)
            if bounds else self.detected_text
        )
        if text_to_copy:
            copy_to_clipboard(text_to_copy)
            self.hint_label.set_text("  ✓ Copied to clipboard!  ")
            self.hint_label.set_visible(True)
            GLib.timeout_add_seconds(2, lambda: self.hint_label.set_visible(False) or False)

    def _on_translate_live_clicked(self, _button):
        if not self.in_text_mode:
            return
        bounds = self.text_view.get_buffer().get_selection_bounds()
        text_to_translate = (
            self.text_view.get_buffer().get_text(bounds[0], bounds[1], True)
            if bounds else self.detected_text
        )
        if not text_to_translate:
            return

        lang_id = self.lang_combo.get_active_id() or "ne"

        if lang_id == "other":
            self._trigger_browser_action(
                lambda: open_translate(text_to_translate, "en"),
                "  Opening Google Translate...  "
            )
            return

        log.info("Translating live to %s …", lang_id)
        translated = translate_text_live(text_to_translate, lang_id)
        if translated:
            self.text_view.get_buffer().set_text(translated)
        else:
            self.hint_label.set_text("  ✗ Translation failed — check internet  ")
            self.hint_label.set_visible(True)
            GLib.timeout_add_seconds(3, lambda: self.hint_label.set_visible(False) or False)

    def _on_text_search_clicked(self, _button):
        if not self.in_text_mode:
            return
        bounds = self.text_view.get_buffer().get_selection_bounds()
        query = (
            self.text_view.get_buffer().get_text(bounds[0], bounds[1], True)
            if bounds else self.detected_text
        )
        if not query:
            return
        log.info("Searching for text: %s", query)
        self._trigger_browser_action(
            lambda: search_text(query),
            "  Searching in Google...  "
        )

    def _on_link_button_clicked(self, _button, url):
        import webbrowser as _wb
        from .search import _open_url
        log.info("Opening link: %s", url)
        self._trigger_browser_action(
            lambda: _open_url(url),
            f"  Opening {url[:30]}{'...' if len(url)>30 else ''}  "
        )

    # ── Helpers ──────────────────────────────────────────

    def _get_selection_rect(self) -> tuple[int, int, int, int]:
        x = min(self.start_x, self.end_x)
        y = min(self.start_y, self.end_y)
        w = abs(self.end_x - self.start_x)
        h = abs(self.end_y - self.start_y)
        return x, y, w, h
