#!/bin/bash
# =============================================================================
# Inventory Management System — RHEL 10 Deployment Script
# Run from inside the inventory-system folder:
#   chmod +x deploy_rhel.sh && sudo ./deploy_rhel.sh
# =============================================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

log()  { echo -e "${GREEN}[OK]${NC} $1"; }
warn() { echo -e "${YELLOW}[!!]${NC} $1"; }
err()  { echo -e "${RED}[ERR]${NC} $1"; exit 1; }
info() { echo -e "${CYAN}[->]${NC} $1"; }

echo ""
echo "============================================="
echo "  IMS - RHEL 10 Deployment Script"
echo "============================================="
echo ""

# Must run as root
if [ "$EUID" -ne 0 ]; then
  err "Please run as root: sudo ./deploy_rhel.sh"
fi

DEPLOY_DIR="/opt/inventory-system"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Step 1 — System update
info "Step 1/8 - Updating system packages..."
dnf update -y -q
log "System updated"

# Step 2 — Install basic tools
info "Step 2/8 - Installing tools..."
dnf install -y curl wget unzip git python3
log "Tools installed"

# Step 3 — Install Docker
info "Step 3/8 - Installing Docker..."
if command -v docker &>/dev/null; then
  warn "Docker already installed: $(docker --version)"
else
  dnf config-manager --add-repo https://download.docker.com/linux/rhel/docker-ce.repo
  dnf install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
  log "Docker installed"
fi

systemctl start docker
systemctl enable docker
log "Docker started and enabled on boot"

# Add current user to docker group
REAL_USER=$(logname 2>/dev/null || echo "$SUDO_USER")
if [ -n "$REAL_USER" ] && [ "$REAL_USER" != "root" ]; then
  usermod -aG docker "$REAL_USER"
  log "Added $REAL_USER to docker group"
fi

# Step 4 — Firewall
info "Step 4/8 - Opening firewall ports..."
if systemctl is-active --quiet firewalld; then
  firewall-cmd --permanent --add-service=http
  firewall-cmd --permanent --add-service=https
  firewall-cmd --permanent --add-port=8000/tcp
  firewall-cmd --reload
  log "Ports 80, 443, 8000 opened"
else
  warn "firewalld not running - skipping firewall"
fi

# Step 5 — SELinux
info "Step 5/8 - Configuring SELinux..."
if command -v getenforce &>/dev/null && [ "$(getenforce)" != "Disabled" ]; then
  setsebool -P container_manage_cgroup 1 2>/dev/null || true
  log "SELinux configured for Docker"
else
  warn "SELinux disabled - skipping"
fi

# Step 6 — Deploy files
info "Step 6/8 - Deploying project files..."
mkdir -p "$DEPLOY_DIR"

if [ "$SCRIPT_DIR" != "$DEPLOY_DIR" ]; then
  cp -r "$SCRIPT_DIR"/. "$DEPLOY_DIR/"
  log "Files copied to $DEPLOY_DIR"
fi

cd "$DEPLOY_DIR"

# Apply SELinux labels so Docker can read the volumes
chcon -Rt svirt_sandbox_file_t "$DEPLOY_DIR" 2>/dev/null && \
  log "SELinux volume labels applied" || \
  warn "SELinux label not applied (may not be needed)"

# Step 7 — Environment config
info "Step 7/8 - Configuring environment for production..."
SERVER_IP=$(hostname -I | awk '{print $1}')

SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(50))" 2>/dev/null || \
         cat /proc/sys/kernel/random/uuid | tr -d '-')

sed -i "s|your-very-secret-key-change-in-production-min-50-chars|$SECRET|g" .env
sed -i "s|DEBUG=True|DEBUG=False|g" .env
sed -i "s|ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0|ALLOWED_HOSTS=localhost,127.0.0.1,$SERVER_IP|g" .env

log "Environment configured for IP: $SERVER_IP"

# Step 8 — Build and run
info "Step 8/8 - Building and starting containers..."
docker compose down 2>/dev/null || true
docker compose up --build -d
log "All containers started"

# Install systemd service for auto-start on reboot
cat > /etc/systemd/system/inventory-ims.service << SYSTEMD_EOF
[Unit]
Description=Inventory Management System
Requires=docker.service
After=docker.service network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=$DEPLOY_DIR
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=120

[Install]
WantedBy=multi-user.target
SYSTEMD_EOF

systemctl daemon-reload
systemctl enable inventory-ims.service
log "Systemd auto-start service installed"

# Wait for app to be ready
echo ""
info "Waiting for application to become ready (up to 60s)..."
for i in $(seq 1 20); do
  STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost/accounts/login/ 2>/dev/null || echo "000")
  if [ "$STATUS" = "200" ] || [ "$STATUS" = "302" ]; then
    break
  fi
  echo -n "."
  sleep 3
done
echo ""

# Done
echo ""
echo "============================================="
echo "  Deployment Complete!"
echo "============================================="
echo ""
echo "  App URL  : http://$SERVER_IP/"
echo "  Admin    : http://$SERVER_IP/admin/"
echo "  API Docs : http://$SERVER_IP/api/docs/"
echo ""
echo "  Username : admin"
echo "  Password : admin123"
echo ""
echo "  Commands:"
echo "    View logs : docker compose -f $DEPLOY_DIR/docker-compose.yml logs -f web"
echo "    Stop      : docker compose -f $DEPLOY_DIR/docker-compose.yml down"
echo "    Restart   : systemctl restart inventory-ims"
echo "    Status    : docker compose -f $DEPLOY_DIR/docker-compose.yml ps"
echo ""
