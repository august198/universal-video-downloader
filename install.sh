#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
REPO="https://raw.githubusercontent.com/august198/universal-video-downloader/main"
BASE="$HOME/.fb_downloader"
[ -n "${PREFIX:-}" ] && command -v pkg >/dev/null || { echo "Run inside Termux."; exit 1; }
pkg update -y
pkg install -y python python-pip ffmpeg curl termux-api util-linux
# YouTube may need a supported JS runtime; optional, no paid service.
if ! command -v node >/dev/null; then
  pkg install -y nodejs-lts || echo "Optional Node.js installation unavailable."
fi
python -m pip install -U 'yt-dlp[default]'
python -m yt_dlp --version
mkdir -p "$BASE" "$HOME/bin"
if [ ! -d "$HOME/storage/downloads" ]; then
  termux-setup-storage
  echo "Allow storage permission, then press Enter."
  read -r
fi
[ -d "$HOME/storage/downloads" ] || { echo "Storage unavailable. Grant permission and retry."; exit 1; }
mkdir -p "$HOME/storage/downloads/Facebook_Reels"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [ -f "$HERE/downloader.py" ]; then
  cp "$HERE/downloader.py" "$TMP/downloader.py"
else
  curl -fsSL --retry 3 --max-time 120 "$REPO/downloader.py" -o "$TMP/downloader.py"
fi
python -m py_compile "$TMP/downloader.py"
STAMP=$(date +%Y%m%d_%H%M%S)
for f in "$HOME/fb.sh" "$HOME/bin/termux-url-opener" "$BASE/downloader.py" "$PREFIX/bin/fb"; do
  if [ -f "$f" ]; then cp "$f" "$f.$STAMP.backup"; fi
done
cp "$TMP/downloader.py" "$BASE/downloader.py"
cat > "$HOME/fb.sh" <<'EOF'
#!/data/data/com.termux/files/usr/bin/bash
exec python "$HOME/.fb_downloader/downloader.py" "$@"
EOF
cp "$HOME/fb.sh" "$PREFIX/bin/fb"
cat > "$HOME/bin/termux-url-opener" <<'EOF'
#!/data/data/com.termux/files/usr/bin/bash
exec bash "$HOME/fb.sh" "$@"
EOF
chmod +x "$HOME/fb.sh" "$HOME/bin/termux-url-opener" "$PREFIX/bin/fb"
echo "Installed Universal Video Downloader $(python "$BASE/downloader.py" --version)"
echo "Type fb to open; fb update to check for new versions."
if [ "${1:-}" != "--no-launch" ]; then bash "$HOME/fb.sh"; fi
