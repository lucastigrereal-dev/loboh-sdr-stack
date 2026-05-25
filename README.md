# LOBOH SDR SUPREMO

**Prospeccao B2B automatizada — substitui SDR humano por pipeline Python.**

5 nichos. 5 passos de cadencia. Email + WhatsApp. Do Google Maps ate a reuniao agendada.

---

## Arquitetura

```
openclaw_v2.py          →  Prospeccao (Google Maps + Instagram + CNPJ + Hunter + BuiltWith)
    │
    ├── ICP Gate        →  Filtro de qualidade (score 0-30, temperatura FRIO→QUENTE)
    ├── Waterfall       →  APIs gratis primeiro, pagas so nos qualificados
    └── outputs/*.csv   →  Leads enriquecidos com email, telefone, tech stack, sinais
    │
cadencia_runner.py      →  Orquestrador (calcula passo por data de captura)
    │
    ├── email_sender.py →  SMTP — 5 nichos x 3 passos (Dia 0, 4, 10)
    └── whatsapp_sender.py → wa.me links (manual) ou Kommo CRM API (automatico)
    │
metrics/mission_control.py → Dashboard KPIs (reply rate, meeting rate, funil)
```

## Estrutura

```
loboh-sdr-stack/
├── openclaw/                 # Motor de prospeccao (Layer 1-4)
│   └── openclaw_v2.py        # Pipeline completo: Maps → Instagram → CNPJ → Hunter → BuiltWith
├── sequences/                # Templates de cadencia
│   └── cadencia_5_passos.py  # 5 nichos x 5 passos (25 templates calibrados)
├── email_sender.py           # Disparo de email via SMTP
├── whatsapp_sender.py        # WhatsApp: wa.me links ou Kommo API
├── cadencia_runner.py        # Orquestrador da cadencia (calcula + dispara)
├── pipeline_reuniao.py       # Pipeline standalone focado em marcar reuniao
├── integrations/             # Conectores externos
│   └── kommo_client.py       # Kommo CRM — OAuth + envio WhatsApp oficial
├── metrics/                  # Analytics
│   └── mission_control.py    # Dashboard de KPIs do funil
├── outreach/                 # Legacy / referencia
│   └── sdr_agent.py          # Email writer com GPT (referencia)
├── config/
│   └── .env.example          # Template com todas as variaveis
├── inputs/
│   └── targets-template.csv  # Template para targets manuais
├── outputs/                  # CSVs gerados (leads, logs)
├── scripts/
│   └── setup.sh              # Instalacao 4 passos
├── docker-compose.yml        # n8n + PostgreSQL + Metabase
└── requirements.txt          # requests, python-dotenv, playwright
```

## Setup Rapido (5 min)

```bash
# 1. Instalar dependencias
pip install -r requirements.txt
playwright install chromium

# 2. Configurar .env
cp config/.env.example config/.env
# Preencher: GOOGLE_PLACES_API_KEY (obrigatorio)

# 3. Prospectar leads (gratis)
python openclaw/openclaw_v2.py --nicho agenciasmarketing --cidade "Sao Paulo" --uf SP --limit 50

# 4. Simular outreach (dry-run)
python cadencia_runner.py --leads outputs/leads_sp.csv --nicho agenciasmarketing

# 5. Enviar WhatsApp manual (wa.me links)
python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --dia 2 --open
```

## Modos de Operacao

### 1. Prospeccao (openclaw_v2.py)

```bash
# Basico — so Google Maps (gratis)
python openclaw/openclaw_v2.py --nicho agenciasmarketing --cidade "Sao Paulo" --uf SP --limit 50

# Completo — com Instagram + CNPJ
python openclaw/openclaw_v2.py --nicho clinicas --cidade "Belo Horizonte" --uf MG --limit 100

# Sem Hunter/BuiltWith (economizar APIs pagas)
python openclaw/openclaw_v2.py --nicho tech --cidade "Sao Paulo" --uf SP --skip-layer4
```

Nichos disponiveis: `agenciasmarketing`, `clinicas`, `contabilidades`, `tech`, `hoteispousadas`

### 2. Outreach — Dry-Run (validar antes de enviar)

```bash
# Orquestrador completo (calcula passo certo automaticamente)
python cadencia_runner.py --leads outputs/leads_sp.csv --nicho agenciasmarketing

# So email
python email_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --passo 1 --dry-run

# So WhatsApp (gera links)
python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --dia 2
```

### 3. Outreach — Envio Real

```bash
# Email real (requer SMTP no .env)
python cadencia_runner.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --send

# WhatsApp manual (abre wa.me no navegador, um por um)
python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --dia 2 --open

# WhatsApp automatico via Kommo CRM (requer Kommo configurado)
python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --dia 2 --kommo
```

