#!/usr/bin/env bash
# Installs the licensed HSBI corporate design assets (font + FB1 logo) into the theme.
# They are not part of the repository. Source: the HSBI corporate design package
# (folder containing "Hausschrift/HSBI_Lausanne_OTFs.zip" and "Logos/HSBI-Logos-FB1.zip").
#
# Usage: scripts/install-cd-assets.sh /path/to/Corporate-Design-folder
#    or: scripts/install-cd-assets.sh /path/to/HSBI_Lausanne_OTFs.zip /path/to/HSBI-Logos-FB1.zip

set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
FONTS_DIR="$REPO/themes/hsbi-fb1/public/fonts"
IMG_DIR="$REPO/themes/hsbi-fb1/public/img"

if [ $# -eq 1 ] && [ -d "$1" ]; then
    FONT_ZIP="$1/Hausschrift/HSBI_Lausanne_OTFs.zip"
    LOGO_ZIP="$1/Logos/HSBI-Logos-FB1.zip"
elif [ $# -eq 2 ]; then
    FONT_ZIP="$1"
    LOGO_ZIP="$2"
else
    sed -n '2,8p' "$0"
    exit 1
fi

for f in "$FONT_ZIP" "$LOGO_ZIP"; do
    [ -f "$f" ] || { echo "Nicht gefunden: $f" >&2; exit 1; }
done
command -v unzip >/dev/null || { echo "unzip fehlt (z. B. apt install unzip)" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

unzip -q -o "$FONT_ZIP" -d "$TMP/fonts"
unzip -q -o "$LOGO_ZIP" -d "$TMP/logos"

mkdir -p "$FONTS_DIR" "$IMG_DIR"

# Fonts: 300 (text) and 600 (headlines/emphasis), each upright and italic
for weight in 300 300Italic 600 600Italic; do
    src="$(find "$TMP/fonts" -name "HSBILausanne-$weight.otf" -not -path '*__MACOSX*' | head -n 1)"
    [ -n "$src" ] || { echo "Schrift HSBILausanne-$weight.otf nicht im ZIP" >&2; exit 1; }
    install -m 0644 "$src" "$FONTS_DIR/"
done

# Logos: FB1 black (light mode) and white (dark mode)
for logo in HSBI_Logo_RGB_schwarz_FB1.png HSBI_Logo_RGB_weiss_FB1.png; do
    src="$(find "$TMP/logos" -name "$logo" -not -path '*__MACOSX*' | head -n 1)"
    [ -n "$src" ] || { echo "Logo $logo nicht im ZIP" >&2; exit 1; }
    install -m 0644 "$src" "$IMG_DIR/"
done

echo "CD-Dateien installiert:"
ls -1 "$FONTS_DIR" "$IMG_DIR" | grep -v '^\.gitkeep$'
