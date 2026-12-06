@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Khong tim thay moi truong .venv. Xem huong dan trong README.md.
  pause
  exit /b 1
)
echo Mo trinh duyet tai http://127.0.0.1:8000
echo Giu cua so nay mo. Nhan Ctrl+C de dung web.
".venv\Scripts\python.exe" -X utf8 -m cvjd_gnn web --port 8000
pause
