#!/usr/bin/env python3
"""LOBOH SDR SUPREMO — Mission Control Dashboard"""
import json, csv, os
from datetime import datetime
from collections import defaultdict

def calcular_kpis(arquivo_contatados="leads_contatados.csv", arquivo_qualificados="leads_qualificados.csv"):
    contatados = []
    if os.path.exists(arquivo_contatados):
        with open(arquivo_contatados, newline="", encoding="utf-8") as f:
            contatados = list(csv.DictReader(f))
    qualificados = []
    if os.path.exists(arquivo_qualificados):
        with open(arquivo_qualificados, newline="", encoding="utf-8") as f:
            qualificados = list(csv.DictReader(f))

    if not contatados:
        return {"status": "SEM_DADOS", "meta_mensal": {"leads_mapeados": 1200, "leads_contatados": 800, "reunioes_alvo": 30}}

    enviados = sum(1 for l in contatados if l.get("status_disparo") == "ENVIADO")
    hot = sum(1 for l in qualificados if l.get("categoria") == "HOT")
    meeting = sum(1 for l in qualificados if l.get("categoria") == "MEETING")
    total_replies = len(qualificados)
    reply_rate = (total_replies / enviados * 100) if enviados else 0
    meeting_rate = (meeting / len(contatados) * 100) if contatados else 0

    por_nicho = defaultdict(int)
    for l in contatados:
        por_nicho[l.get("nicho", "N/A")] += 1

    return {
        "timestamp": datetime.now().isoformat(),
        "funil": {"mapeados": len(contatados), "enviados": enviados, "replies": total_replies, "hot_leads": hot, "reunioes": meeting},
        "taxas": {"reply_rate_pct": round(reply_rate, 1), "meeting_rate_pct": round(meeting_rate, 1)},
        "distribuicao": {"por_nicho": dict(por_nicho)},
        "status": "OK" if reply_rate >= 15 else "ABAIXO_META"
    }

if __name__ == "__main__":
    kpis = calcular_kpis()
    print(json.dumps(kpis, indent=2, ensure_ascii=False))
    with open("mission_control_report.json", "w") as f:
        json.dump(kpis, f, indent=2, ensure_ascii=False)
