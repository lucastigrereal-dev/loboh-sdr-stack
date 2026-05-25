#!/usr/bin/env python3
"""
LOBOH SDR — Pipeline Reuniao
Foco unico: ler leads enriquecidos e marcar reuniao via email + WhatsApp.

Canais:
  1. Email (SMTP) — curto, direto, com link Cal.com
  2. WhatsApp — gera link wa.me/<numero>?text=<mensagem> (click-to-chat)
     ou envia via Kommo CRM se configurado

Uso:
  python pipeline_reuniao.py --leads ../outputs/leads_agencias_marketing.csv --canal ambos --limit 10 --dry-run
  python pipeline_reuniao.py --leads ../outputs/leads_clinicas.csv --canal whatsapp --send
"""

import argparse
import csv
import os
import smtplib
import time
import urllib.parse
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv
from integrations.kommo_client import kommo_enviar_whatsapp, kommo_status

load_dotenv(Path(__file__).resolve().parent.parent / "config" / ".env")

# ---------------------------------------------------------------------------
# Config: link de agendamento (Cal.com ou Google Meet)
# ---------------------------------------------------------------------------

CALCOM_LINK = os.getenv("CALCOM_BOOKING_LINK", "https://cal.com/loboh/30min")
CALCOM_DURATION = "20min"

# ---------------------------------------------------------------------------
# Templates CURTOS — foco em marcar reuniao
# ---------------------------------------------------------------------------

EMAIL_TEMPLATES = {
    "agencias_marketing": {
        "subject": "20min essa semana?",
        "body": """{nome}, beleza?

Sou Lucas, da LOBOH. A gente monta pipeline de prospeccao pra agencias — {dor_lead}.

{personalizacao}

Tem 20min essa semana pra uma call rapida? Agenda direto aqui: {cal_link}

Abs,
Lucas Tigre
LOBOH""",
    },

    "clinicas": {
        "subject": "Sua agenda — 20min?",
        "body": """Dr(a). {nome}, tudo bem?

Sou Lucas, da LOBOH. Ajudamos clinicas a preencher agenda — {dor_lead}.

{personalizacao}

20min essa semana? Escolhe o horario: {cal_link}

Abs,
Lucas Tigre
LOBOH""",
    },

    "contabilidades": {
        "subject": "Prospeccao ativa — call rapida?",
        "body": """{nome},

Sou Lucas, da LOBOH. {dor_lead} — a gente resolve isso com prospeccao ativa.

{personalizacao}

Bora 20min essa semana? {cal_link}

Lucas Tigre
LOBOH""",
    },
}

# Template generico para nichos sem template
EMAIL_GENERICO = {
    "subject": "20min — {empresa}?",
    "body": """{nome},

Sou Lucas, da LOBOH. {dor_lead}.

{personalizacao}

Vamos marcar 20min? {cal_link}

Lucas Tigre
LOBOH""",
}

# WhatsApp — ainda mais curto (limite de ~1000 chars no click-to-chat)
WHATSAPP_TEMPLATES = {
    "agencias_marketing": (
        "Ola {nome}! Sou Lucas, da LOBOH. Vi que a {empresa} "
        "esta em {cidade} e {dor_lead}. "
        "{personalizacao}"
        "Bora 20min essa semana? Agenda ai: {cal_link}"
    ),
    "clinicas": (
        "Dr(a). {nome}, sou Lucas da LOBOH. Ajudamos "
        "{empresa} com {dor_lead}. "
        "{personalizacao}"
        "20min essa semana? {cal_link}"
    ),
    "contabilidades": (
        "{nome}, Lucas da LOBOH. Sobre {dor_lead}: "
        "{personalizacao}"
        "Marca ai 20min: {cal_link}"
    ),
}

WHATSAPP_GENERICO = (
    "Ola {nome}! Lucas da LOBOH. {dor_lead}. "
    "{personalizacao}"
    "20min? {cal_link}"
)


