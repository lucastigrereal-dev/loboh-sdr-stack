#!/usr/bin/env python3
"""
LOBOH SDR SUPREMO — Outreach Agent
Lê leads enriquecidos do OpenCLAW v2, gera emails personalizados e dispara via SMTP.

Uso:
  python sdr_agent.py --leads ../outputs/leads_agencias_marketing.csv --nicho agencias_marketing --dry-run
  python sdr_agent.py --leads ../outputs/leads_clinicas.csv --nicho clinicas --limit 10
"""

import argparse
import csv
import json
import os
import re
import smtplib
import time
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / "config" / ".env")

# ---------------------------------------------------------------------------
# Templates de email por nicho + temperatura
# ---------------------------------------------------------------------------

EMAIL_TEMPLATES = {
    "agencias_marketing": {
        "FRIO": """Olá {nome_contato}, tudo bem?

Meu nome é Lucas, sou founder da LOBOH — ajudamos agências de marketing a sair da dependência de indicação e construir um pipeline de vendas previsível.

Vi que a {empresa} atua em {cidade} e percebi que {dor_lead}.

Montei uma análise rápida do mercado de {cidade} para agências como a sua. Se quiser, te mando — sem compromisso.

Abraço,
Lucas Tigre
LOBOH | +55 (84) 9XXXX-XXXX""",

        "MORNO": """{nome_contato}, beleza?

Acompanhei a {empresa} e vi que vocês já tem presença digital bacana em {cidade}. Mas notei que {dor_lead}.

A LOBOH resolve exatamente isso — em 90 dias a gente monta um funil de prospecção ativa que não depende de indicação.

Topa 20min essa semana pra eu te mostrar uns cases de agência similar?

Lucas Tigre
LOBOH | +55 (84) 9XXXX-XXXX""",
    },

    "clinicas": {
        "FRIO": """Olá Dr(a). {nome_contato}, tudo bem?

Sou Lucas, da LOBOH. Ajudamos clínicas a preencher agenda sem depender só de convênio.

Notei que a {empresa} está em {cidade} e {dor_lead}.

Preparei um material sobre aquisição de pacientes via canais digitais. Posso te enviar?

Abraço,
Lucas Tigre
LOBOH""",

        "MORNO": """Dr(a). {nome_contato},

A {empresa} tem potencial pra crescer muito em {cidade}. O gargalo que identifiquei: {dor_lead}.

A LOBOH resolve isso com um sistema de prospecção que roda no piloto automático — resultados em 60 dias.

Que tal uma call rápida essa semana?

Lucas Tigre
LOBOH | +55 (84) 9XXXX-XXXX""",
    },

    "contabilidades": {
        "FRIO": """Olá {nome_contato},

Sou Lucas, da LOBOH. Ajudamos escritórios de contabilidade a sair da guerra de preço e construir autoridade digital.

Vi que a {empresa} atende {cidade} e percebi que {dor_lead}.

Tenho um benchmark de escritórios que cresceram 40% em 6 meses com prospecção ativa. Quer ver?

Abraço,
Lucas Tigre
LOBOH""",

        "MORNO": """{nome_contato},

O desafio que a {empresa} enfrenta em {cidade} é clássico: {dor_lead}.

A LOBOH já ajudou escritórios similares a virar esse jogo em 90 dias. Posso te contar como?

Lucas Tigre
LOBOH | +55 (84) 9XXXX-XXXX""",
    },
}

# Template genérico para nichos sem template específico
TEMPLATE_GENERICO = {
    "FRIO": """Olá {nome_contato},

Sou Lucas, da LOBOH. Ajudamos empresas B2B a construir pipeline de vendas previsível.

Notei que a {empresa} em {cidade} tem essa dor: {dor_lead}.

Se fizer sentido, mando um material que explica como resolvemos.

Abraço,
Lucas Tigre
LOBOH""",

    "MORNO": """{nome_contato},

A {empresa} tem potencial em {cidade}, mas {dor_lead}.

A LOBOH resolve isso — posso te mostrar cases em 20min?

Lucas Tigre
LOBOH | +55 (84) 9XXXX-XXXX""",
}


# ---------------------------------------------------------------------------
# Email writer
# ---------------------------------------------------------------------------

def gerar_email(lead: dict, nicho: str) -> str:
    """Gera email personalizado usando template do nicho + dados do lead."""
    templates = EMAIL_TEMPLATES.get(nicho, TEMPLATE_GENERICO)
    temperatura = lead.get("temperatura", "FRIO")
    template = templates.get(temperatura, templates.get("FRIO", ""))

    # Extrai primeiro nome do sócio ou "responsável"
    nome_contato = "Responsável"
    if lead.get("socios"):
        nome_contato = lead["socios"].split(",")[0].strip().split(" ")[0]

    return template.format(
        nome_contato=nome_contato,
        empresa=lead.get("nome_fantasia") or lead.get("razao_social", "sua empresa"),
        cidade=lead.get("municipio", "sua cidade"),
        dor_lead=lead.get("dor_provavel", "a prospecção ainda depende de indicação"),
    )


