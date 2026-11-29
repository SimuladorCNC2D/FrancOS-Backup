@echo off
chcp 65001 >nul
echo === FrancOS Backup: crear el .exe ===
py -m pip install --upgrade pyinstaller pillow pystray
for /f %%v in ('py -c "import motor; print(motor.VERSION)"') do set VER=%%v
echo Version: %VER%
if not exist FrancOS_Backup.ico py generar_icono.py
py -m PyInstaller --noconsole --onefile --clean --name "FrancOS_Backup_%VER%" ^
  --icon "FrancOS_Backup.ico" ^
  --add-data "FrancOS_Backup.ico;." --add-data "FrancOS_Backup.png;." --add-data "previews;previews" ^
  --hidden-import pystray._win32 --hidden-import en_gui --hidden-import en_motor FrancoBackup.py
echo.
if exist "dist\FrancOS_Backup_%VER%.exe" (echo LISTO: dist\FrancOS_Backup_%VER%.exe) else (echo Algo fallo, revisa los mensajes de arriba.)
pause
