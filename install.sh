#!/data/data/com.termux/files/usr/bin/bash
# termux-pdf installer — Termux (Android arm64)
# Usage: curl -fsSL https://raw.githubusercontent.com/emonbudc/termux-pdf/main/install.sh | bash
# Or from a clone: ./install.sh
set -e

REPO="emonbudc/termux-pdf"
WHEEL="pymupdf_lite-2.3-cp314-abi3-android_24_arm64_v8a.whl"
WHEEL_URL="https://github.com/${REPO}/releases/download/v1.0.0/${WHEEL}"
SCRIPT_URL="https://raw.githubusercontent.com/${REPO}/main/termux-pdf.py"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"

printf '\033[96;1m'
cat <<'BANNER'
  ████████╗███████╗██████╗ ███╗   ███╗██╗   ██╗██╗  ██╗
  ╚══██╔══╝██╔════╝██╔══██╗████╗ ████║██║   ██║╚██╗██╔╝
     ██║   █████╗  ██████╔╝██╔████╔██║██║   ██║ ╚███╔╝
     ██║   ██╔══╝  ██╔══██╗██║╚██╔╝██║██║   ██║ ██╔██╗
     ██║   ███████╗██║  ██║██║ ╚═╝ ██║╚██████╔╝██╔╝ ██╗
     ╚═╝   ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═╝
        ██████╗ ██████╗ ███████╗
        ██╔══██╗██╔══██╗██╔════╝
        ██████╔╝██║  ██║█████╗
        ██╔═══╝ ██║  ██║██╔══╝
        ██║     ██████╔╝██║
        ╚═╝     ╚═════╝ ╚═╝
BANNER
printf '\033[0m'
echo "  Termux PDF installer  •  github.com/emonbudc/termux-pdf"
echo ""

# 1) Python presence / version
if ! command -v python3 >/dev/null 2>&1; then
    echo "Python not found, installing..."
    pkg update -y && pkg install -y python curl
fi
PYVER=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
echo "Python version: ${PYVER}"
case "${PYVER}" in
    3.14|3.15|3.16) ;;
    *)
        echo "⚠ This wheel needs Python 3.14 (you have ${PYVER}). Upgrading..."
        pkg update -y && pkg install -y python
        PYVER=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
        echo "Python after upgrade: ${PYVER}"
        ;;
esac

command -v curl >/dev/null 2>&1 || pkg install -y curl

# 2) Storage permission
if [ ! -d "$HOME/storage/downloads" ]; then
    echo "Requesting storage permission — tap Allow..."
    termux-setup-storage || true
fi

# 3) PyMuPDF wheel (skip if already installed)
if python3 -c 'import pymupdf' >/dev/null 2>&1; then
    echo "PyMuPDF already installed, skipping."
else
    echo "Downloading PyMuPDF wheel (~44 MB)..."
    TMP_WHEEL="$(mktemp -d)/${WHEEL}"
    curl -fL --progress-bar -o "${TMP_WHEEL}" "${WHEEL_URL}"
    echo "Installing..."
    pip install "${TMP_WHEEL}"
    rm -rf "$(dirname "${TMP_WHEEL}")"
fi

# 4) termux-pdf executable
echo "Installing termux-pdf executable..."
if [ -f "$(dirname "$0")/termux-pdf.py" ]; then
    cp "$(dirname "$0")/termux-pdf.py" "${PREFIX_DIR}/bin/termux-pdf"
else
    curl -fsSL -o "${PREFIX_DIR}/bin/termux-pdf" "${SCRIPT_URL}"
fi
chmod +x "${PREFIX_DIR}/bin/termux-pdf"

# 5) Verify
python3 -c 'import pymupdf; print("PyMuPDF", pymupdf.__version__, "OK")'
echo ""
echo "✓ Install complete!"
echo "Run it with:  termux-pdf"
