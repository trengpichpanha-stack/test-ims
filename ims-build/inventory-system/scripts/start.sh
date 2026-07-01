#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# IMS Quick-Start Script
# Usage: chmod +x scripts/start.sh && ./scripts/start.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

echo ""
echo "╔══════════════════════════════════════════════╗"
echo "║   Inventory Management System — Docker Boot  ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# Check Docker is running
if ! docker info > /dev/null 2>&1; then
  echo "❌ Docker is not running. Please start Docker first."
  exit 1
fi

echo "→ Pulling/building images..."
docker-compose build --no-cache

echo ""
echo "→ Starting services (db, redis, web, celery, nginx)..."
docker-compose up -d

echo ""
echo "→ Waiting for services to become healthy..."
sleep 8

echo ""
echo "✓ All services started."
echo ""
echo "┌─────────────────────────────────────────────────────┐"
echo "│  Application:  http://localhost/                    │"
echo "│  Admin Panel:  http://localhost/admin/              │"
echo "│  API Docs:     http://localhost/api/docs/           │"
echo "│                                                     │"
echo "│  Credentials:  admin / admin123                     │"
echo "└─────────────────────────────────────────────────────┘"
echo ""
echo "→ Logs: docker-compose logs -f web"
echo "→ Stop: docker-compose down"
echo ""
