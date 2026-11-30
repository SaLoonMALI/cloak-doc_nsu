@echo off
echo [1/3] Cleaning previous builds...
rmdir /s /q build dist
del cloak_doc.spec

echo [2/3] Installing dependencies...
pip install pyinstaller customtkinter tkinterdnd2

echo [3/3] Building executable...
pyinstaller cloak_doc.spec

echo.
echo ==========================================
echo Сборка завершена! 
echo Ищите готовое приложение в папке: dist\CloakDoc\
echo ==========================================
pause
