@echo off
rem Builds the Windows app and its installer into dist\.
rem The installer step needs Inno Setup 6: https://jrsoftware.org/isdl.php
setlocal
python -m pip install -r requirements-dev.txt || exit /b 1
for /f %%v in ('python tools\version_file.py build\version_info.txt') do set APP_VERSION=%%v
python -m PyInstaller --noconfirm --clean --windowed --collect-all customtkinter ^
  --version-file build\version_info.txt --name YouTubeTranscriptExtractor app.py || exit /b 1

set ISCC=iscc
where iscc >nul 2>nul || set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
%ISCC% /DAppVersion=%APP_VERSION% installer\installer.iss || (
  echo Inno Setup was not found or failed. The app itself is in dist\YouTubeTranscriptExtractor\
  exit /b 1
)
echo.
echo Done: dist\YouTubeTranscriptExtractor-Setup-%APP_VERSION%.exe
