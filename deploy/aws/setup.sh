#!/usr/bin/env bash
# One-time setup + deploy on a fresh Ubuntu 24.04 EC2 instance.
# Usage (on the server, inside the cloned repo):  bash deploy/aws/setup.sh
# Re-run any time to pull the latest code and redeploy.
set -euo pipefail

cd "$(dirname "$0")"

# 1. Swap: free-tier instances have ~1 GB RAM, the Docker builds need more.
if ! swapon --show | grep -q /swapfile; then
  echo "==> Adding 2 GB swap"
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null
  sudo swapon /swapfile
  echo "/swapfile none swap sw 0 0" | sudo tee -a /etc/fstab >/dev/null
fi

# 2. Docker (from Ubuntu's own packages)
if ! command -v docker >/dev/null 2>&1; then
  echo "==> Installing Docker"
  sudo apt-get update -y
  sudo apt-get install -y docker.io docker-compose-v2
  sudo systemctl enable --now docker
  sudo usermod -aG docker "$USER"
fi

# 3. Secrets file (created once, kept on the server only)
if [ ! -f .env ]; then
  PUBLIC_IP=$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')
  DEFAULT_DOMAIN="${PUBLIC_IP//./-}.sslip.io"
  echo
  echo "Domain for HTTPS. Press Enter to use the free sslip.io name: $DEFAULT_DOMAIN"
  read -r -p "Domain: " DOMAIN
  DOMAIN=${DOMAIN:-$DEFAULT_DOMAIN}
  read -r -s -p "OpenRouter API key (input hidden, Enter to skip): " LLM_API_KEY; echo
  read -r -s -p "Geoapify API key (optional, Enter to skip): " GEOAPIFY_API_KEY; echo

  umask 077
  cat > .env <<EOF
DOMAIN=$DOMAIN
POSTGRES_PASSWORD=$(openssl rand -hex 24)
JWT_SECRET_KEY=$(openssl rand -hex 32)
JWT_REFRESH_SECRET_KEY=$(openssl rand -hex 32)
LLM_API_KEY=$LLM_API_KEY
GEOAPIFY_API_KEY=$GEOAPIFY_API_KEY
EOF
  echo "==> Saved settings to deploy/aws/.env (edit it later to change keys)"
fi

# 4. Pull latest code and (re)deploy
git -C ../.. pull --ff-only || true
echo "==> Building and starting containers (first build takes ~10-15 min on a micro instance)"
sudo docker compose -f docker-compose.prod.yml --env-file .env up -d --build
sudo docker image prune -f >/dev/null

DOMAIN=$(grep '^DOMAIN=' .env | cut -d= -f2)
echo
echo "Done. Open: https://$DOMAIN"
echo "Logs:      sudo docker compose -f deploy/aws/docker-compose.prod.yml logs -f backend"
