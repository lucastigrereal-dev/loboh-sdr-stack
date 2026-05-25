#!/usr/bin/env python3
"""
LOBOH SDR — Email Sender Automatico
Envia emails personalizados por nicho com delays anti-spam.
Suporta dry-run para validar antes de enviar.

Uso:
  python email_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --passo 1 --dry-run
  python email_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --passo 1 --send --limit 20

Configurar .env:
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_USER=seu@gmail.com
  SMTP_PASS=sua_senha_de_app
  CAL_LINK=https://cal.com/loboh/30min
"""

import csv
import os
import sys
import time
import random
import smtplib
import argparse
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / "config" / ".env")

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
CAL_LINK  = os.getenv("CALCOM_BOOKING_LINK", os.getenv("CAL_LINK", "https://cal.com/loboh/30min"))
NOME_REMETENTE = os.getenv("NOME_REMETENTE", "Lucas | LOBOH")

# ============================================================
# TEMPLATES DE EMAIL POR NICHO E PASSO (5 nichos x 3 passos)
# ============================================================
EMAILS = {
    "agenciasmarketing": {
        1: {
            "assunto": "20min essa semana, {nome}?",
            "corpo": """Oi {nome},

Vi que a {empresa} tem {sinal} - perfil exato de agencia que a gente ajuda a escalar.

A LOBOH prospecta 100 empresas/dia pra voce automaticamente, qualifica e agenda reuniao. Sem SDR humano.

Vale 20min essa semana?
{cal_link}

Lucas
LOBOH - Prospeccao Automatizada"""
        },
        2: {
            "assunto": "Como uma agencia SP chegou a 20 reunioes/mes",
            "corpo": """Oi {nome},

Agencia em SP, 8 funcionarios, dependia 100% de indicacao.

30 dias com LOBOH:
-> 800 leads prospectados
-> 20 reunioes agendadas
-> Custo: R$990/mes vs R$4.500 de SDR humano

Faz sentido conversar?
{cal_link}

Lucas"""
        },
        3: {
            "assunto": "Vou deixar voce em paz",
            "corpo": """Oi {nome},

Tentei algumas vezes - claramente nao e o momento certo, tudo bem.

Se um dia a prospeccao virar prioridade, e so me chamar:
{cal_link}

Fica bem,
Lucas"""
        }
    },
    "clinicas": {
        1: {
            "assunto": "Sua clinica aparece pra quem busca {especialidade}?",
            "corpo": """Oi {nome},

Vi a {empresa} no Google - {sinal}, otima reputacao.

O problema: clinicas com boa reputacao perdem pacientes particulares por falta de prospeccao ativa.

A LOBOH faz isso automaticamente. Vale 20min?
{cal_link}

Lucas
LOBOH - Prospeccao Automatizada"""
        },
        2: {
            "assunto": "Clinica em BH: agenda cheia em 45 dias",
            "corpo": """Oi {nome},

Clinica odontologica, dependia so de indicacao e plano de saude.

45 dias com LOBOH:
-> 600 leads qualificados
-> 15 agendamentos/semana de pacientes particulares

Conversa rapida?
{cal_link}

Lucas"""
        },
        3: {
            "assunto": "Sem pressao, {nome}",
            "corpo": """Oi {nome},

Fica sem pressao - claramente nao e o momento.

Se a agenda particular virar prioridade:
{cal_link}

Lucas"""
        }
    },
    "contabilidades": {
        1: {
            "assunto": "Quantos clientes novos {empresa} fecha por mes?",
            "corpo": """Oi {nome},

A maioria dos escritorios contabeis fecha 1-2 clientes/mes - quase tudo por indicacao.

A LOBOH prospecta empresas com CNPJ ativo que precisam de contador, qualifica e entrega na sua agenda.

Vale 20min?
{cal_link}

Lucas
LOBOH - Prospeccao Automatizada"""
        },
        2: {
            "assunto": "Escritorio RJ: 8 clientes novos em 30 dias",
            "corpo": """Oi {nome},

Escritorio contabil, 3 socios, crescia so por indicacao.

Com LOBOH:
-> Prospectamos MEIs e LTDAs com CNPJ ativo na regiao
-> 8 novos contratos em 30 dias

Faz sentido?
{cal_link}

Lucas"""
        },
        3: {
            "assunto": "Deixo voce em paz, {nome}",
            "corpo": """Oi {nome},

Fica tranquilo - sem pressao.

Se captacao ativa virar pauta:
{cal_link}

Lucas"""
        }
    },
    "tech": {
        1: {
            "assunto": "Vi que {empresa} usa {tech_stack}",
            "corpo": """Oi {nome},

Vi que a {empresa} usa {tech_stack} - stack solido.

O gargalo na maioria das techs e o comercial: produto pronto, pipeline vazio.

A LOBOH automatiza prospeccao B2B com Python + APIs. 20min essa semana?
{cal_link}

Lucas
LOBOH - Prospeccao Automatizada"""
        },
        2: {
            "assunto": "SaaS SP: 25 demos agendados em 1 mes",
            "corpo": """Oi {nome},

SaaS B2B, produto maduro, pipeline dependia de outbound manual.

Com LOBOH:
-> 1.000 empresas prospectadas
-> 25 demos agendados em 30 dias
-> CAC caiu 60%

Conversa?
{cal_link}

Lucas"""
        },
        3: {
            "assunto": "Ok, {nome} - sem pressao",
            "corpo": """Oi {nome},

Claramente nao e o timing certo.

Quando pipeline virar prioridade:
{cal_link}

Lucas"""
        }
    },
    "hoteispousadas": {
        1: {
            "assunto": "{empresa} capta hospedes corporativos?",
            "corpo": """Oi {nome},

Vi a {empresa} no Google - {sinal}, localizacao otima para viajantes corporativos.

A LOBOH prospecta empresas da regiao que mandam funcionarios viajar e conecta direto com voce. Sem comissao de OTA.

Vale 20min?
{cal_link}

Lucas
LOBOH - Prospeccao Automatizada"""
        },
        2: {
            "assunto": "Pousada MG: taxa de ocupacao de 85% sem Booking",
            "corpo": """Oi {nome},

Pousada em Minas, dependia 70% do Booking.

Com LOBOH:
-> 200 empresas locais prospectadas
-> 12 contratos corporativos fechados
-> Ocupacao subiu pra 85%

Faz sentido conversar?
{cal_link}

Lucas"""
        },
        3: {
            "assunto": "Fica bem, {nome}",
            "corpo": """Oi {nome},

Tentei algumas vezes - tudo bem.

Se captacao corporativa virar prioridade:
{cal_link}

Lucas"""
        }
    }
}


