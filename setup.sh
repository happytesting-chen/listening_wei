#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo "  听写 Setup — venv + dependencies"
echo "============================================"

# --- Check Python ---
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        PYTHON="$cmd"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "ERROR: Python 3 not found. Please install Python 3.9+ first."
    exit 1
fi

PY_VER=$($PYTHON --version 2>&1)
echo "Found: $PY_VER"

# --- Create virtual environment ---
if [ ! -d "venv" ]; then
    echo ""
    echo "[1/4] Creating virtual environment..."
    $PYTHON -m venv venv
    echo "      Created ./venv"
else
    echo ""
    echo "[1/4] Virtual environment already exists, reusing ./venv"
fi

# --- Activate ---
echo "[2/4] Activating virtual environment..."
source venv/bin/activate

# --- Upgrade pip ---
echo "[3/4] Upgrading pip + setuptools..."
pip install --upgrade pip setuptools --quiet

# --- Install dependencies (skip if requirements.txt hasn't changed) ---
MARKER="venv/.deps_installed"
if [ -f "$MARKER" ] && [ "$MARKER" -nt "requirements.txt" ]; then
    echo "[4/4] Dependencies already installed, skipping."
else
    echo "[4/4] Installing dependencies..."
    pip install -r requirements.txt --quiet
    touch "$MARKER"
fi

# --- Check ffmpeg ---
echo ""
if command -v ffmpeg &>/dev/null; then
    echo "ffmpeg: $(ffmpeg -version 2>&1 | head -1)"
else
    echo "WARNING: ffmpeg not found!"
    echo "  Audio generation requires ffmpeg. Install it:"
    echo "    WSL/Ubuntu:  sudo apt update && sudo apt install -y ffmpeg"
    echo "    macOS:       brew install ffmpeg"
    echo "    Windows:     choco install ffmpeg  OR  scoop install ffmpeg"
fi

echo ""
echo "============================================"
echo "  Setup complete!"
echo "============================================"
echo ""
echo "  Activate the environment:"
echo "    source venv/bin/activate"
echo ""
echo "  Run the web app:"
echo "    python app.py"
echo "    Then open http://localhost:9000"
echo ""
echo ""
