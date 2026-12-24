@echo off
rem Bam dup de chay: cai thu vien neu thieu, mo web, API va chuong trinh chay mo phong, mo trinh duyet.
cd /d "%~dp0backend"
call uv sync -q
rem Co file backend\.env thi dung PostgreSQL trong Docker, khong co thi dung SQLite.
set "ENVFILE="
if exist .env (
  set "ENVFILE=--env-file .env"
  docker compose -f "%~dp0docker-compose.yml" up -d --wait db || (echo Chua mo duoc PostgreSQL. Hay mo Docker Desktop roi chay lai. & pause & exit /b 1)
)
rem Mo phong chay o cua so rieng: tat API thi luot dang chay van xong. EVAC_WORKERS la so luot cung luc.
start "Mo phong - dong cua so nay de dung" cmd /k "uv run --no-sync %ENVFILE% python worker.py"
start "API - dong cua so nay de tat" cmd /k "set "EVAC_WORKERS=0" && .venv\Scripts\python.exe -m uvicorn api.main:app --port 8001 %ENVFILE%"
cd /d "%~dp0frontend"
call npm install --silent
start "Web - dong cua so nay de tat" cmd /k "set "EVAC_API=http://127.0.0.1:8001" && npm run dev -- --port 5174"
start http://localhost:5174
