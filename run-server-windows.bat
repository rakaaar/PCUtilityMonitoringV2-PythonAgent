@echo off
cd /d %~dp0
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-server.txt
if not exist .env copy .env.example .env
python start_server.py
pause