# ---------------------------------------------------------------------------
# Personalizacao por sinais detectados
# ---------------------------------------------------------------------------

def gerar_personalizacao(lead: dict) -> str:
    """Gera 1-2 linhas especificas baseadas nos sinais do lead."""
    linhas = []

    tech = lead.get("tech_stack", "")
    usa_rd = lead.get("usa_rdstation", "").lower() in ("true", "1", "yes")
    usa_crm = lead.get("usa_crm", "").lower() in ("true", "1", "yes")
    google_rating = float(lead.get("google_rating", 0) or 0)
    google_reviews = int(lead.get("google_reviews", 0) or 0)

    if usa_rd:
        linhas.append("Ja usam RD Station — da pra acelerar ainda mais o funil.")
    elif usa_crm:
        linhas.append("Tem CRM rodando — o gargalo deve estar na geracao de leads.")
    elif tech:
        linhas.append(f"Vi que usam {tech.split(',')[0].strip()} — interessante.")

    if google_reviews >= 50:
        linhas.append(f"{google_reviews} avaliacoes no Google — solidao no mercado.")
    elif google_rating >= 4.5:
        linhas.append(f"Nota {google_rating} no Google — produto bom, so falta pipeline.")

    if not linhas:
        linhas.append("Montei uma analise rapida do mercado ai da regiao.")

    return " ".join(linhas)


def extrair_nome(lead: dict) -> str:
    """Extrai primeiro nome do contato."""
    socios = lead.get("socios", "")
    if socios:
        return socios.split(",")[0].strip().split(" ")[0]
    return "Responsavel"


def gerar_mensagens(lead: dict, nicho: str, cal_link: str) -> dict:
    """Gera mensagens de email e WhatsApp para um lead."""
    nome = extrair_nome(lead)
    empresa = lead.get("nome_fantasia") or lead.get("razao_social", "sua empresa")
    cidade = lead.get("municipio", "sua cidade")
    dor = lead.get("dor_provavel", "a prospeccao ainda depende de indicacao")
    pers = gerar_personalizacao(lead)

    ctx = {
        "nome": nome,
        "empresa": empresa,
        "cidade": cidade,
        "dor_lead": dor,
        "personalizacao": pers,
        "cal_link": cal_link,
    }

    # Email
    email_tpl = EMAIL_TEMPLATES.get(nicho, EMAIL_GENERICO)
    email_body = email_tpl["body"].format(**ctx)
    email_subject = email_tpl["subject"].format(**ctx)

    # WhatsApp
    wa_tpl = WHATSAPP_TEMPLATES.get(nicho, WHATSAPP_GENERICO)
    wa_msg = wa_tpl.format(**ctx)

    return {
        "email_subject": email_subject,
        "email_body": email_body,
        "whatsapp_msg": wa_msg,
    }


# ---------------------------------------------------------------------------
# Canal 1: Email via SMTP
# ---------------------------------------------------------------------------

def enviar_email(destinatario: str, assunto: str, corpo: str, dry_run: bool = True) -> bool:
    if dry_run:
        print(f"  [DRY-RUN] NAO enviado para {destinatario}")
        return True

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")

    if not smtp_user:
        print("  [PULA] SMTP nao configurado")
        return False

    try:
        msg = MIMEMultipart()
        msg["From"] = smtp_user
        msg["To"] = destinatario
        msg["Subject"] = assunto
        msg.attach(MIMEText(corpo, "plain", "utf-8"))

        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as s:
            s.starttls()
            s.login(smtp_user, smtp_pass)
            s.send_message(msg)
        print(f"  [ENVIADO] {destinatario}")
        return True
    except Exception as e:
        print(f"  [ERRO] {destinatario}: {e}")
        return False


# ---------------------------------------------------------------------------
# Canal 2: WhatsApp
# ---------------------------------------------------------------------------

