#!/usr/bin/env bash
set -e  # exit immediately if any command fails

echo "== DevSecOps Platform - Local Environment Setup =="

# 1. System dependencies
echo "[1/6] Installing system dependencies (libmagic)..."
sudo apt update
sudo apt install -y libmagic1 python3.12-venv

# Docker is expected to already be installed via Docker's official repo (see project docs).
# This script only ensures the current user is in the docker group.
if ! groups "$USER" | grep -q docker; then
    sudo usermod -aG docker "$USER"
    echo "Added $USER to docker group. You may need to restart your shell for this to take effect."
fi

# 2. Python virtual environment
echo "[2/6] Creating Python virtual environment..."
cd app
python3 -m venv venv
source venv/bin/activate

# 3. Install Python dependencies
echo "[3/6] Installing Python dependencies from requirements.txt..."
pip install --upgrade pip
pip install -r requirements.txt

# 4. Create local .env from template
echo "[4/6] Setting up .env file..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from .env.example - edit if you need different local values."
else
    echo ".env already exists, skipping."
fi

cd ..

# 5. Start Postgres container
echo "[5/6] Starting PostgreSQL container..."
if [ "$(docker ps -aq -f name=scandb-postgres)" ]; then
    echo "Container scandb-postgres already exists, starting it..."
    docker start scandb-postgres
else
    docker run --name scandb-postgres \
        -e POSTGRES_USER=scanuser \
        -e POSTGRES_PASSWORD=changeme \
        -e POSTGRES_DB=scandb \
        -p 5432:5432 \
        -d postgres:16
    echo "Waiting for Postgres to be ready..."
    sleep 5
fi

# 6. Apply schema
echo "[6/6] Applying database schema..."
docker exec -i scandb-postgres psql -U scanuser -d scandb < app/src/schema.sql

echo ""
echo "== Setup complete =="
echo "Next steps:"
echo "  1. If docker group was just added, log out and back in (or run: newgrp docker)"
echo "  2. cd app && source venv/bin/activate"
echo "  3. cd src && python3 main.py       # run the API"
echo "  4. In another terminal: python3 worker.py   # run the worker"
