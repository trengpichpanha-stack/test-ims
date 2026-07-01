@echo off
echo.
echo Stopping Inventory Management System...
docker-compose down
echo.
echo All services stopped.
echo.
echo To also delete all data (full reset): docker-compose down -v
echo.
pause
