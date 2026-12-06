@echo off
setlocal
set "CARSYSTEM_SOURCE="
if not "%~1"=="" set "CARSYSTEM_SOURCE=%~f1"
cd /d "%~dp0"
where node.exe >nul 2>&1 || (echo Se requiere Node.js 20.19+ o 22.12+. & exit /b 1)
where npm.cmd >nul 2>&1 || (echo No se encontro npm. & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
  python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
  if errorlevel 1 (
    py -3 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>&1
    if errorlevel 1 (
      if not exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (echo Se requiere Python 3.11 o superior. & exit /b 1)
      "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m venv .venv || exit /b 1
    ) else (
      py -3 -m venv .venv || exit /b 1
    )
  ) else (
    python -m venv .venv || exit /b 1
  )
)
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt || exit /b 1
call npm.cmd --prefix frontend ci --no-audit --no-fund || exit /b 1
call npm.cmd --prefix frontend run build || exit /b 1
if not defined CARSYSTEM_SOURCE if exist "data\raw\DATOS.xlsx" set "CARSYSTEM_SOURCE=data\raw\DATOS.xlsx"
if not defined CARSYSTEM_SOURCE if exist "%USERPROFILE%\Downloads\DATOS.xlsx" set "CARSYSTEM_SOURCE=%USERPROFILE%\Downloads\DATOS.xlsx"
if defined CARSYSTEM_SOURCE (
  ".venv\Scripts\python.exe" -m backend.app.cli init --source "%CARSYSTEM_SOURCE%" || exit /b 1
) else (
  ".venv\Scripts\python.exe" -m backend.app.cli init || exit /b 1
)
echo Carsystem 360 en http://127.0.0.1:8000
".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