def gerar_sinal(lead: dict) -> str:
    partes = []
    revs = int(lead.get("google_reviews", 0) or 0)
    rating = float(lead.get("google_rating", 0) or 0)
    if revs >= 50:
        partes.append(f"{revs} avaliacoes no Google")
    elif rating >= 4.5:
        partes.append(f"nota {rating} no Google")
    elif revs >= 10:
        partes.append(f"{revs} avaliacoes no Google")
    usa_rd = lead.get("usa_rdstation", "").lower() in ("true", "1", "yes")
    if usa_rd:
        partes.append("usa RD Station")
    if not partes:
        partes.append(f"otimo potencial em {lead.get('municipio', 'sua cidade')}")
    return " - ".join(partes)


def conectar_smtp():
    try:
        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10)
        server.ehlo()
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        return server
    except Exception as e:
        print(f"[ERRO SMTP] {e}")
        print("Verifique SMTP_USER e SMTP_PASS no arquivo config/.env")
        sys.exit(1)


def enviar_email(server, destinatario: str, assunto: str, corpo: str, dry_run: bool) -> bool:
    if dry_run:
        print(f"  [DRY-RUN] Para: {destinatario}")
        print(f"  [DRY-RUN] Assunto: {assunto}")
        print(f"  [DRY-RUN] Corpo (120 chars): {corpo[:120]}...")
        return True
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = assunto
        msg["From"] = f"{NOME_REMETENTE} <{SMTP_USER}>"
        msg["To"] = destinatario
        msg.attach(MIMEText(corpo, "plain", "utf-8"))
        server.sendmail(SMTP_USER, destinatario, msg.as_string())
        return True
    except Exception as e:
        print(f"  [ERRO] {destinatario}: {e}")
        return False


