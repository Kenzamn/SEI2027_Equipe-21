#!/usr/bin/env bash
# Creates 02_Code_Source/.env from .env.example with random passwords. Safe to re-run (won't overwrite).
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ]; then echo ".env already exists, nothing done."; exit 0; fi
gen() { openssl rand -hex 12; }
sed -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(gen)/" \
    -e "s/^GRAFANA_ADMIN_PASSWORD=.*/GRAFANA_ADMIN_PASSWORD=$(gen)/" .env.example > .env
echo ".env created. Grafana login: admin / $(grep GRAFANA_ADMIN_PASSWORD .env | cut -d= -f2)"