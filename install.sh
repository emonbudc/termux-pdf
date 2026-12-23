#!/data/data/com.termux/files/usr/bin/bash
# termux-pdf installer — Termux (Android arm64)
# ব্যবহার: curl -fsSL https://raw.githubusercontent.com/emonbudc/termux-pdf/main/install.sh | bash
# অথবা clone করে: ./install.sh
set -e

REPO="emonbudc/termux-pdf"
WHEEL="pymupdf_lite-2.3-cp314-abi3-android_24_arm64_v8a.whl"
WHEEL_URL="https://github.com/${REPO}/releases/download/v1.0.0/${WHEEL}"
SCRIPT_URL="https://raw.githubusercontent.com/${REPO}/main/termux-pdf.py"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"

echo "===== termux-pdf installer ====="

# 1) Python আছে কিনা / version
if ! command -v python3 >/dev/null 2>&1; then
    echo "Python নেই, ইনস্টল হচ্ছে..."
    pkg update -y && pkg install -y python curl
fi
PYVER=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
echo "Python version: ${PYVER}"
case "${PYVER}" in
    3.14|3.15|3.16) ;;
    *)
        echo "⚠ এই wheel-এর জন্য Python 3.14 লাগবে (আপনার ${PYVER})। Upgrade হচ্ছে..."
        pkg update -y && pkg install -y python
        PYVER=$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
        echo "Upgrade-এর পর Python: ${PYVER}"
        ;;
esac

command -v curl >/dev/null 2>&1 || pkg install -y curl

# 2) Storage permission
if [ ! -d "$HOME/storage/downloads" ]; then
    echo "Storage permission চাওয়া হচ্ছে — Allow দিন..."
    termux-setup-storage || true
fi

# 3) PyMuPDF wheel (আগে থেকে থাকলে বাদ)
if python3 -c 'import pymupdf' >/dev/null 2>&1; then
    echo "PyMuPDF আগে থেকেই ইনস্টল আছে, বাদ দেওয়া হলো।"
else
    echo "PyMuPDF wheel ডাউনলোড হচ্ছে (~44 MB)..."
    TMP_WHEEL="$(mktemp -d)/${WHEEL}"
    curl -fL --progress-bar -o "${TMP_WHEEL}" "${WHEEL_URL}"
    echo "ইনস্টল হচ্ছে..."
    pip install "${TMP_WHEEL}"
    rm -rf "$(dirname "${TMP_WHEEL}")"
fi

# 4) termux-pdf executable
echo "termux-pdf বসানো হচ্ছে..."
if [ -f "$(dirname "$0")/termux-pdf.py" ]; then
    cp "$(dirname "$0")/termux-pdf.py" "${PREFIX_DIR}/bin/termux-pdf"
else
    curl -fsSL -o "${PREFIX_DIR}/bin/termux-pdf" "${SCRIPT_URL}"
fi
chmod +x "${PREFIX_DIR}/bin/termux-pdf"

# 5) যাচাই
python3 -c 'import pymupdf; print("PyMuPDF", pymupdf.__version__, "ঠিক আছে")'
echo ""
echo "✓ ইনস্টল সম্পন্ন!"
echo "চালাতে লিখুন:  termux-pdf"
