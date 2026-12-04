#!/bin/sh
# Song Shape launcher for macOS/Linux (M1). Windows users double-click Start-SongShape.cmd.
# Prints "What gets installed", optionally fetches Kim Vocal 2 after you type YES,
# then serves the CPU app at http://127.0.0.1:8765/ if node is available.
set -eu
APP=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
VERSION=v0.2.12-dev
echo "Song Shape $VERSION"
echo "App folder: $APP"
echo
echo "What gets installed"
echo "  In the folder: the Song Shape app, this launcher, and the local helper."
echo "  Optional download (only after you type YES): Kim Vocal 2 by Kimberley Jensen,"
echo "  MIT license, about 871 MB, from Hugging Face at a pinned revision, then SHA-256 checked."
echo "  You install yourself: Python 3.10-3.12, optional NVIDIA driver, ffmpeg (LGPL build recommended)."
echo "  The CPU app works without the model download. If you later run the vocal rip on the CPU"
echo "  instead of an NVIDIA GPU, it can take a long time; the app will warn you again first."
echo "  There is no tip or donation button. Songs stay on this computer."
echo

TOOLS="${SONGSHAPE_TOOLS:-}"
if [ -z "$TOOLS" ]; then
  if [ -d "$APP/../SongShape_Tools" ]; then
    TOOLS=$(CDPATH= cd -- "$APP/../SongShape_Tools" && pwd)
  else
    TOOLS="$APP/SongShape_Tools"
  fi
fi
MODELS="$TOOLS/models"
DOWNLOADER="$APP/tools/models/download_models.py"

download_models() {
  if [ ! -f "$DOWNLOADER" ]; then
    echo "Model downloader not found at $DOWNLOADER"
    return 1
  fi
  if [ -f "$MODELS/MelBandRoformer.ckpt" ]; then
    echo "Checking Kim Vocal 2 already in $MODELS ..."
    python3 "$DOWNLOADER" --dest "$MODELS" --check --model kim-vocal-2 && return 0
    echo "Existing file failed the hash check."
  fi
  echo "Kim Vocal 2 is not ready in $MODELS (about 871 MB, MIT, Kimberley Jensen)."
  echo "The CPU app works without it. Type YES to accept the MIT license and download it from Hugging Face, or press Enter to skip."
  printf '> '
  read -r ans || ans=
  if [ "$ans" = "YES" ]; then
    mkdir -p "$MODELS"
    python3 "$DOWNLOADER" --dest "$MODELS" --confirm --model kim-vocal-2 || {
      echo "Model download failed or was incomplete. The CPU app will still open."
      return 1
    }
  else
    echo "Skipped the model download. You can run: python3 tools/models/download_models.py --dest \"$MODELS\" --confirm"
  fi
}

if [ "${1:-}" = "--check-only" ]; then
  python3 "$DOWNLOADER" --list
  if [ -d "$MODELS" ]; then
    python3 "$DOWNLOADER" --dest "$MODELS" --check || true
  else
    echo "No models folder yet at $MODELS"
  fi
  exit 0
fi

if [ "${1:-}" = "--skip-download" ]; then
  echo "Skipping the optional model download. The CPU app will start."
elif [ "${1:-}" = "--download" ]; then
  echo "Use the interactive prompt (no args) or: python3 tools/models/download_models.py --dest DIR --confirm"
  exit 2
else
  download_models || true
fi

PORT="${SONGSHAPE_PORT:-8765}"
if command -v node >/dev/null 2>&1; then
  echo "CPU app: http://127.0.0.1:${PORT}/  (this computer only). Leave this running; Ctrl+C to stop."
  exec node "$APP/tools/serve-local.js" "$PORT"
fi
echo "Node was not found. Open $APP/index.html in your browser for the CPU app."
exit 0
