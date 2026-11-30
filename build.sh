#!/bin/bash
echo "[1/3] Cleaning previous builds..."
rm -rf build dist cloak_doc.spec

echo "[2/3] Installing dependencies..."
pip install pyinstaller customtkinter tkinterdnd2

echo "[3/3] Building executable..."
pyinstaller cloak_doc.spec

echo ""
echo "=========================================="
echo "Сборка завершена!"
echo "Ищите готовое приложение в папке: dist/CloakDoc/"
echo "=========================================="