def enviar_whatsapp(telefone: str, mensagem: str, dry_run: bool = True) -> bool:
    """
    Envia WhatsApp via:
    1. Kommo CRM API (se configurado) — envio real
    2. Fallback: gera link wa.me click-to-chat (copia e cola manual)
    """
    tel = "".join(c for c in telefone if c.isdigit())
    if not tel or len(tel) < 10:
        return False

    if len(tel) <= 11 and not tel.startswith("55"):
        tel = "55" + tel

    # Tenta Kommo primeiro
    kommo_ok = kommo_enviar_whatsapp(tel, mensagem, dry_run=dry_run)
    if kommo_ok:
        return True

    # Fallback: link wa.me
    encoded = urllib.parse.quote(mensagem)
    wa_link = f"https://wa.me/{tel}?text={encoded}"

    if dry_run:
        print(f"  [DRY-RUN] WhatsApp NAO enviado para {tel}")
        print(f"  Link copia-e-cola: {wa_link[:120]}...")
    else:
        print(f"  [LINK GERADO] {wa_link[:120]}...")

    return True


def gerar_link_whatsapp(telefone: str, mensagem: str) -> str:
    """Gera link wa.me para copiar e colar manualmente."""
    tel = "".join(c for c in telefone if c.isdigit())
    if len(tel) <= 11 and not tel.startswith("55"):
        tel = "55" + tel
    encoded = urllib.parse.quote(mensagem)
    return f"https://wa.me/{tel}?text={encoded}"


# ---------------------------------------------------------------------------
# Pipeline principal
# ---------------------------------------------------------------------------

