#!/bin/bash
# =============================================================
# Generate self-signed SSL certificate for IMS
# Run from inside the inventory-system folder:
#   chmod +x setup_ssl.sh && ./setup_ssl.sh
# =============================================================

set -e

GREEN='\033[0;32m'
CYAN='\033[0;36m'
NC='\033[0m'

log()  { echo -e "${GREEN}[OK]${NC} $1"; }
info() { echo -e "${CYAN}[->]${NC} $1"; }

# Get server IP automatically
SERVER_IP=$(hostname -I | awk '{print $1}')

echo ""
echo "============================================="
echo "  IMS - SSL Certificate Setup"
echo "============================================="
echo ""

# Create certs directory
info "Creating certs directory..."
mkdir -p nginx/certs

# Generate self-signed certificate
info "Generating self-signed SSL certificate for IP: $SERVER_IP ..."
openssl req -x509 -nodes -days 3650 \
  -newkey rsa:2048 \
  -keyout nginx/certs/key.pem \
  -out nginx/certs/cert.pem \
  -subj "/C=KH/ST=PhnomPenh/L=PhnomPenh/O=IMS/OU=IT/CN=$SERVER_IP" \
  -addext "subjectAltName=IP:$SERVER_IP,IP:127.0.0.1,DNS:localhost"

log "Certificate generated (valid 10 years)"

# Open firewall port 443
info "Opening firewall port 443..."
if systemctl is-active --quiet firewalld; then
  firewall-cmd --permanent --add-service=https
  firewall-cmd --permanent --add-port=443/tcp
  firewall-cmd --reload
  log "Firewall port 443 opened"
else
  echo "  firewalld not running - skipping"
fi

# Update .env - set ALLOWED_HOSTS
info "Updating ALLOWED_HOSTS in .env..."
sed -i "s|ALLOWED_HOSTS=.*|ALLOWED_HOSTS=*|g" .env
log ".env updated"

# Restart containers
info "Restarting containers with HTTPS..."
docker compose down
docker compose up -d

echo ""
echo "============================================="
echo "  SSL Setup Complete!"
echo "============================================="
echo ""
echo "  Access your app at:"
echo ""
echo "  https://$SERVER_IP/"
echo "  https://$SERVER_IP/admin/"
echo "  https://$SERVER_IP/api/docs/"
echo ""
echo "  NOTE: Your browser will show a warning"
echo "  'Your connection is not private' because"
echo "  the certificate is self-signed."
echo ""
echo "  Click 'Advanced' -> 'Proceed to $SERVER_IP'"
echo "  to continue. This is safe on your local network."
echo ""
