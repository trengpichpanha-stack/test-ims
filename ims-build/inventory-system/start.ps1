# Inventory Management System - PowerShell Startup Script
# Usage: Right-click → "Run with PowerShell"
#   OR from terminal: powershell -ExecutionPolicy Bypass -File start.ps1

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host " ======================================================" -ForegroundColor Cyan
Write-Host "   Inventory Management System - Docker Startup" -ForegroundColor Cyan
Write-Host " ======================================================" -ForegroundColor Cyan
Write-Host ""

# ── Check Docker installed ───────────────────────────────────────────────────
if (-not (Get-Command "docker" -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] Docker is not installed." -ForegroundColor Red
    Write-Host "        Download Docker Desktop: https://www.docker.com/products/docker-desktop/" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# ── Check Docker daemon is running ───────────────────────────────────────────
try {
    docker info | Out-Null
} catch {
    Write-Host "[ERROR] Docker Desktop is not running." -ForegroundColor Red
    Write-Host "        Start Docker Desktop from the system tray and try again." -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "[1/3] Building Docker images..." -ForegroundColor Green
Write-Host "      (First run takes 3-5 minutes — downloading base images and packages)" -ForegroundColor Gray
Write-Host ""

docker-compose build --no-cache
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Build failed. Check the output above." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "[2/3] Starting all services (db, redis, web, celery, nginx)..." -ForegroundColor Green
docker-compose up -d
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Failed to start services." -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "[3/3] Waiting for services to initialise..." -ForegroundColor Green
Start-Sleep -Seconds 15

# ── Health check: wait until web responds ────────────────────────────────────
Write-Host "      Checking web service health..." -ForegroundColor Gray
$maxAttempts = 10
$attempt = 0
$ready = $false

while ($attempt -lt $maxAttempts -and -not $ready) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost/accounts/login/" -TimeoutSec 3 -ErrorAction SilentlyContinue
        if ($response.StatusCode -eq 200) { $ready = $true }
    } catch { }
    if (-not $ready) {
        $attempt++
        Write-Host "      Attempt $attempt/$maxAttempts - waiting..." -ForegroundColor Gray
        Start-Sleep -Seconds 4
    }
}

Write-Host ""
Write-Host " ======================================================" -ForegroundColor Green
Write-Host "   System is ready!" -ForegroundColor Green
Write-Host " ======================================================" -ForegroundColor Green
Write-Host ""
Write-Host "   Application :  http://localhost/" -ForegroundColor Cyan
Write-Host "   Admin Panel :  http://localhost/admin/" -ForegroundColor Cyan
Write-Host "   API Docs    :  http://localhost/api/docs/" -ForegroundColor Cyan
Write-Host ""
Write-Host "   Username    :  admin" -ForegroundColor White
Write-Host "   Password    :  admin123" -ForegroundColor White
Write-Host ""
Write-Host " ======================================================" -ForegroundColor Green
Write-Host ""
Write-Host "   Useful commands:" -ForegroundColor Gray
Write-Host "     View logs  :  docker-compose logs -f web" -ForegroundColor Gray
Write-Host "     Stop       :  docker-compose down" -ForegroundColor Gray
Write-Host "     Full reset :  docker-compose down -v" -ForegroundColor Gray
Write-Host ""

# Try to open the browser automatically
try {
    Start-Process "http://localhost/"
} catch { }

Read-Host "Press Enter to exit"
