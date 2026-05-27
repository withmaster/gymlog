@echo off
echo GymLog 시작 중...
echo http://localhost:8000 에서 실행됩니다
echo 종료하려면 Ctrl+C 를 누르세요
cd /d "%~dp0"
python main.py
pause
