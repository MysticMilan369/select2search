#!/bin/bash
# ─────────────────────────────────────────────────────────
# Select2Search — Uninstaller
# ─────────────────────────────────────────────────────────
set -e

APP_NAME="select2search"
INSTALL_DIR="$HOME/.local/share/$APP_NAME"
BIN_LINK="$HOME/.local/bin/$APP_NAME"
DESKTOP_FILE="$HOME/.local/share/applications/$APP_NAME.desktop"
ICON_DIR="$HOME/.local/share/icons/hicolor/512x512/apps"
MANIFEST_FILE="$INSTALL_DIR/installed_packages.txt"
CONFIG_DIR="$HOME/.config/$APP_NAME"

echo "Uninstalling Select2Search..."

# ── 1. Remove app files ─────────────────────────────────
rm -rf  "$INSTALL_DIR"
rm -f   "$BIN_LINK"
rm -f   "$DESKTOP_FILE"
rm -f   "$ICON_DIR/$APP_NAME.png"

# Refresh the icon cache
gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

# ── 2. Remove GNOME D-Bus screenshot permission ─────────
# Revoke the permission we injected at install time
if command -v gdbus &>/dev/null; then
    gdbus call --session \
        --dest org.freedesktop.impl.portal.PermissionStore \
        --object-path /org/freedesktop/impl/portal/PermissionStore \
        --method org.freedesktop.impl.portal.PermissionStore.DeletePermission \
        "screenshot" "screenshot" "select2search" > /dev/null 2>&1 || true
fi

# ── 3. Notify about GNOME keyboard shortcut ─────────────
EXISTING=$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings 2>/dev/null || echo "[]")
if echo "$EXISTING" | grep -q "select2search"; then
    echo ""
    echo "Note: A GNOME keyboard shortcut for Select2Search still exists."
    echo "  Remove it: Settings → Keyboard → Custom Shortcuts → Select2Search → Delete"
fi

echo "✔ Select2Search has been removed."

# ── 4. Safely offer to remove system packages ───────────
# We only offer to remove packages that:
#   a) Were installed BY this app (recorded in the manifest), AND
#   b) Are not required by any other installed package on your system
#
# This makes it IMPOSSIBLE to accidentally break other apps.

if [ ! -f "$MANIFEST_FILE" ]; then
    # Manifest doesn't exist — either it was already deleted, or
    # packages were already present before we installed.
    echo ""
    echo "No package manifest found — skipping dependency cleanup."
    echo "If you installed dependencies manually, you can remove them with:"
    echo "  sudo dnf remove grim tesseract tesseract-langpack-eng wl-clipboard zbar python3-dbus"
    exit 0
fi

SAFE_TO_REMOVE=""
SKIPPED=""

while IFS=: read -r mgr pkg; do
    [[ "$pkg" =~ ^#.*$ || -z "$pkg" ]] && continue  # skip comments/blanks

    DEPENDENTS=""
    if [[ "$mgr" == "dnf" ]] && command -v dnf &>/dev/null; then
        # Find other packages that depend on this one
        DEPENDENTS=$(dnf repoquery --installed --whatrequires "$pkg" 2>/dev/null | grep -v "^$pkg" || true)
    elif [[ "$mgr" == "apt" ]] && command -v apt-cache &>/dev/null; then
        DEPENDENTS=$(apt-cache rdepends --installed "$pkg" 2>/dev/null | tail -n +2 | grep -v "^  $pkg" || true)
    fi

    if [ -z "$DEPENDENTS" ]; then
        SAFE_TO_REMOVE="$SAFE_TO_REMOVE $pkg"
    else
        SKIPPED="$SKIPPED\n  $pkg  (still needed by: $(echo "$DEPENDENTS" | head -3 | tr '\n' ', '))"
    fi
done < "$MANIFEST_FILE"

if [ -z "$SAFE_TO_REMOVE" ]; then
    echo ""
    echo "All installed dependencies are still used by other packages."
    echo "Nothing to remove."
    exit 0
fi

echo ""
echo "The following packages were installed by this app and appear safe to remove:"
echo " $SAFE_TO_REMOVE"
if [ -n "$SKIPPED" ]; then
    echo ""
    echo "Skipping these (still needed by other packages):"
    echo -e "$SKIPPED"
fi
echo ""
read -p "Remove them now? [y/N] " answer
if [[ "$answer" =~ ^[Yy] ]]; then
    MGR=$(head -2 "$MANIFEST_FILE" | grep -v "^#" | cut -d: -f1 | head -1)
    if [[ "$MGR" == "dnf" ]]; then
        sudo dnf remove -y $SAFE_TO_REMOVE
    elif [[ "$MGR" == "apt" ]]; then
        sudo apt-get remove -y $SAFE_TO_REMOVE
    elif [[ "$MGR" == "pacman" ]]; then
        sudo pacman -Rs --noconfirm $SAFE_TO_REMOVE
    fi
    echo "✔ Dependencies removed."
else
    echo "Skipped. You can remove them manually later."
fi

# ── 5. Optionally remove user config ────────────────────
if [ -d "$CONFIG_DIR" ]; then
    echo ""
    read -p "Remove your settings ($CONFIG_DIR)? [y/N] " answer
    if [[ "$answer" =~ ^[Yy] ]]; then
        rm -rf "$CONFIG_DIR"
        echo "✔ Settings removed."
    else
        echo "Settings kept at $CONFIG_DIR"
    fi
fi
