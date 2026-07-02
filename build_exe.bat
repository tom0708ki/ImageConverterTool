@echo off
setlocal
cd /d "%~dp0"
python -m PyInstaller --noconfirm --clean image_converter_tool.spec
echo.
echo Build finished. Check the dist folder.
endlocal
