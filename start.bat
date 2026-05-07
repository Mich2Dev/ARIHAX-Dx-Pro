@echo off
title ARHIAX Dx — Setup y arranque
chcp 65001 >nul 2>&1

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║         ARHIAX Dx Platform               ║
echo  ║         Setup + Arranque completo        ║
echo  ╚══════════════════════════════════════════╝
echo.

:: ── Verificar Docker ─────────────────────────────────────────────────────────
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Docker Desktop no esta corriendo.
    echo         Abrelo y vuelve a ejecutar este script.
    pause
    exit /b 1
)

:: ── Verificar Node.js ────────────────────────────────────────────────────────
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js no esta instalado.
    echo         Descargalo en https://nodejs.org
    pause
    exit /b 1
)

:: ── Verificar .env ───────────────────────────────────────────────────────────
if not exist .env (
    echo [AVISO] No se encontro .env — copiando desde .env.example...
    copy .env.example .env >nul
    echo         Edita .env y agrega GEMINI_API_KEY si tienes una.
    echo.
)

:: ── 1. Instalar dependencias del frontend ────────────────────────────────────
echo [1/3] Instalando dependencias del frontend...
if not exist front\node_modules (
    pushd front
    call npm install --silent
    if %errorlevel% neq 0 (
        echo [ERROR] npm install fallo.
        popd
        pause
        exit /b 1
    )
    popd
    echo       OK — dependencias instaladas
) else (
    echo       OK — ya instaladas
)

:: ── 2. Backend: levantar con Docker ──────────────────────────────────────────
echo.
echo [2/3] Levantando servicios Docker...
docker compose up -d
if %errorlevel% neq 0 (
    echo [ERROR] docker compose fallo.
    echo         Revisa los logs con: docker compose logs
    pause
    exit /b 1
)
echo       OK — API en http://localhost:8000
echo       OK — Governance en http://localhost:8088
echo       OK — PostgreSQL en localhost:5434
echo       OK — Redis en localhost:6380

:: ── 3. Encontrar puerto libre para el frontend ───────────────────────────────
echo.
echo [3/3] Iniciando frontend Next.js...

set FRONT_PORT=0
for %%p in (3000 3002 3003 3004 3005 3006 3007 3008 3009) do (
    if "!FRONT_PORT!"=="0" (
        netstat -aon 2>nul | findstr /C:":%%p " | findstr "LISTENING" >nul 2>&1
        if errorlevel 1 (
            set FRONT_PORT=%%p
        )
    )
)

:: Habilitar delayed expansion para leer la variable dentro del loop
setlocal enabledelayedexpansion
set FRONT_PORT=0
for %%p in (3000 3002 3003 3004 3005 3006 3007 3008 3009) do (
    if "!FRONT_PORT!"=="0" (
        netstat -aon 2>nul | findstr /C:":%%p " | findstr "LISTENING" >nul 2>&1
        if errorlevel 1 (
            set FRONT_PORT=%%p
        )
    )
)

if "!FRONT_PORT!"=="0" (
    echo [ERROR] No se encontro un puerto libre entre 3000-3009.
    pause
    exit /b 1
)

:: Actualizar el puerto en package.json
powershell -Command "(Get-Content front\package.json) -replace '\"next dev --port \d+\"', '\"next dev --port !FRONT_PORT!\"' | Set-Content front\package.json" >nul 2>&1

start "ARHIAX Frontend" cmd /k "cd /d %~dp0front && npm run dev"
echo       OK — Frontend en http://localhost:!FRONT_PORT!

:: ── Resumen ───────────────────────────────────────────────────────────────────
echo.
echo  ╔══════════════════════════════════════════╗
echo  ║  Listo. Abre el navegador en:            ║
echo  ║                                          ║
echo  ║    http://localhost:!FRONT_PORT!                 ║
echo  ║                                          ║
echo  ║  Login:  admin@sinergia.co               ║
echo  ║  Pass:   test1234                        ║
echo  ╚══════════════════════════════════════════╝
echo.
echo  Comandos utiles:
echo    Ver logs:    docker compose logs -f
echo    Detener:     docker compose down
echo.
endlocal
pause
