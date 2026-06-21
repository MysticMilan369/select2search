# Select2Search

A fast, privacy-first screen search utility for Linux — trigger with a keyboard shortcut, select any region, then instantly OCR, search Google, use Google Lens, or translate text.

**Supports GNOME Wayland (primary), KDE, Sway, and X11**

![Selection Overlay](assets/images/selection_overlay.png)

---

## ✨ Features

| Feature                      | Description                                                                  |
| ---------------------------- | ---------------------------------------------------------------------------- |
| 📸 Instant Capture           | Zero-prompt screenshot — shortcut fires, overlay appears instantly           |
| 🖱️ Region Selection          | Click-and-drag selection with a real-time highlight border                   |
| 🔤 Smart Auto-Detection      | OCR via Tesseract — auto-detects text vs. image in selection                 |
| 🔗 Link & QR Detection       | Auto-detects URLs via OCR; scans QR/Barcodes via PyZbar                      |
| 🔍 Google Search             | Searches detected text on Google                                             |
| 📷 Google Lens (Clipboard)   | Copies image to clipboard, opens Lens — press `Ctrl+V` to paste              |
| 📷 Google Lens (Auto-upload) | Serves image via a local SSH tunnel, opens Lens with image pre-loaded        |
| 📋 Copy Image                | Copies the cropped selection to clipboard                                    |
| 🌐 Live Translate            | Live on-screen OCR translation into your default language                    |
| 🌐 Google Translate          | Selecting "Other" opens Google Translate in browser with the text pre-filled |
| 📝 Copy Text                 | Copies OCR-detected text to clipboard (`wl-copy` / `xclip`)                  |
| 💾 Save Crop                 | Saves the selected region as a PNG to `~/Pictures`                           |
| 🖼️ Save Full                 | Saves the entire screenshot to `~/Pictures`                                  |
| ⌨️ Force Image Mode          | Hold `Ctrl` while dragging to skip OCR and force image mode                  |
| ⚙️ Settings GUI              | Click the app icon to open a GNOME-native preferences window                 |
| 🚪 ESC to Cancel             | Press Escape to close the overlay at any time                                |

---

## 🔒 Security & Privacy

### Google Lens — Two Upload Modes

You can choose between two modes in **Settings → Search & Upload**:

#### Mode 1: Clipboard Paste (Default)

The image is copied to your clipboard and Google Lens opens in your browser. Press **`Ctrl+V`** to paste and search.

|                          |                                                          |
| ------------------------ | -------------------------------------------------------- |
| ✅ **100% Private**      | Image never leaves your machine automatically            |
| ✅ **No extra services** | No SSH, no servers, no internet required until you paste |
| ✅ **Always works**      | Google Lens never rejects manually pasted images         |
| ⚠️ **Manual step**       | You must press `Ctrl+V` in the browser                   |

#### Mode 2: Automatic SSH Tunnel Upload

The image is served locally, then exposed via a short-lived SSH reverse tunnel to `serveo.net`. The tunnel's public URL is passed directly to Google Lens, which opens with the image already loaded.

|                              |                                                                    |
| ---------------------------- | ------------------------------------------------------------------ |
| ✅ **Fully automatic**       | No manual paste — Lens opens with your image ready                 |
| ✅ **Ephemeral**             | Tunnel and local server are torn down immediately after Lens opens |
| ⚠️ **Requires internet**     | Connects to `serveo.net` (a public SSH relay)                      |
| ⚠️ **Brief public exposure** | Your image is reachable via a public URL for a few seconds         |

> **Is `serveo.net` safe?** It is a well-known, free SSH reverse-proxy used by many developers. The tunnel is cryptographically authenticated by your local SSH key and is destroyed within seconds. However, if you prefer your image to never leave your machine unattended, use Mode 1.

### GNOME Wayland: Zero-Prompt Screenshot

GNOME Wayland (v41+) normally blocks background apps from silently taking screenshots. Our installer registers `select2search` directly in the XDG Desktop Portal **PermissionStore** via D-Bus — the same mechanism GNOME uses for per-app memory. After installation, the app is permanently trusted and no popup will ever appear.

---

## 📁 Project Structure

```
select2search/
├── main.py                     # Launcher shim
├── requirements.txt            # Python pip dependencies
├── install.sh                  # System installer (tracks installed packages)
├── uninstall.sh                # Uninstaller (safe dependency cleanup)
├── README.md                   # This file
└── select2search/              # Main Python package
    ├── __init__.py             # Version & constants
    ├── __main__.py             # Entry point: instant capture → overlay
    ├── capture.py              # Screen capture (XDG Portal → grim → Gdk fallback)
    ├── clipboard.py            # Clipboard: wl-copy / xclip
    ├── logger.py               # Logging setup
    ├── ocr.py                  # Tesseract OCR wrapper
    ├── overlay.py              # GTK3 fullscreen overlay + all UI
    ├── search.py               # Google Search / Lens / Translate / SSH tunnel
    ├── settings.py             # GNOME-HIG settings window
    └── utils.py                # Shared helpers & temp file management
```