### 4. Metricas

```bash
python metrics/mission_control.py --leads outputs/leads_sp.csv
# Gera JSON com: mapeados → enviados → replies → hot_leads → reunioes
# + reply_rate, meeting_rate, distribuicao por nicho
```

## Cadencia 5 Passos

| Dia | Canal | Tipo | Descricao |
|-----|-------|------|-----------|
| 0 | Email | Abertura | Personalizado com sinais digitais do lead |
| 2 | WhatsApp | Toque leve | "Chegou a ver o email?" |
| 4 | Email | Prova social | Caso real de resultado no mesmo nicho |
| 7 | WhatsApp | Urgencia | "1 vaga esse mes" + scarcity |
| 10 | Email | Break-up | "Vou deixar voce em paz" |

Templates em `sequences/cadencia_5_passos.py` — 5 nichos x 5 passos.

## APIs e Custos

| Layer | API | Custo | Funcao |
|-------|-----|-------|--------|
| 1 | Google Places | Gratis (creditos) | Buscar empresas |
| 2 | Instagram (Playwright) | Gratis | Perfil + seguidores |
| 3 | ReceitaWS / BrasilAPI | Gratis (trial) | CNPJ, socios, CNAE |
| 4 | Hunter.io | Freemium (25/mes) | Email discovery |
| 4 | BuiltWith | Freemium (100/dia) | Tech stack |

**Estrategia Waterfall:** APIs gratis primeiro → ICP Gate filtra → APIs pagas so nos qualificados.

## Kommo CRM (WhatsApp Oficial)

### Configuracao

1. Criar integracao em `https://{seu}.kommo.com/settings/integrations/`
2. Copiar o token de longa duracao
3. Preencher no `.env`:

```env
KOMMO_SUBDOMAIN=seu-subdominio
KOMMO_LONG_LIVED_TOKEN=seu-token-aqui
```

### Modos de envio

```bash
# Manual — wa.me links (gratis, sem config)
python whatsapp_sender.py --leads output.csv --nicho agenciasmarketing --dia 2 --open

# Automatico — Kommo API
python whatsapp_sender.py --leads output.csv --nicho agenciasmarketing --dia 2 --kommo
```

## ICP Gate — Como funciona

Score 0-30 baseado em sinais digitais (pesos calibrados por nicho):

| Sinal | Peso |
|-------|------|
| Tem site | +5 |
| Tem Instagram | +4 |
| Instagram tem seguidores | +3 |
| Google Reviews >= 50 | +5 |
| Google Rating >= 4.5 | +3 |
| Usa RD Station / CRM | +3 |
| CNPJ ativo | +2 |
| Tem email descoberto | +5 |

**Temperatura:** 0-9 ULTRA_FRIO | 10-15 FRIO | 16-22 MORNO | 23-30 QUENTE

So MORNO e QUENTE entram no outreach.

## Docker (Dashboard)

```bash
docker-compose up -d
# n8n:       http://localhost:5678
# Metabase:  http://localhost:3000
# PostgreSQL: localhost:5432 (loboh_sdr)
```

## Checklist Pre-Lancamento

- [ ] Dominio outbound comprado (loboh-outbound.com.br, ~R$40)
- [ ] SPF/DKIM/DMARC configurados no DNS
- [ ] Google Places API key configurada
- [ ] Cal.com booking link funcionando
- [ ] SMTP configurado e testado (email_sender.py --dry-run)
- [ ] Primeiro pipeline rodado com 1 nicho + 1 cidade
- [ ] 50 leads MORNO/QUENTE contactados via WhatsApp
- [ ] Reply rate medido (meta: >= 15%)
- [ ] Kommo CRM configurado (opcional — so depois de tracao)

## Fluxo Completo

```
1. python openclaw/openclaw_v2.py --nicho X --cidade Y --uf Z --limit 50
   → outputs/leads_Y.csv (enriquecido, com score e temperatura)

2. python cadencia_runner.py --leads outputs/leads_Y.csv --nicho X
   → [DRY-RUN] Mostra o que seria enviado e por qual canal

3. python cadencia_runner.py --leads outputs/leads_Y.csv --nicho X --send
   → Dispara emails (SMTP) + gera links WhatsApp (wa.me)

4. python whatsapp_sender.py --leads outputs/leads_Y.csv --nicho X --dia 2 --open
   → Abre WhatsApp Web um por um pra envio manual

5. python metrics/mission_control.py --leads outputs/leads_Y.csv
   → Dashboard: quantos contatados, reply rate, reunioes agendadas
```

## Requisitos

- Python 3.10+
- Google Places API key (para prospeccao)
- SMTP (Gmail com app password serve)
- Windows, Mac ou Linux
