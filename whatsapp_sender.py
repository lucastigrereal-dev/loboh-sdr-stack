#!/usr/bin/env python3
"""
LOBOH SDR — WhatsApp Sender
Gera links wa.me personalizados com mensagem pre-preenchida
e abre no navegador (Manual Task) ou exporta CSV com links prontos.

Uso:
  python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --dia 2
  python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho clinicas --dia 7 --open
  python whatsapp_sender.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --dia 2 --kommo
"""

import csv
import sys
import time
import random
import argparse
import webbrowser
from urllib.parse import quote

from integrations.kommo_client import kommo_enviar_whatsapp, kommo_status

TEMPLATES = {
    "agenciasmarketing": {
        2: """Oi {nome}! Mandei um email sobre prospeccao automatica pra {empresa} - chegou a ver?

Agencias que dependem de indicacao estao deixando muito dinheiro na mesa. A gente resolve isso (y)

- Lucas, LOBOH""",
        7: """Oi {nome}, ultima chamada -->

Tenho 1 vaga esse mes pra agencia em {cidade}.

Responde "quero" que te mando como funcionou pra uma agencia igual a sua: 20 reunioes em 30 dias.

- Lucas, LOBOH"""
    },
    "clinicas": {
        2: """Oi {nome}! Mandei um email sobre captacao de pacientes pra {empresa} - chegou a ver?

Clinicas que dependem so de plano de saude estao perdendo pacientes particulares todo mes [saude]

- Lucas, LOBOH""",
        7: """Oi {nome}, ultima chamada :)

1 vaga esse mes pra clinica em {cidade}.

Responde "quero" que te mostro como clinicas estao preenchendo agenda com pacientes particulares.

- Lucas, LOBOH"""
    },
    "contabilidades": {
        2: """Oi {nome}! Enviei um email sobre captacao de clientes pra {empresa} - viu?

Escritorios contabeis que dependem de indicacao travam o crescimento. A gente desbloqueou isso (y)

- Lucas, LOBOH""",
        7: """Oi {nome}, ultima tentativa -->

Tenho 1 vaga esse mes pra contabilidade em {cidade}.

Responde "quero" que te mostro como um escritorio fechou 8 clientes novos em 1 mes.

- Lucas, LOBOH"""
    },
    "tech": {
        2: """Oi {nome}! Mandei email sobre pipeline de vendas automatizado pra {empresa} - chegou?

Empresas tech com produto bom travam no comercial. A gente resolve a prospeccao [tech]

- Lucas, LOBOH""",
        7: """Oi {nome}, ultima chamada -->

Vaga disponivel esse mes pra tech em {cidade}.

Responde "quero" que te mostro o stack tecnico completo - voce vai gostar sendo dev ;)

- Lucas, LOBOH"""
    },
    "hoteispousadas": {
        2: """Oi {nome}! Enviei email sobre captacao de hospedes corporativos pra {empresa} - viu?

Hoteis que dependem so de OTAs (Booking, Airbnb) pagam comissao demais. Tem jeito melhor [hotel]

- Lucas, LOBOH""",
        7: """Oi {nome}, ultima vez :)

1 vaga esse mes pra hotelaria em {cidade}.

Responde "quero" que te mostro como captar empresas locais pra hospedagem corporativa direto, sem OTA.

- Lucas, LOBOH"""
    }
}

def limpar_telefone(tel: str) -> str:
    digits = "".join(c for c in str(tel) if c.isdigit())
    if not digits:
        return ""
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not digits.startswith("55"):
        digits = "55" + digits
    return digits

def gerar_link_wame(telefone: str, mensagem: str) -> str:
    tel = limpar_telefone(telefone)
    if not tel:
        return ""
    return f"https://wa.me/{tel}?text={quote(mensagem)}"

def processar_csv(caminho: str, nicho: str, dia: int, abrir_navegador: bool, limite: int, usar_kommo: bool = False):
    if nicho not in TEMPLATES:
        print(f"[ERRO] Nicho '{nicho}' nao encontrado. Opcoes: {list(TEMPLATES.keys())}")
        sys.exit(1)
    if dia not in TEMPLATES[nicho]:
        print(f"[ERRO] Dia {dia} nao existe. Use dia 2 ou 7.")
        sys.exit(1)

    template = TEMPLATES[nicho][dia]
    resultados = []
    enviados = 0

    with open(caminho, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if limite and i >= limite:
                break

            nome = row.get("primeiro_nome") or (row.get("nome_fantasia", "").split()[0] if row.get("nome_fantasia") else "Ola")
            empresa = row.get("nome_fantasia") or row.get("razao_social", "")
            cidade = row.get("municipio", "sua cidade")
            telefone = row.get("telefone", "")
            temperatura = row.get("temperatura", "FRIO")

            if temperatura not in ("MORNO", "QUENTE"):
                continue

            mensagem = template.format(nome=nome, empresa=empresa, cidade=cidade)

            if usar_kommo:
                telefone_limpo = limpar_telefone(telefone)
                if not telefone_limpo:
                    print(f"[SEM TEL] {empresa} - pulando")
                    continue

                sucesso = kommo_enviar_whatsapp(telefone_limpo, mensagem)
                status = "OK" if sucesso else "ERRO"
                resultados.append({
                    "empresa": empresa, "nome": nome, "telefone": telefone_limpo,
                    "temperatura": temperatura, "mensagem": mensagem, "status_kommo": status
                })
                enviados += 1
                print(f"[{enviados}] {empresa} ({temperatura}) - Kommo: {status}")
                time.sleep(random.uniform(3, 8))
            else:
                link = gerar_link_wame(telefone, mensagem)
                if not link:
                    print(f"[SEM TEL] {empresa} - pulando")
                    continue

                resultados.append({
                    "empresa": empresa, "nome": nome, "telefone": telefone,
                    "temperatura": temperatura, "link_wame": link, "mensagem": mensagem
                })
                enviados += 1

                print(f"[{enviados}] {empresa} ({temperatura})")
                print(f"       {link[:80]}...")
                print()

                if abrir_navegador:
                    webbrowser.open(link)
                    input("  >> Pressione ENTER para o proximo lead...")

    output_path = caminho.replace(".csv", f"_wame_dia{dia}.csv")
    if resultados:
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=resultados[0].keys())
            writer.writeheader()
            writer.writerows(resultados)

    print(f"\n{'='*50}")
    print(f"RESUMO: {enviados} links gerados | CSV: {output_path}")
    print(f"{'='*50}")

def main():
    parser = argparse.ArgumentParser(description="LOBOH WhatsApp Sender")
    parser.add_argument("--leads", required=True)
    parser.add_argument("--nicho", required=True, help="agenciasmarketing | clinicas | contabilidades | tech | hoteispousadas")
    parser.add_argument("--dia", type=int, required=True, choices=[2, 7])
    parser.add_argument("--open", action="store_true", dest="abrir", help="Abre links no navegador um a um")
    parser.add_argument("--kommo", action="store_true", help="Envia via Kommo CRM API em vez de wa.me links")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    if args.kommo:
        s = kommo_status()
        if s.get("ok"):
            print(f"[KOMMO] Conectado: {s.get('conta')} ({s.get('subdomain')})")
        else:
            print(f"[KOMMO] ERRO ao conectar: {s.get('erro')}")
            print("Verifique KOMMO_SUBDOMAIN e KOMMO_LONG_LIVED_TOKEN no .env")
            sys.exit(1)

    processar_csv(args.leads, args.nicho, args.dia, args.abrir, args.limit, usar_kommo=args.kommo)

if __name__ == "__main__":
    main()
