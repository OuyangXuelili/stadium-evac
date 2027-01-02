@echo off
rem Bam dup de chay: cai thu vien neu thieu, mo web, API va chuong trinh chay mo phong, mo trinh duyet.
rem Cho may khac cung wifi gui du lieu vao API: mo cua so lenh tai day roi go  run.cmd wifi . Trang web van chi mo duoc tren may nay.
set "HOST=127.0.0.1"
if /i "%~1"=="wifi" set "HOST=0.0.0.0"
cd /d "%~dp0backend"
call uv sync -q
rem File backend\.env co dong DATABASE_URL thi dung PostgreSQL trong Docker, khong co thi dung SQLite. Khoa Gemini cung de trong file nay.
set "ENVFILE="
if exist .env (
  set "ENVFILE=--env-file .env"
  findstr /b "DATABASE_URL=" .env >nul && (docker compose -f "%~dp0docker-compose.yml" up -d --wait db || (echo Chua mo duoc PostgreSQL. Hay mo Docker Desktop roi chay lai. & pause & exit /b 1))
)
rem Mo phong chay o cua so rieng: tat API thi luot dang chay van xong. EVAC_WORKERS la so luot cung luc.
start "Mo phong - dong cua so nay de dung" cmd /k "uv run --no-sync %ENVFILE% python worker.py"
start "API - dong cua so nay de tat" cmd /k "set "EVAC_WORKERS=0" && .venv\Scripts\python.exe -m uvicorn api.main:app --host %HOST% --port 8001 %ENVFILE%"
cd /d "%~dp0frontend"
call npm install --silent
rem Chieu ban da dong goi: hinh 3D muot hon han che do lap trinh.
call npm run build || (echo Chua dong goi duoc web. & pause & exit /b 1)
start "Web - dong cua so nay de tat" cmd /k "set "EVAC_API=http://127.0.0.1:8001" && npm run preview -- --port 5174 --strictPort"
start http://localhost:5174
