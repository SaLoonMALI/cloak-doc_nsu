# -*- mode: python ; coding: utf-8 -*-
import os
import tkinterdnd2

block_cipher = None

# Находим путь к нативным библиотекам tkinterdnd2
tkdnd_dir = os.path.join(os.path.dirname(tkinterdnd2.__file__), 'tkdnd')

# Собираем все данные (шрифты, модели, библиотеки dnd)
datas = [
    ('app/ui/theme.py', 'app/ui'),
    (tkdnd_dir, 'tkinterdnd2/tkdnd'),
]

# Если у вас есть папка resources, раскомментируйте:
# datas.append(('resources', 'resources'))

a = Analysis(
    ['app/ui/app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=[
        'customtkinter',
        'tkinterdnd2',
        'PIL',
        'PIL.Image',
        'PIL.ImageTk',
        'easyocr',
        'easyocr.easyocr',
        'fitz',
        'PyMuPDF',
        'natasha',
        'docx',
        'cv2',
        'numpy',
        'sqlite3',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'scipy',
        'pytest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Для Windows:
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='CloakDoc',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # Убираем консольное окно (поставьте True для отладки)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # Укажите путь к .ico, если есть: icon='app/ui/icon.ico'
)

# Альтернатива для onedir (рекомендуется для стабильности):
# exe = COLLECT(
#     exe,
#     a.binaries,
#     a.zipfiles,
#     a.datas,
#     strip=False,
#     upx=True,
#     upx_exclude=[],
#     name='CloakDoc',
# )
