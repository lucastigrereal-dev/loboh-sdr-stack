#!/bin/bash
# LOBOH SDR SUPREMO — Setup
set -e

echo "============================================"
echo "  LOBOH SDR SUPREMO — Setup"
echo "============================================"

# Dependencies
echo "[1/4] Instalando dependências Python..."
pip install -r requirements.txt

# Playwright browser (para Instagram scraper)
if command -v playwright &>/dev/null; then
    echo "[2/4] Instalando Chromium para Playwright..."
    playwright install chromium
else
    echo "[2/4] Playwright não instalado — Instagram scraper vai pular (use --skip-instagram)"
fi

# .env config
if [ ! -f config/.env ]; then
    echo "[3/4] Criando config/.env a partir do template..."
    cp config/.env.example config/.env
    echo "  ⚠️  Edite config/.env com suas API keys!"
else
    echo "[3/4] config/.env já existe — pulando."
fi

# Smoke test
echo "[4/4] Rodando smoke test..."
python openclaw/openclaw_v2.py \
    --nicho clinicas \
    --cidade "Ipatinga" \
    --uf MG \
    --limit 5 \
    --skip-instagram \
    --skip-layer4 \
    -o outputs/test_smoke.csv

echo ""
echo "============================================"
echo "  SETUP COMPLETO!"
echo "============================================"
echo ""
echo "Próximos passos:"
echo "  1. Edite config/.env com suas API keys"
echo "  2. Rode: python openclaw/openclaw_v2.py --nicho agencias_marketing --cidade 'Sao Paulo' --uf SP --limit 50"
echo "  3. Outreach: python outreach/sdr_agent.py --leads outputs/leads_agencias_marketing.csv --nicho agencias_marketing --dry-run"
echo ""