---

## 🚀 Quick Start

### Step 1 — Install System Dependencies

**Fedora:**

```bash
sudo dnf install -y \
    grim \
    tesseract tesseract-langpack-eng \
    wl-clipboard \
    zbar \
    python3-dbus \
    xdg-desktop-portal xdg-desktop-portal-gnome
```

**Ubuntu/Debian:**

```bash
sudo apt install -y \
    grim \
    tesseract-ocr tesseract-ocr-eng \
    wl-clipboard \
    python3-gi gir1.2-gtk-3.0 \
    python3-dbus \
    xdg-desktop-portal xdg-desktop-portal-gnome
```

**Arch/Manjaro:**

```bash
sudo pacman -S \
    grim \
    tesseract tesseract-data-eng \
    wl-clipboard \
    python-gobject gtk3 \
    python-dbus \
    xdg-desktop-portal xdg-desktop-portal-gnome
```

> **What each package does:**
>
> - `grim` — Wayland screen capture (fallback for Sway/Hyprland)
> - `tesseract` — OCR engine
> - `tesseract-langpack-eng` — English OCR data
> - `wl-clipboard` — Wayland clipboard (`wl-copy`)
> - `zbar` — QR/barcode decoding
> - `python3-dbus` — D-Bus bindings for XDG Portal screenshot access
> - `xdg-desktop-portal-gnome` — GNOME backend for the screenshot portal

### Step 2 — Run Without Installing (Test First)

```bash
cd /path/to/select2search
python3 -m venv venv --system-site-packages
source venv/bin/activate
pip install -r requirements.txt
python main.py
```

### Step 3 — Use It

1. The screen dims and a **fullscreen overlay** appears immediately
2. **Click and drag** to select a region
3. The app **auto-detects** whether the region contains text or an image:
   - **Blue border** → text detected → Search, Translate, Copy buttons
   - **Orange border** → image mode → Lens Search, Copy Image, Save buttons
4. Press **ESC** to cancel at any time

---

## 📥 Install System-Wide

```bash
cd /path/to/select2search
chmod +x install.sh
./install.sh
```

The installer will:

- Copy the app to `~/.local/share/select2search/`
- Create a launcher at `~/.local/bin/select2search`
- Register a `.desktop` entry (app icon → opens Settings)
- **Automatically grant GNOME screenshot permission** via D-Bus
- **Save a package manifest** of any system packages it installs, so the uninstaller can safely clean them up later

After installing, run it from anywhere:

```bash
# Launch the capture overlay (use this as your keyboard shortcut)
select2search

# Open the Settings window
select2search --settings

# Check version
select2search --version
```

### Uninstall

```bash
cd /path/to/select2search
./uninstall.sh
```

The uninstaller:

- Removes all app files, the desktop entry, and the app icon
- **Revokes** the D-Bus screenshot permission it granted at install time
- **Safely checks** each system package it installed by running `dnf repoquery --installed --whatrequires <pkg>` — if another app (even one installed _after_ Select2Search) depends on that package, it will be skipped. Only truly orphaned packages are offered for removal.
- Asks whether to remove your settings file (`~/.config/select2search/`)

> **What about apps installed after Select2Search that also use `tesseract`?** The `--whatrequires` check runs at uninstall time against the live system state. If any currently-installed RPM declares a dependency on `tesseract`, it will be detected and `tesseract` will NOT be removed. This is the same mechanism `dnf autoremove` uses — the gold standard for safe dependency cleanup on Fedora.

---

## ⚙️ Settings GUI

![Settings Window](assets/images/setting_general.png)

Click the **Select2Search** icon in your application launcher to open the Settings window. Changes saved here take effect the next time you launch the app.

### General Page

| Setting                      | Description                                                                                                                                        |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Default translation language | Sets which language the **Translate** button in the overlay translates to. The overlay dropdown shows only this language + "Other" for simplicity. |
| Delay before screenshot (ms) | How long the app waits after hiding the prompt before taking the screenshot. Increase this if the overlay captures itself. Default: 180ms          |

**All Google Translate languages are available** in the Settings language picker (Nepali, English, Hindi, Chinese, Japanese, Korean, French, German, Spanish, and more). In the overlay itself, only your chosen default and "Other" are shown for a clean UI. Selecting "Other" opens Google Translate in your browser with the OCR text pre-filled.