def processar(caminho: str, nicho: str, passo: int, dry_run: bool, limite: int):
    if nicho not in EMAILS:
        print(f"[ERRO] Nicho '{nicho}' nao encontrado. Opcoes: {list(EMAILS.keys())}")
        sys.exit(1)
    if passo not in EMAILS[nicho]:
        print(f"[ERRO] Passo {passo} invalido. Use 1, 2 ou 3.")
        sys.exit(1)

    template = EMAILS[nicho][passo]
    server = None if dry_run else conectar_smtp()

    enviados = 0
    erros = 0
    sem_email = 0
    log_rows = []

    with open(caminho, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if limite and enviados >= limite:
                break

            temperatura = row.get("temperatura", "FRIO")
            if temperatura not in ("MORNO", "QUENTE"):
                continue

            email_dest = row.get("email_verificado") or row.get("email", "")
            if not email_dest or "@" not in email_dest:
                sem_email += 1
                continue

            nome = row.get("primeiro_nome") or (row.get("socios", "").split(",")[0].strip().split(" ")[0] if row.get("socios") else row.get("nome_fantasia", "").split()[0] if row.get("nome_fantasia") else "Ola")
            empresa = row.get("nome_fantasia") or row.get("razao_social", "Sua empresa")
            cidade = row.get("municipio", "sua cidade")
            tech_stack = (row.get("tech_stack", "") or "").split(",")[0].strip() or "stack moderna"
            especialidade = row.get("especialidade") or "sua especialidade"
            sinal = gerar_sinal(row)

            assunto = template["assunto"].format(
                nome=nome, empresa=empresa, cidade=cidade,
                tech_stack=tech_stack, especialidade=especialidade,
                cal_link=CAL_LINK, sinal=sinal
            )
            corpo = template["corpo"].format(
                nome=nome, empresa=empresa, cidade=cidade,
                tech_stack=tech_stack, especialidade=especialidade,
                cal_link=CAL_LINK, sinal=sinal
            )

            status = "OK" if enviar_email(server, email_dest, assunto, corpo, dry_run) else "ERRO"
            if status == "OK":
                enviados += 1
            else:
                erros += 1

            print(f"[{enviados}] {empresa} <{email_dest}> - {status} ({temperatura})")

            log_rows.append({
                "empresa": empresa, "email": email_dest, "temperatura": temperatura,
                "passo": passo, "status": status, "timestamp": datetime.now().isoformat()
            })

            if not dry_run:
                time.sleep(random.uniform(2, 5))

    if server:
        server.quit()

    log_path = caminho.replace(".csv", f"_email_passo{passo}_log.csv")
    if log_rows:
        with open(log_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=log_rows[0].keys())
            writer.writeheader()
            writer.writerows(log_rows)

    modo = "DRY-RUN" if dry_run else "ENVIADO"
    print(f"\n{'='*50}")
    print(f"RESUMO [{modo}]: Enviados: {enviados} | Erros: {erros} | Sem email: {sem_email}")
    print(f"Log: {log_path}")
    print(f"{'='*50}")

def main():
    parser = argparse.ArgumentParser(description="LOBOH Email Sender")
    parser.add_argument("--leads", required=True, help="CSV de leads enriquecidos")
    parser.add_argument("--nicho", required=True, help="agenciasmarketing | clinicas | contabilidades | tech | hoteispousadas")
    parser.add_argument("--passo", type=int, required=True, choices=[1, 2, 3], help="Passo da cadencia: 1, 2 ou 3")
    parser.add_argument("--dry-run", action="store_true", help="Simula sem enviar (seguro)")
    parser.add_argument("--send", action="store_true", help="Envia de verdade (requer SMTP)")
    parser.add_argument("--limit", type=int, default=20, help="Limite de envios (padrao: 20)")
    args = parser.parse_args()

    dry_run = not args.send
    if dry_run:
        print("[MODO DRY-RUN] Nenhum email sera enviado. Use --send para enviar.\n")

    processar(args.leads, args.nicho, args.passo, dry_run, args.limit)

if __name__ == "__main__":
    main()
