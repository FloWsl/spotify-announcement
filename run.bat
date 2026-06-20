@echo off
REM Launch the announcer using this folder's venv. Keeps a console window open
REM so you can see output / errors. Use start-hidden.vbs for silent autostart.
cd /d "%~dp0"
".venv\Scripts\python.exe" "%~dp0spotify_announce.py"
pause
