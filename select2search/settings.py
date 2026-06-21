"""Settings window — GNOME HIG style, system-theme-aware."""

import os
import subprocess

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib

from . import VERSION
from .logger import get_logger

log = get_logger("settings")

_CONFIG_PATH = os.path.expanduser("~/.config/select2search/settings.conf")


# ── Config helpers ─────────────────────────────────────────────────────────────

def load_config() -> dict:
    defaults = {
        "translate_lang":   "ne",
        "auto_lens_upload": "true",
        "capture_delay_ms": "180",
    }
    if not os.path.exists(_CONFIG_PATH):
        return defaults
    cfg = dict(defaults)
    try:
        with open(_CONFIG_PATH) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    except OSError:
        pass
    return cfg


def save_config(cfg: dict):
    os.makedirs(os.path.dirname(_CONFIG_PATH), exist_ok=True)
    with open(_CONFIG_PATH, "w") as f:
        f.write("# Select2Search configuration\n")
        for k, v in cfg.items():
            f.write(f"{k}={v}\n")


# ── Settings window ────────────────────────────────────────────────────────────

class SettingsWindow:
    """GNOME-HIG-style settings window using Gtk.Stack + Gtk.StackSidebar."""

    def __init__(self):
        self.cfg = load_config()
        self._build()

    def _build(self):
        # ── Main window ──────────────────────────────────────────────────────
        self.win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.win.set_default_size(720, 480)
        self.win.set_position(Gtk.WindowPosition.CENTER)
        self.win.set_resizable(False)
        self.win.connect("destroy", Gtk.main_quit)

        # HeaderBar (standard GNOME chrome)
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("Select2Search")
        header.set_subtitle("Preferences")
        self.win.set_titlebar(header)

        # Launch-capture button in the header
        launch_btn = Gtk.Button.new_with_label("Launch Capture")
        launch_btn.get_style_context().add_class("suggested-action")
        launch_btn.connect("clicked", self._on_launch_capture)
        header.pack_end(launch_btn)

        # ── Body: sidebar + stack ────────────────────────────────────────────
        hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.win.add(hbox)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_UP_DOWN)
        self.stack.set_transition_duration(160)

        sidebar = Gtk.StackSidebar()
        sidebar.set_stack(self.stack)
        sidebar.set_size_request(180, -1)

        separator = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)

        hbox.pack_start(sidebar,   False, False, 0)
        hbox.pack_start(separator, False, False, 0)
        hbox.pack_start(self.stack, True, True, 0)

        # ── Pages ────────────────────────────────────────────────────────────
        self.stack.add_titled(self._page_general(),  "general",  "General")
        self.stack.add_titled(self._page_shortcut(), "shortcut", "Keyboard Shortcut")
        self.stack.add_titled(self._page_search(),   "search",   "Search & Upload")
        self.stack.add_titled(self._page_about(),    "about",    "About")

        self.win.show_all()

    # ── Page builders ──────────────────────────────────────────────────────────

    def _page_general(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_border_width(24)

        # ── Section: Translation ─────────────────────────────────────────────
        box.pack_start(self._section_label("Translation"), False, False, 0)

        lang_frame = Gtk.Frame()
        lang_frame.set_shadow_type(Gtk.ShadowType.IN)
        lang_list = Gtk.ListBox()
        lang_list.set_selection_mode(Gtk.SelectionMode.NONE)
        lang_frame.add(lang_list)
        box.pack_start(lang_frame, False, False, 8)

        lang_row = Gtk.ListBoxRow()
        lang_row.set_activatable(False)
        lang_inner = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=12
        )
        lang_inner.set_border_width(12)
        lbl = Gtk.Label(label="Default translation language")
        lbl.set_halign(Gtk.Align.START)
        lang_inner.pack_start(lbl, True, True, 0)

        self._lang_combo = Gtk.ComboBoxText()
        for code, name in [
            ("ne", "Nepali"),
            ("en", "English"),
            ("hi", "Hindi"),
            ("es", "Spanish"),
            ("fr", "French"),
            ("ar", "Arabic"),
            ("bn", "Bengali"),
            ("ru", "Russian"),
            ("pt", "Portuguese"),
            ("id", "Indonesian"),
            ("ur", "Urdu"),
            ("ja", "Japanese"),
            ("de", "German"),
            ("zh-CN", "Chinese (Simplified)"),
            ("ko", "Korean"),
            ("vi", "Vietnamese"),
            ("it", "Italian"),
            ("tr", "Turkish"),
            ("th", "Thai"),
            ("nl", "Dutch"),
            ("pl", "Polish"),
            ("uk", "Ukrainian"),
        ]:
            self._lang_combo.append(code, name)
        self._lang_combo.set_active_id(self.cfg.get("translate_lang", "ne"))
        lang_inner.pack_end(self._lang_combo, False, False, 0)

        lang_row.add(lang_inner)
        lang_list.add(lang_row)

        # ── Section: Capture ─────────────────────────────────────────────────
        box.pack_start(self._section_label("Capture"), False, False, 0)

        cap_frame = Gtk.Frame()
        cap_frame.set_shadow_type(Gtk.ShadowType.IN)
        cap_list = Gtk.ListBox()
        cap_list.set_selection_mode(Gtk.SelectionMode.NONE)
        cap_frame.add(cap_list)
        box.pack_start(cap_frame, False, False, 8)

        delay_row = Gtk.ListBoxRow()
        delay_row.set_activatable(False)
        delay_inner = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL, spacing=12
        )
        delay_inner.set_border_width(12)
        delay_label_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        delay_label_box.pack_start(
            Gtk.Label(label="Delay before screenshot (ms)"), False, False, 0
        )
        sub = Gtk.Label(label="Time to wait after hiding the prompt window")
        sub.get_style_context().add_class("dim-label")
        sub.set_halign(Gtk.Align.START)
        delay_label_box.pack_start(sub, False, False, 0)
        delay_inner.pack_start(delay_label_box, True, True, 0)

        self._delay_spin = Gtk.SpinButton.new_with_range(0, 2000, 50)
        self._delay_spin.set_value(
            int(self.cfg.get("capture_delay_ms", "180"))
        )
        delay_inner.pack_end(self._delay_spin, False, False, 0)
        delay_row.add(delay_inner)
        cap_list.add(delay_row)

        # ── Save ─────────────────────────────────────────────────────────────
        save_btn = Gtk.Button.new_with_mnemonic("_Save Changes")
        save_btn.get_style_context().add_class("suggested-action")
        save_btn.set_halign(Gtk.Align.END)
        save_btn.set_margin_top(16)
        save_btn.connect("clicked", self._on_save)
        box.pack_start(save_btn, False, False, 0)

        return box

    def _page_shortcut(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_border_width(24)

        box.pack_start(self._section_label("GNOME Keyboard Shortcut"), False, False, 0)

        frame = Gtk.Frame()
        frame.set_shadow_type(Gtk.ShadowType.IN)
        lst = Gtk.ListBox()
        lst.set_selection_mode(Gtk.SelectionMode.NONE)
        frame.add(lst)
        box.pack_start(frame, False, False, 8)

        exe = os.path.expanduser("~/.local/bin/select2search")
        steps = [
            ("Step 1", "Open  Settings → Keyboard → View and Customise Shortcuts"),
            ("Step 2", "Scroll to the bottom and click  Custom Shortcuts"),
            ("Step 3", "Click  +  to add a new shortcut"),
            ("Name",   "Select2Search"),
            ("Command", exe),
            ("Step 6", "Click  Set Shortcut  and press your preferred key combination"),
        ]
        for title, detail in steps:
            row = Gtk.ListBoxRow()
            row.set_activatable(False)
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row_box.set_border_width(10)

            title_lbl = Gtk.Label(label=title)
            title_lbl.get_style_context().add_class("dim-label")
            title_lbl.set_xalign(0)
            title_lbl.set_size_request(80, -1)
            row_box.pack_start(title_lbl, False, False, 0)

            sep = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
            row_box.pack_start(sep, False, False, 0)

            detail_lbl = Gtk.Label(label=detail)
            detail_lbl.set_xalign(0)
            detail_lbl.set_selectable(True)
            detail_lbl.set_line_wrap(True)
            row_box.pack_start(detail_lbl, True, True, 0)

            row.add(row_box)
            lst.add(row)

        open_btn = Gtk.Button.new_with_label("Open Keyboard Settings")
        open_btn.set_halign(Gtk.Align.START)
        open_btn.set_margin_top(16)
        open_btn.connect("clicked", lambda _: subprocess.Popen(
            ["gnome-control-center", "keyboard"]
        ))
        box.pack_start(open_btn, False, False, 0)

        return box

    def _page_search(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        box.set_border_width(24)

        box.pack_start(
            self._section_label("Google Lens Upload"), False, False, 0
        )

        frame = Gtk.Frame()
        frame.set_shadow_type(Gtk.ShadowType.IN)
        lst = Gtk.ListBox()
        lst.set_selection_mode(Gtk.SelectionMode.NONE)
        frame.add(lst)
        box.pack_start(frame, False, False, 8)

        # Auto-upload toggle row
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row_box.set_border_width(12)

        lbl_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        lbl_box.pack_start(
            Gtk.Label(label="Automatic upload via secure tunnel"), False, False, 0
        )
        sub = Gtk.Label(
            label="Temporarily serves the image over an SSH tunnel (serveo.net)\n"
                  "so Google Lens can fetch it directly. No manual paste needed."
        )
        sub.get_style_context().add_class("dim-label")
        sub.set_halign(Gtk.Align.START)
        sub.set_line_wrap(True)
        lbl_box.pack_start(sub, False, False, 2)
        row_box.pack_start(lbl_box, True, True, 0)

        self._auto_lens_switch = Gtk.Switch()
        self._auto_lens_switch.set_active(
            self.cfg.get("auto_lens_upload", "true") == "true"
        )
        self._auto_lens_switch.set_valign(Gtk.Align.CENTER)
        row_box.pack_end(self._auto_lens_switch, False, False, 0)

        row.add(row_box)
        lst.add(row)

        save_btn = Gtk.Button.new_with_mnemonic("_Save Changes")
        save_btn.get_style_context().add_class("suggested-action")
        save_btn.set_halign(Gtk.Align.END)
        save_btn.set_margin_top(16)
        save_btn.connect("clicked", self._on_save)
        box.pack_start(save_btn, False, False, 0)

        return box

    def _page_about(self) -> Gtk.Widget:
        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
            halign=Gtk.Align.CENTER,
            valign=Gtk.Align.CENTER,
        )
        box.set_border_width(40)

        # Try to use the app's custom icon, fallback to camera if not installed yet
        icon = Gtk.Image.new_from_icon_name(
            "select2search", Gtk.IconSize.DIALOG
        )
        if icon.get_storage_type() == Gtk.ImageType.EMPTY:
            icon = Gtk.Image.new_from_icon_name(
                "camera-photo-symbolic", Gtk.IconSize.DIALOG
            )
        icon.set_pixel_size(72)
        box.pack_start(icon, False, False, 0)

        name_lbl = Gtk.Label()
        name_lbl.set_markup('<span size="xx-large" weight="bold">Select2Search</span>')
        box.pack_start(name_lbl, False, False, 0)

        ver_lbl = Gtk.Label(label=f"Version {VERSION}")
        ver_lbl.get_style_context().add_class("dim-label")
        box.pack_start(ver_lbl, False, False, 0)

        sep = Gtk.Separator()
        sep.set_margin_top(12)
        sep.set_margin_bottom(12)
        box.pack_start(sep, False, False, 0)

        desc = Gtk.Label(
            label="Screen capture with smart OCR, Google Lens image search,\n"
                  "text search, and live translation.\n"
                  "Designed for GNOME Wayland.\n\n"
                  "Developed by Mystic Milan"
        )
        desc.set_justify(Gtk.Justification.CENTER)
        box.pack_start(desc, False, False, 0)

        # Developer Links
        link_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        link_box.set_halign(Gtk.Align.CENTER)
        
        github_lbl = Gtk.Label()
        github_lbl.set_markup('<a href="https://github.com/MysticMilan369/select2search">GitHub</a>')
        link_box.pack_start(github_lbl, False, False, 0)
        
        email_lbl = Gtk.Label()
        email_lbl.set_markup('<a href="mailto:hello.milanbk@gmail.com">hello.milanbk@gmail.com</a>')
        link_box.pack_start(email_lbl, False, False, 0)
        
        box.pack_start(link_box, False, False, 0)

        lic_lbl = Gtk.Label(label="License: MIT")
        lic_lbl.get_style_context().add_class("dim-label")
        lic_lbl.set_margin_top(8)
        box.pack_start(lic_lbl, False, False, 0)

        return box

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _section_label(self, text: str) -> Gtk.Widget:
        lbl = Gtk.Label(label=text)
        lbl.get_style_context().add_class("dim-label")
        lbl.set_halign(Gtk.Align.START)
        lbl.set_margin_bottom(4)
        lbl.set_margin_top(16)
        return lbl

    def _on_save(self, _btn=None):
        if hasattr(self, "_lang_combo"):
            lang = self._lang_combo.get_active_id()
            if lang:
                self.cfg["translate_lang"] = lang
        if hasattr(self, "_delay_spin"):
            self.cfg["capture_delay_ms"] = str(int(self._delay_spin.get_value()))
        if hasattr(self, "_auto_lens_switch"):
            self.cfg["auto_lens_upload"] = (
                "true" if self._auto_lens_switch.get_active() else "false"
            )
        save_config(self.cfg)

        dialog = Gtk.MessageDialog(
            transient_for=self.win,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text="Settings saved.",
        )
        dialog.format_secondary_text(
            "Changes will take effect the next time Select2Search is launched."
        )
        dialog.run()
        dialog.destroy()

    def _on_launch_capture(self, _btn=None):
        exe = os.path.expanduser("~/.local/bin/select2search")
        subprocess.Popen([exe])
        self.win.iconify()
        GLib.timeout_add_seconds(3, lambda: self.win.deiconify() or False)
