#!/bin/bash
set -euo pipefail

# ESGO Launcher - PyInstaller Build Script
# Tek binary (executable) üretir; AI_GUIDELINES.md Rule 5/23/25 uyumlu.

echo "--- ESGO Build Süreci Başlatılıyor ---"

# 0. Doğru dizinde miyiz?
if [[ ! -f "esgo_cli.py" ]]; then
    echo "[HATA] esgo_cli.py bulunamadı. Proje kök dizininden çalıştırın: ~/Projects/ESGO-Launcher"
    exit 1
fi

# 1. Python / venv seçimi (PEP 668 uyumlu)
if [[ -x "venv/bin/python" ]]; then
    PY="venv/bin/python"
    PI="venv/bin/pyinstaller"
    echo "[BİLGİ] venv bulundu — $PY kullanılacak."
elif [[ -d "venv" ]]; then
    echo "[BİLGİ] venv bulundu, aktif ediliyor..."
    # shellcheck disable=SC1091
    source venv/bin/activate
    PY="python"
    PI="pyinstaller"
else
    echo "[UYARI] venv bulunamadı. Sistem Python kullanılacak."
    echo "[BİLGİ] Arch/CachyOS PEP 668 hatasından kaçınmak için venv önerilir."
    PY="python3"
    PI="pyinstaller"
fi

if ! "$PY" --version &>/dev/null; then
    echo "[HATA] Python bulunamadı: $PY"
    exit 1
fi
echo "[BİLGİ] Python: $("$PY" --version)"

# 2. PyInstaller kontrolü (venv'e kur, sistem pip'i kirletme)
if ! command -v "$PI" &>/dev/null; then
    echo "[BİLGİ] PyInstaller bulunamadı, yükleniyor..."
    "$PY" -m pip install -r requirements-build.txt
    PI="$PY -m PyInstaller"
fi

# psutil build bağımlılığı kontrolü
if ! "$PY" -c "import psutil" &>/dev/null; then
    echo "[BİLGİ] psutil bulunamadı, yükleniyor..."
    "$PY" -m pip install -r requirements.txt
fi

# 3. Temizlik — sadece artefaktlar, spec korunur (hiddenimports kaybını önle)
echo "[1/3] Eski build artefaktları temizleniyor..."
rm -rf build dist

# 4. Build işlemi (tek CLI binary)
echo "[2/3] PyInstaller çalıştırılıyor... (birkaç dakika sürebilir)"
_build_spec() {
    if [[ "$PI" == *" -m "* ]]; then
        # shellcheck disable=SC2086
        $PY -m PyInstaller --clean $1
    else
        "$PI" --clean $1
    fi
}
if [[ -f "esgo.spec" ]]; then
    echo "[BİLGİ] esgo.spec bulundu — spec üzerinden build ediliyor."
    # spec içindeki hiddenimports/datas güncel olmalı
    _build_spec esgo.spec
else
    echo "[BİLGİ] esgo.spec yok — CLI argümanlarıyla build ediliyor."
    if [[ "$PI" == *" -m "* ]]; then
        $PY -m PyInstaller --onefile --name esgo --clean --add-data "esgo:esgo" --hidden-import psutil esgo_cli.py
    else
        "$PI" --onefile --name esgo --clean --add-data "esgo:esgo" --hidden-import psutil esgo_cli.py
    fi
fi

# 5. Sonuç + smoke test
if [[ -f "dist/esgo" ]]; then
    echo "--------------------------------------"
    echo "[BAŞARILI] ESGO Launcher binary hazır!"
    echo "Dosya: $(pwd)/dist/esgo ($(du -h dist/esgo | cut -f1))"
    if ./dist/esgo --help &>/dev/null; then
        echo "[DOĞRULAMA] Smoke test (--help) başarılı."
    else
        echo "[UYARI] Binary oluştu ancak --help smoke testi başarısız."
    fi
    echo "Çalıştır: ./dist/esgo"
    echo "--------------------------------------"
else
    echo "[HATA] Build başarısız — dist/esgo oluşturulamadı."
    exit 1
fi

