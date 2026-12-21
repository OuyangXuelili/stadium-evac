@echo off
rem Bam dup de chay: cai thu vien neu thieu, mo API va web, mo trinh duyet.
cd /d "%~dp0backend"
call uv sync -q
start "API - dong cua so nay de tat" cmd /k ".venv\Scripts\python.exe -m uvicorn api.main:app --port 8001"
cd /d "%~dp0frontend"
call npm install --silent
start "Web - dong cua so nay de tat" cmd /k "set "EVAC_API=http://127.0.0.1:8001" && npm run dev -- --port 5174"
start http://localhost:5174
