# IMS — RHEL 10 Deployment Guide

## Files in this folder

| File | Purpose |
|---|---|
| `deploy_rhel.sh` | One-command full deployment script |
| `docker-compose.yml` | Docker Compose with RHEL SELinux `:z` volume labels |
| `inventory-ims.service` | Systemd service for auto-start on reboot |
| `README-RHEL.md` | This file |

---

## Quick Deploy (Recommended)

### 1. Transfer files to your RHEL server

**From Windows using SCP:**
```bat
scp inventory-system.zip youruser@YOUR_SERVER_IP:/home/youruser/
```

**Or use WinSCP / FileZilla** (GUI tool) to upload the zip.

### 2. On the RHEL server — unzip and deploy

```bash
# SSH into your server
ssh youruser@YOUR_SERVER_IP

# Unzip
unzip inventory-system.zip
cd inventory-system

# Copy RHEL-specific docker-compose.yml (replaces the Windows one)
# (already included if you used the RHEL zip)

# Run the deployment script
chmod +x deploy_rhel.sh
sudo ./deploy_rhel.sh
```

That's it. The script handles everything automatically.

---

## What deploy_rhel.sh does automatically

1. Updates system packages (`dnf update`)
2. Installs Docker CE and Docker Compose
3. Starts Docker and enables it on boot
4. Opens firewall ports 80, 443, 8000
5. Configures SELinux for Docker containers
6. Copies project to `/opt/inventory-system/`
7. Applies SELinux volume labels (`:z`)
8. Generates a secure random `SECRET_KEY`
9. Sets `DEBUG=False` and correct `ALLOWED_HOSTS`
10. Builds and starts all containers
11. Installs systemd service for auto-start on reboot
12. Waits for the app to be healthy
13. Prints access URL and credentials

---

## Manual Step-by-Step (if script fails)

### Install Docker
```bash
sudo dnf config-manager --add-repo https://download.docker.com/linux/rhel/docker-ce.repo
sudo dnf install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo systemctl start docker && sudo systemctl enable docker
sudo usermod -aG docker $USER && newgrp docker
```

### Open firewall
```bash
sudo firewall-cmd --permanent --add-service=http
sudo firewall-cmd --permanent --add-service=https
sudo firewall-cmd --reload
```

### Fix SELinux
```bash
sudo chcon -Rt svirt_sandbox_file_t /opt/inventory-system/
sudo setsebool -P container_manage_cgroup 1
```

### Edit .env
```bash
nano /opt/inventory-system/.env
```
Change:
```
SECRET_KEY=<generate a 50+ char random string>
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1,YOUR_SERVER_IP
```

### Start
```bash
cd /opt/inventory-system
docker compose up --build -d
```

### Install systemd service
```bash
sudo cp inventory-ims.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable inventory-ims.service
```

---

## Useful Commands

```bash
# Check status
docker compose ps

# View web logs
docker compose logs -f web

# Stop everything
docker compose down

# Full reset (deletes all data)
docker compose down -v

# Restart just web
docker compose restart web

# Open Django shell
docker compose exec web python manage.py shell

# Create new admin user
docker compose exec web python manage.py createsuperuser

# Auto-start service
systemctl status inventory-ims
systemctl restart inventory-ims
```

---

## Access

| URL | Description |
|---|---|
| `http://YOUR_SERVER_IP/` | Main application |
| `http://YOUR_SERVER_IP/admin/` | Django admin |
| `http://YOUR_SERVER_IP/api/docs/` | API documentation |

**Default login:** `admin` / `admin123`

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Permission denied on volumes | `sudo chcon -Rt svirt_sandbox_file_t /opt/inventory-system/` |
| Port 80 blocked | `sudo firewall-cmd --permanent --add-service=http && sudo firewall-cmd --reload` |
| Container can't reach internet | Add to `/etc/docker/daemon.json`: `{"dns": ["8.8.8.8","1.1.1.1"]}` then `systemctl restart docker` |
| SELinux blocking | `sudo setenforce 0` (temporary) or use `:z` labels in docker-compose.yml |
| App not starting | `docker compose logs web --tail=50` |