def executar_pipeline_reuniao(
    leads_csv: str,
    nicho: str,
    canal: str = "ambos",     # email | whatsapp | ambos
    limit: int = 0,
    dry_run: bool = True,
    cal_link: str = "",
) -> list[dict]:
    """
    Pipeline focado em marcar reuniao:
    1. Le CSV de leads enriquecidos (OpenCLAW v2)
    2. Filtra MORNO + QUENTE com telefone/email
    3. Gera mensagens curtas e personalizadas
    4. Dispara email + WhatsApp
    5. Salva log de contatados
    """
    if not os.path.exists(leads_csv):
        print(f"[ERRO] Arquivo nao encontrado: {leads_csv}")
        return []

    with open(leads_csv, newline="", encoding="utf-8-sig") as f:
        todos = list(csv.DictReader(f))

    booking_link = cal_link or CALCOM_LINK

    # Filtra: temperatura MORNO/QUENTE + tem contato
    elegiveis = []
    for lead in todos:
        temp = lead.get("temperatura", "FRIO")
        tem_email = lead.get("email") and "@" in lead.get("email", "")
        tem_email_verif = lead.get("email_verificado") and "@" in lead.get("email_verificado", "")
        tem_tel = bool(lead.get("telefone", "").strip())

        if temp in ("MORNO", "QUENTE") and (tem_email or tem_email_verif or tem_tel):
            elegiveis.append(lead)

    print(f"[FILTRO] {len(elegiveis)}/{len(todos)} leads MORNO/QUENTE com contato")

    # Prioriza QUENTE > MORNO
    elegiveis.sort(key=lambda l: 0 if l.get("temperatura") == "QUENTE" else 1)

    if limit and limit > 0:
        elegiveis = elegiveis[:limit]

    print(f"[PIPELINE] {len(elegiveis)} leads | Canal: {canal} | Dry-run: {dry_run}")
    print(f"[CAL.COM] {booking_link}")
    print(f"{'='*60}")

    contatados = []
    enviar_email_flag = canal in ("email", "ambos")
    enviar_wa_flag = canal in ("whatsapp", "ambos")

    for i, lead in enumerate(elegiveis, 1):
        empresa = lead.get("nome_fantasia") or lead.get("razao_social", "?")
        temp = lead.get("temperatura", "?")
        score = lead.get("score_digital", "?")
        email_dest = lead.get("email_verificado") or lead.get("email", "")
        telefone = lead.get("telefone", "")

        print(f"\n-- Lead {i}/{len(elegiveis)}: {empresa} (Score: {score}, {temp})")

        msgs = gerar_mensagens(lead, nicho, booking_link)

        # Email
        if enviar_email_flag and email_dest and "@" in email_dest:
            print(f"  [EMAIL] {email_dest}")
            print(f"  Assunto: {msgs['email_subject']}")
            sucesso = enviar_email(email_dest, msgs["email_subject"], msgs["email_body"], dry_run)
            lead["canal_email"] = "ENVIADO" if sucesso else "FALHA"
            if not dry_run:
                time.sleep(2)

        # WhatsApp
        if enviar_wa_flag and telefone:
            print(f"  [WHATSAPP] {telefone}")
            sucesso = enviar_whatsapp(telefone, msgs["whatsapp_msg"], dry_run)
            lead["canal_whatsapp"] = "ENVIADO" if sucesso else "FALHA"

        lead["status_reuniao"] = "CONTATADO"
        lead["data_contato"] = datetime.now().isoformat()
        contatados.append(lead)

    # Log
    output_dir = Path(leads_csv).parent
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = output_dir / f"pipeline_reuniao_{timestamp}.csv"

    if contatados:
        with open(log_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=contatados[0].keys())
            writer.writeheader()
            writer.writerows(contatados)

    # Resumo
    emails_enviados = sum(1 for l in contatados if l.get("canal_email") == "ENVIADO")
    wa_enviados = sum(1 for l in contatados if l.get("canal_whatsapp") == "ENVIADO")

    print(f"\n{'='*60}")
    print(f"  RESUMO")
    print(f"  Leads processados: {len(contatados)}")
    print(f"  Emails: {emails_enviados} | WhatsApp: {wa_enviados}")
    print(f"  Log: {log_path}")
    print(f"{'='*60}")

    return contatados


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="LOBOH SDR — Pipeline Reuniao (Email + WhatsApp)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  # Dry-run: so mostra o que enviaria
  python pipeline_reuniao.py --leads ../outputs/leads_agencias_marketing.csv --nicho agencias_marketing

  # So WhatsApp (link wa.me pra copiar e colar)
  python pipeline_reuniao.py --leads ../outputs/leads_clinicas.csv --nicho clinicas --canal whatsapp

  # Disparo real (requer SMTP configurado)
  python pipeline_reuniao.py --leads ../outputs/leads_contabilidades.csv --nicho contabilidades --send --limit 5
        """,
    )
    parser.add_argument("--leads", required=True, help="CSV de leads enriquecidos (OpenCLAW v2)")
    parser.add_argument("--nicho", required=True, help="Nicho: clinicas, agencias_marketing, contabilidades, etc.")
    parser.add_argument("--canal", choices=["email", "whatsapp", "ambos"], default="ambos",
                        help="Canal de contato (default: ambos)")
    parser.add_argument("--limit", type=int, default=0, help="Max leads (0 = todos elegiveis)")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="Simular sem enviar (default: ON)")
    parser.add_argument("--send", action="store_true",
                        help="ENVIAR DE VERDADE (desativa dry-run)")
    parser.add_argument("--cal-link", default="", help="Link Cal.com customizado")

    args = parser.parse_args()
    dry_run = not args.send

    if not dry_run:
        print("=" * 60)
        print("  MODO ENVIO REAL — emails e WhatsApp serao disparados!")
        print("  Ctrl+C em 5s para cancelar...")
        print("=" * 60)
        time.sleep(5)

    executar_pipeline_reuniao(
        leads_csv=args.leads,
        nicho=args.nicho,
        canal=args.canal,
        limit=args.limit,
        dry_run=dry_run,
        cal_link=args.cal_link,
    )


if __name__ == "__main__":
    main()
