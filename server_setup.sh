#!/bin/bash
# =====================================================================
# Siddhivinayak Collection - DigitalOcean Server Setup Script
# Run this as ROOT on a fresh Ubuntu 24.04 Droplet (BLR1 / Bangalore)
# Usage: curl -fsSL https://raw.githubusercontent.com/supekarvaibhav/Siddhivinayak_collection/main/server_setup.sh | bash
# =====================================================================
set -e

echo ""
echo "========================================================"
echo " [1/5] Creating 2GB Swap File (virtual RAM)"
echo "========================================================"
fallocate -l 2G /swapfile
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
echo "DONE: Swap file created (2GB). Effective RAM is now ~3GB."

echo ""
echo "========================================================"
echo " [2/5] Updating system packages"
echo "========================================================"
apt-get update -qq && apt-get upgrade -y -qq
echo "DONE: System updated."

echo ""
echo "========================================================"
echo " [3/5] Installing Docker, Docker Compose, Nginx, Git"
echo "========================================================"
apt-get install -y docker.io docker-compose-v2 nginx git curl
systemctl enable --now docker
systemctl enable --now nginx
echo "DONE: Docker, Nginx, and Git installed."

echo ""
echo "========================================================"
echo " [4/5] Cloning the Siddhivinayak Collection repository"
echo "========================================================"
if [ -d /app ]; then
    echo "Directory /app already exists. Pulling latest code..."
    cd /app && git pull origin main
else
    git clone https://github.com/supekarvaibhav/Siddhivinayak_collection.git /app
    echo "DONE: Code cloned to /app"
fi

echo ""
echo "========================================================"
echo " [5/5] Configuring Nginx"
echo "========================================================"
cp /app/nginx.conf /etc/nginx/sites-available/siddhivinayak
ln -sf /etc/nginx/sites-available/siddhivinayak /etc/nginx/sites-enabled/siddhivinayak
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
echo "DONE: Nginx configured and reloaded."

echo ""
echo "========================================================"
echo " SERVER SETUP COMPLETE!"
echo "========================================================"
echo ""
echo " Next Steps:"
echo ""
echo " 1. Create your environment file with your secret keys:"
echo "      nano /app/.env"
echo ""
echo " 2. Build and start the Docker container:"
echo "      cd /app && docker compose up -d --build"
echo ""
echo " 3. Verify the app is running:"
echo "      curl http://localhost:8000/health/"
echo "    Expected response: OK"
echo ""
echo " 4. Test in browser (before switching DNS):"
echo "      http://$(curl -s ifconfig.me)/en/"
echo ""
echo " 5. Once verified, update Cloudflare DNS A record"
echo "    for siddhivinayakcollection.in to: $(curl -s ifconfig.me)"
echo ""
