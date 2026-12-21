@echo off
rem Builds dist\YouTubeTranscriptExtractor.exe (a single file, no console window).
python -m pip install -r requirements-dev.txt || exit /b 1
python -m PyInstaller --noconfirm --onefile --windowed --collect-all customtkinter --name YouTubeTranscriptExtractor app.py || exit /b 1
echo.
echo Done: dist\YouTubeTranscriptExtractor.exe