# ---------------------------------------------------------------------------
# SMTP Sender
# ---------------------------------------------------------------------------

def enviar_email(destinatario: str, assunto: str, corpo: str, dry_run: bool = False) -> bool:
    """Envia email via SMTP."""
    if dry_run:
        print(f"  [DRY-RUN] Email NÃO enviado para {destinatario}")
        print(f"  Assunto: {assunto}")
        print(f"  Corpo: {corpo[:150]}...")
        return True

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")

    if not smtp_user or not smtp_pass:
        print("[WARN] SMTP não configurado — pulando envio real")
        return False

    try:
        msg = MIMEMultipart()
        msg["From"] = smtp_user
        msg["To"] = destinatario
        msg["Subject"] = assunto
        msg.attach(MIMEText(corpo, "plain", "utf-8"))

        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)

        print(f"  [ENVIADO] Email enviado para {destinatario}")
        return True

    except Exception as e:
        print(f"  [ERRO] Falha ao enviar para {destinatario}: {e}")
        return False


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def executar_outreach(
    leads_csv: str,
    nicho: str,
    limit: int = 0,
    dry_run: bool = True,
) -> list[dict]:
    """Pipeline de outreach: lê leads, gera emails, dispara."""

    if not os.path.exists(leads_csv):
        print(f"[ERRO] Arquivo não encontrado: {leads_csv}")
        return []

    with open(leads_csv, newline="", encoding="utf-8-sig") as f:
        leads = list(csv.DictReader(f))

    if not leads:
        print("[INFO] Nenhum lead no arquivo.")
        return []

    # Filtra apenas leads com email e score mínimo
    leads_validos = []
    for lead in leads:
        email = lead.get("email") or lead.get("email_verificado", "")
        score = int(lead.get("score_digital", 0)) if lead.get("score_digital", "").isdigit() else 0
        if email and "@" in email and score >= 5:
            leads_validos.append(lead)

    print(f"[INFO] {len(leads_validos)}/{len(leads)} leads com email válido + score >= 5")

    # Prioriza MORNO > FRIO (QUENTE já deve ter sido abordado manualmente)
    leads_validos.sort(key=lambda l: 0 if l.get("temperatura") == "MORNO" else 1)

    if limit and limit > 0:
        leads_validos = leads_validos[:limit]

    print(f"[OUTREACH] Processando {len(leads_validos)} leads | Dry-run: {dry_run}")
    print(f"{'='*60}")

    contatados = []
    for i, lead in enumerate(leads_validos, 1):
        email = lead.get("email") or lead.get("email_verificado", "")
        empresa = lead.get("nome_fantasia") or lead.get("razao_social", "Empresa")
        dor = lead.get("dor_provavel", "")

        corpo = gerar_email(lead, nicho)
        assunto = f"{empresa} — sobre {dor.split('.')[0].lower() if dor else 'prospecção'}"

        print(f"\n── Lead {i}/{len(leads_validos)}: {empresa} ──")
        print(f"  Score: {lead.get('score_digital', '?')} | Temp: {lead.get('temperatura', '?')}")
        print(f"  Email: {email}")

        sucesso = enviar_email(email, assunto, corpo, dry_run=dry_run)

        lead["status_disparo"] = "ENVIADO" if sucesso else "FALHA"
        lead["data_disparo"] = datetime.now().isoformat()
        contatados.append(lead)

        if not dry_run:
            time.sleep(2)  # anti-spam

    # Salva log de contatados
    output_dir = Path(leads_csv).parent
    log_path = output_dir / f"contatados_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    if contatados:
        with open(log_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=contatados[0].keys())
            writer.writeheader()
            writer.writerows(contatados)
        print(f"\n[LOG] {len(contatados)} contatos registrados em {log_path}")

    return contatados


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="LOBOH SDR Outreach Agent")
    parser.add_argument("--leads", required=True, help="CSV de leads enriquecidos (OpenCLAW v2)")
    parser.add_argument("--nicho", required=True, help="Nicho (clinicas, agencias_marketing, etc.)")
    parser.add_argument("--limit", type=int, default=0, help="Máx emails (0 = todos)")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="Apenas simular — não envia emails de verdade (default: ON)")
    parser.add_argument("--send", action="store_true",
                        help="ENVIAR DE VERDADE — desativa dry-run (⚠️ requer SMTP configurado)")

    args = parser.parse_args()
    dry_run = not args.send

    if not dry_run:
        print("⚠️  MODO ENVIO REAL ATIVADO — emails serão disparados!")
        print("   Pressione Ctrl+C em 5s para cancelar...")
        time.sleep(5)

    executar_outreach(
        leads_csv=args.leads,
        nicho=args.nicho,
        limit=args.limit,
        dry_run=dry_run,
    )


if __name__ == "__main__":
    main()