### Keyboard Shortcut Page

Provides a step-by-step walkthrough for setting up a GNOME keyboard shortcut, including:

- The exact command path to use
- A **"Open Keyboard Settings"** button that opens GNOME's keyboard shortcut manager directly

### Search & Upload Page

| Setting                         | Description                                                                                                                                                                                                            |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Automatic upload via SSH tunnel | **On** = Lens Search automatically uploads your image via a temporary `serveo.net` SSH tunnel. Lens opens pre-loaded, no paste needed. **Off** = Image is copied to clipboard only; you press `Ctrl+V` in the browser. |

### About Page

Shows the app version and a brief description.

### Launch Capture button

The **Launch Capture** button in the Settings header bar lets you trigger a screenshot directly from the Settings window without needing the keyboard shortcut.

---

## ⌨️ Setting Up a Keyboard Shortcut

### GNOME (Fedora/Ubuntu default)

**Via Settings GUI (easiest):**

1. Open the Select2Search Settings → click **Open Keyboard Settings**
2. Scroll to **Custom Shortcuts** → click **+**
3. Set:
   - **Name:** `Select2Search`
   - **Command:** `~/.local/bin/select2search`
   - **Shortcut:** e.g. `Super+S`

**Via terminal:**

```bash
# Replace <Super>s with your preferred combo
gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings \
  "['/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/select2search/']"

gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/select2search/ \
  name "'Select2Search'"

gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/select2search/ \
  command "'$HOME/.local/bin/select2search'"

gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/select2search/ \
  binding "'<Super>s'"
```

> ⚠️ If you already have other custom shortcuts, **append** to the existing array instead of replacing it.

<details>
<summary>KDE Plasma</summary>

1. Open **System Settings** → **Shortcuts** → **Custom Shortcuts**
2. Click **Edit** → **New** → **Global Shortcut** → **Command/URL**
3. Set the trigger key combo and action to `~/.local/bin/select2search`
</details>

<details>
<summary>Sway / Hyprland</summary>

**Sway** — add to `~/.config/sway/config`:

```
bindsym $mod+s exec ~/.local/bin/select2search
```

**Hyprland** — add to `~/.config/hypr/hyprland.conf`:

```
bind = $mainMod, S, exec, ~/.local/bin/select2search
```

</details>

---

## ⌨️ In-App Controls

| Input             | Action                                     |
| ----------------- | ------------------------------------------ |
| Left click + drag | Select a region                            |
| Ctrl + drag       | Force image search (skip OCR)              |
| Enter             | Trigger the primary action (Search / Lens) |
| Ctrl+C            | Copy detected text                         |
| ESC               | Close overlay                              |

---

## 🔧 Troubleshooting

| Problem                                | Solution                                                     |
| -------------------------------------- | ------------------------------------------------------------ |
| Overlay doesn't appear over other apps | Re-run `./install.sh` — it re-registers the D-Bus permission |
| `tesseract: command not found`         | `sudo dnf install tesseract tesseract-langpack-eng`          |
| Clipboard copy fails                   | `sudo dnf install wl-clipboard` (Wayland) or `xclip` (X11)   |
| SSH tunnel mode fails                  | Check internet connection; `ssh` must be available           |
| App icon does nothing                  | Ensure `~/.local/bin` is in your `$PATH`                     |
| Portal screenshot denied (error 2)     | Run `./install.sh` again to re-grant D-Bus permissions       |

---

## 📌 Version

```bash
select2search --version
```

---

## 🤝 Contributing

Contributions are highly welcome! Whether it's reporting a bug, proposing a new feature, or submitting a Pull Request.

1. Fork the repository on GitHub.
2. Create a new branch (`git checkout -b feature/amazing-feature`).
3. Commit your changes (`git commit -m 'Add some amazing feature'`).
4. Push to the branch (`git push origin feature/amazing-feature`).
5. Open a Pull Request.

---

## 👨‍💻 About & Credits

**Developed by:** [Mystic Milan](https://github.com/MysticMilan369)  
**GitHub Repository:** [MysticMilan369/select2search](https://github.com/MysticMilan369/select2search)

**Inspiration:** This project was heavily inspired by the "Circle to Search" feature available on modern Android phones and Google Pixel devices. It aims to bring that same seamless, instant screen-search capability natively to Linux and Wayland.

**Feedback & Support:** Got an idea or found an issue? Feel free to open an issue on GitHub or drop an email to: [hello.milanbk@gmail.com](mailto:hello.milanbk@gmail.com)

---

## 📄 License

This project is licensed under the **MIT License**. You are free to use, modify, and distribute it as long as the original copyright and license notice are included.
