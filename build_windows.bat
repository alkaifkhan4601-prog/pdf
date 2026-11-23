@echo off
REM ===== PDF Viewer - Windows build script =====
REM Step 1: Python install hona chahiye (python.org, "Add to PATH" tick karein)
REM Step 2: Is file par double-click karein.

echo Installing requirements...
python -m pip install --upgrade pip
python -m pip install pymupdf pillow pyinstaller

echo Building PDFViewer.exe ...
python -m PyInstaller --noconfirm --onedir --windowed --name PDFViewer pdf_viewer.py

echo.
echo Done! Aapka app yahan hai: dist\PDFViewer\PDFViewer.exe
echo.
echo Ab installer (Setup.exe) banane ke liye:
echo   1. Inno Setup install karein: https://jrsoftware.org/isdl.php
echo   2. installer.iss file ko Inno Setup mein open karein
echo   3. Build ^> Compile dabayein
echo   4. Output\PDFViewer_Setup.exe ban jayega - ye install karein / share karein
pause
