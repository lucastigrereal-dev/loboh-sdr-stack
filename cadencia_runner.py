#!/usr/bin/env python3
"""
LOBOH SDR — Cadencia Runner
Orquestrador que calcula qual passo da cadencia executar baseado
na data de captura do lead e dispara email_sender.py / whatsapp_sender.py.

Uso:
  python cadencia_runner.py --leads outputs/leads_sp.csv --nicho agenciasmarketing
  python cadencia_runner.py --leads outputs/leads_sp.csv --nicho clinicas --send
  python cadencia_runner.py --leads outputs/leads_sp.csv --nicho agenciasmarketing --send --kommo
"""

import csv
import sys
import argparse
import subprocess
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def calcular_passo(data_captura: str, toque_atual: int) -> tuple[int | None, int | None]:
    """
    Retorna (passo_email, dia_wame) com base nos dias desde a captura.
    passo_email: 1, 2, 3 ou None (se nao ha email pendente)
    dia_wame: 2, 7 ou None (se nao ha WhatsApp pendente)
    """
    try:
        data = datetime.fromisoformat(data_captura)
    except (ValueError, TypeError):
        return None, None

    dias = (datetime.now() - data).days

    email_map = {0: 1, 4: 2, 10: 3}
    wame_map = {2: 2, 7: 7}

    passo_email = None
    dia_wame = None

    for dia_gatilho, passo in sorted(email_map.items()):
        if dias >= dia_gatilho and toque_atual <= dia_gatilho:
            passo_email = passo

    for dia_gatilho, dia in sorted(wame_map.items()):
        if dias >= dia_gatilho and toque_atual <= dia_gatilho:
            dia_wame = dia

    return passo_email, dia_wame


def processar_csv(caminho: str, nicho: str, send: bool, limite: int, usar_kommo: bool = False):
    # Agrupar leads por passo pendente
    leads_email = []
    leads_wame = {2: [], 7: []}

    with open(caminho, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if limite and i >= limite:
                break

            temperatura = row.get("temperatura", "FRIO")
            if temperatura not in ("MORNO", "QUENTE"):
                continue

            data_captura = row.get("data_captura", "")
            toque_atual = int(row.get("toque_atual", 0) or 0)

            passo_email, dia_wame = calcular_passo(data_captura, toque_atual)

            if passo_email:
                leads_email.append(row)
            if dia_wame:
                leads_wame[dia_wame].append(row)

    print(f"=== CADENCIA RUNNER: {nicho} ===")
    print(f"Leads com email pendente: {len(leads_email)}")
    print(f"Leads com WhatsApp Dia 2 pendente: {len(leads_wame[2])}")
    print(f"Leads com WhatsApp Dia 7 pendente: {len(leads_wame[7])}")
    print()

    flag = "--send" if send else "--dry-run"
    kommo_flag = "--kommo" if usar_kommo else ""

    # Disparar emails (passos 1, 2, 3)
    for passo in [1, 2, 3]:
        leads_passo = [l for l in leads_email if calcular_passo(
            l.get("data_captura", ""),
            int(l.get("toque_atual", 0) or 0)
        )[0] == passo]
        if leads_passo:
            print(f"[EMAIL PASSO {passo}] {len(leads_passo)} leads")
            # Escrever CSV temporario so com esses leads
            tmp_csv = caminho.replace(".csv", f"_tmp_passo{passo}.csv")
            with open(tmp_csv, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=leads_passo[0].keys())
                writer.writeheader()
                writer.writerows(leads_passo)
            subprocess.run([
                sys.executable, str(BASE_DIR / "email_sender.py"),
                "--leads", tmp_csv,
                "--nicho", nicho,
                "--passo", str(passo),
                flag,
                "--limit", str(len(leads_passo))
            ])

    # Disparar WhatsApp (Dia 2, Dia 7)
    for dia in [2, 7]:
        if leads_wame[dia]:
            print(f"[WHATSAPP DIA {dia}] {len(leads_wame[dia])} leads")
            tmp_csv = caminho.replace(".csv", f"_tmp_wame_dia{dia}.csv")
            with open(tmp_csv, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=leads_wame[dia][0].keys())
                writer.writeheader()
                writer.writerows(leads_wame[dia])
            cmd = [
                sys.executable, str(BASE_DIR / "whatsapp_sender.py"),
                "--leads", tmp_csv,
                "--nicho", nicho,
                "--dia", str(dia),
                "--limit", str(len(leads_wame[dia]))
            ]
            if usar_kommo:
                cmd.append("--kommo")
            subprocess.run(cmd)

    print("\nCadencia concluida.")


def main():
    parser = argparse.ArgumentParser(description="LOBOH Cadencia Runner")
    parser.add_argument("--leads", required=True, help="CSV de leads enriquecidos")
    parser.add_argument("--nicho", required=True, help="agenciasmarketing | clinicas | contabilidades | tech | hoteispousadas")
    parser.add_argument("--send", action="store_true", help="Envia de verdade (sem flag = dry-run)")
    parser.add_argument("--kommo", action="store_true", help="Envia WhatsApp via Kommo CRM em vez de wa.me")
    parser.add_argument("--limit", type=int, default=0, help="Limite de leads a processar")
    args = parser.parse_args()

    nicho_map = {
        "agenciasmarketing": "agenciasmarketing",
        "clinicas": "clinicas",
        "contabilidades": "contabilidades",
        "tech": "tech",
        "hoteispousadas": "hoteispousadas",
    }

    if args.nicho not in nicho_map:
        print(f"[ERRO] Nicho '{args.nicho}' invalido. Opcoes: {list(nicho_map.keys())}")
        sys.exit(1)

    processar_csv(args.leads, args.nicho, args.send, args.limit, usar_kommo=args.kommo)


if __name__ == "__main__":
    main()
