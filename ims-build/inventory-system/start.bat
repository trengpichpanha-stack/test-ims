@echo off
setlocal

echo.
echo  =====================================================
echo   Inventory Management System - Docker Startup
echo  =====================================================
echo.

REM Check Docker is installed
where docker >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker is not installed or not in PATH.
    echo         Download Docker Desktop from https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)

REM Check Docker is running
docker info >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker Desktop is not running.
    echo         Please start Docker Desktop and try again.
    pause
    exit /b 1
)

echo [1/3] Building Docker images (first run takes 3-5 minutes)...
docker-compose build --no-cache
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Build failed. Check the output above.
    pause
    exit /b 1
)

echo.
echo [2/3] Starting all services...
docker-compose up -d
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to start services.
    pause
    exit /b 1
)

echo.
echo [3/3] Waiting for services to become ready...
timeout /t 12 /nobreak >nul

echo.
echo  =====================================================
echo   System is ready!
echo  =====================================================
echo.
echo   Application :  http://localhost/
echo   Admin Panel :  http://localhost/admin/
echo   API Docs    :  http://localhost/api/docs/
echo.
echo   Username    :  admin
echo   Password    :  admin123
echo  =====================================================
echo.
echo   Useful commands:
echo     View logs  :  docker-compose logs -f web
echo     Stop       :  docker-compose down
echo     Full reset :  docker-compose down -v
echo.

pause
