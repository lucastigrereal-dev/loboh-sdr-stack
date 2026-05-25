#!/usr/bin/env python3
"""
LOBOH SDR - Cadencia 5 Passos (Email + WhatsApp)
5 Nichos x 5 Passos = 25 templates calibrados

Dia 0: Email abertura | Dia 2: WhatsApp leve | Dia 4: Email prova
Dia 7: WhatsApp urgencia | Dia 10: Email break-up

Uso:
  from sequences.cadencia_5_passos import obter_proximo_passo, CADENCIAS
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class PassoCadencia:
    dia: int
    canal: str          # email | whatsapp
    tipo: str           # abertura | toque_leve | followup_prova | urgencia | breakup
    assunto: str
    corpo: str


# ===========================================================================
# 5 NICHOS x 5 PASSOS - Templates do Perplexity (2026-05-24)
# ===========================================================================

CADENCIAS = {

    # ── NICHO 1: Agencias de Marketing ──
    "agencias_marketing": [
        PassoCadencia(dia=0, canal="email", tipo="abertura",
            assunto="20min essa semana, {primeiro_nome}?",
            corpo="""Oi {primeiro_nome},

Vi que a {empresa} tem {sinal_digital} - perfil exato de agencia que a gente ajuda a escalar.

A LOBOH prospecta 100 empresas/dia pra voce automaticamente, qualifica e agenda reuniao. Sem SDR humano.

Vale 20min? {link_cal}

Lucas"""),

        PassoCadencia(dia=2, canal="whatsapp", tipo="toque_leve",
            assunto="",
            corpo="""Oi {primeiro_nome}! Mandei um email sobre prospeccao automatica pra {empresa} - chegou a ver?

Agencias que dependem de indicacao estao deixando muito dinheiro na mesa. A gente resolve isso (y)

- Lucas, LOBOH"""),

        PassoCadencia(dia=4, canal="email", tipo="followup_prova",
            assunto="Como uma agencia SP chegou a 20 reunioes/mes",
            corpo="""{primeiro_nome},

Agencia em SP, 8 funcionarios, dependia 100% de indicacao.

30 dias com LOBOH: 800 leads → 20 reunioes agendadas.
Custo: R$990/mes vs R$4.500 de SDR.

Faz sentido conversar? {link_cal}

Lucas"""),

        PassoCadencia(dia=7, canal="whatsapp", tipo="urgencia",
            assunto="",
            corpo="""{primeiro_nome}, ultima chamada -->

Tenho 1 vaga esse mes pra agencia em {cidade}.

Responde "quero" que te mando como funcionou pra uma agencia igual a sua: 20 reunioes em 30 dias."""),

        PassoCadencia(dia=10, canal="email", tipo="breakup",
            assunto="Vou deixar voce em paz",
            corpo="""{primeiro_nome}, tentei algumas vezes - nao e o momento, tudo bem.

Quando prospeccao virar prioridade: {link_cal}

Lucas"""),
    ],

    # ── NICHO 2: Clinicas ──
    "clinicas": [
        PassoCadencia(dia=0, canal="email", tipo="abertura",
            assunto="Sua clinica aparece pra quem busca {especialidade}?",
            corpo="""Oi {primeiro_nome},

Vi a {empresa} no Google - {sinal_digital}, otima reputacao.

O problema: clinicas com boa reputacao perdem pacientes particulares por falta de prospeccao ativa.

A LOBOH faz isso automaticamente. Vale 20min? {link_cal}

Lucas"""),

        PassoCadencia(dia=2, canal="whatsapp", tipo="toque_leve",
            assunto="",
            corpo="""Oi {primeiro_nome}! Vi que mandei um email sobre captacao de pacientes pra {empresa} - chegou a ver?

Clinicas que dependem so de plano de saude estao perdendo pacientes particulares todo mes [saude]

- Lucas, LOBOH"""),

        PassoCadencia(dia=4, canal="email", tipo="followup_prova",
            assunto="Clinica em BH: agenda cheia em 45 dias",
            corpo="""{primeiro_nome},

Clinica odontologica, dependia so de indicacao e plano.

45 dias com LOBOH: 600 leads qualificados → 15 agendamentos de pacientes particulares por semana.

Conversa rapida? {link_cal}

Lucas"""),

        PassoCadencia(dia=7, canal="whatsapp", tipo="urgencia",
            assunto="",
            corpo="""{primeiro_nome}, ultima vez que apareco :)

1 vaga esse mes pra clinica em {cidade}.

Responde "quero" que te mostro como clinicas estao preenchendo agenda com pacientes particulares."""),

        PassoCadencia(dia=10, canal="email", tipo="breakup",
            assunto="Sem pressao, {primeiro_nome}",
            corpo="""{primeiro_nome}, fica sem pressao - claramente nao e o momento.

Se a agenda particular virar prioridade: {link_cal}

Lucas"""),
    ],

    # ── NICHO 3: Contabilidades ──
    "contabilidades": [
        PassoCadencia(dia=0, canal="email", tipo="abertura",
            assunto="Quantos clientes novos {empresa} fecha por mes?",
            corpo="""Oi {primeiro_nome},

A maioria dos escritorios contabeis fecha 1-2 clientes/mes - quase tudo por indicacao.

A LOBOH prospecta empresas com CNPJ ativo que precisam de contador, qualifica e entrega na sua agenda.

Vale 20min? {link_cal}

Lucas"""),

        PassoCadencia(dia=2, canal="whatsapp", tipo="toque_leve",
            assunto="",
            corpo="""Oi {primeiro_nome}! Enviei um email sobre captacao de clientes pra {empresa} - viu?

Escritorios contabeis que dependem de indicacao travam o crescimento. A gente desbloqueou isso (y)

- Lucas, LOBOH"""),

        PassoCadencia(dia=4, canal="email", tipo="followup_prova",
            assunto="Escritorio RJ: 8 clientes novos em 30 dias",
            corpo="""{primeiro_nome},

Escritorio contabil, 3 socios, crescia so por indicacao.

Com LOBOH: prospectamos MEIs e LTDAs com CNPJ ativo na regiao → 8 novos contratos em 30 dias.

Faz sentido? {link_cal}

Lucas"""),

        PassoCadencia(dia=7, canal="whatsapp", tipo="urgencia",
            assunto="",
            corpo="""{primeiro_nome}, ultima tentativa -->

Tenho 1 vaga esse mes pra contabilidade em {cidade}.

Responde "quero" que te mostro como um escritorio fechou 8 clientes novos em 1 mes."""),

        PassoCadencia(dia=10, canal="email", tipo="breakup",
            assunto="Deixo voce em paz, {primeiro_nome}",
            corpo="""{primeiro_nome}, fica tranquilo - sem pressao.

Se captacao ativa virar pauta: {link_cal}

Lucas"""),
    ],

    # ── NICHO 4: Tech / Software ──
    "tech": [
        PassoCadencia(dia=0, canal="email", tipo="abertura",
            assunto="Vi que {empresa} usa {tech_name}",
            corpo="""Oi {primeiro_nome},

Vi que a {empresa} usa {tech_name} - stack solido.

O gargalo na maioria das techs e o comercial: produto pronto, pipeline vazio.

A LOBOH automatiza prospeccao B2B com Python + APIs. 20min essa semana? {link_cal}

Lucas"""),

        PassoCadencia(dia=2, canal="whatsapp", tipo="toque_leve",
            assunto="",
            corpo="""Oi {primeiro_nome}! Mandei email sobre pipeline de vendas automatizado pra {empresa} - chegou?

Empresas tech com produto bom travam no comercial. A gente resolve a prospeccao [tech]

- Lucas, LOBOH"""),

        PassoCadencia(dia=4, canal="email", tipo="followup_prova",
            assunto="SaaS SP: 25 demos agendados em 1 mes",
            corpo="""{primeiro_nome},

SaaS B2B, produto maduro, pipeline dependia de outbound manual.

Com LOBOH: 1.000 empresas prospectadas → 25 demos agendados em 30 dias. CAC caiu 60%.

Conversa? {link_cal}

Lucas"""),

        PassoCadencia(dia=7, canal="whatsapp", tipo="urgencia",
            assunto="",
            corpo="""{primeiro_nome}, ultima chamada -->

Vaga disponivel esse mes pra tech em {cidade}.

Responde "quero" que te mostro o stack tecnico completo - voce vai gostar sendo dev ;)"""),

        PassoCadencia(dia=10, canal="email", tipo="breakup",
            assunto="Ok, {primeiro_nome} - sem pressao",
            corpo="""{primeiro_nome}, claramente nao e o timing certo.

Quando pipeline virar prioridade: {link_cal}

Lucas"""),
    ],

    # ── NICHO 5: Hoteis / Pousadas ──
    "hoteis_pousadas": [
        PassoCadencia(dia=0, canal="email", tipo="abertura",
            assunto="{empresa} capta hospedes corporativos?",
            corpo="""Oi {primeiro_nome},

Vi a {empresa} no Google - {sinal_digital}, localizacao otima para viajantes corporativos.

A LOBOH prospecta empresas da regiao que mandam funcionarios viajar e conecta direto com voce.

Sem comissao de OTA. Vale 20min? {link_cal}

Lucas"""),

        PassoCadencia(dia=2, canal="whatsapp", tipo="toque_leve",
            assunto="",
            corpo="""Oi {primeiro_nome}! Enviei email sobre captacao de hospedes corporativos pra {empresa} - viu?

Hoteis que dependem so de OTAs (Booking, Airbnb) pagam comissao demais. Tem jeito melhor [hotel]

- Lucas, LOBOH"""),

        PassoCadencia(dia=4, canal="email", tipo="followup_prova",
            assunto="Pousada MG: taxa de ocupacao de 85% sem Booking",
            corpo="""{primeiro_nome},

Pousada em Minas, dependia 70% do Booking.

Com LOBOH: prospectamos 200 empresas locais → 12 contratos corporativos → ocupacao subiu pra 85%.

Faz sentido conversar? {link_cal}

Lucas"""),

        PassoCadencia(dia=7, canal="whatsapp", tipo="urgencia",
            assunto="",
            corpo="""{primeiro_nome}, ultima vez :)

1 vaga esse mes pra hotelaria em {cidade}.

Responde "quero" que te mostro como captar empresas locais pra hospedagem corporativa direto, sem OTA."""),

        PassoCadencia(dia=10, canal="email", tipo="breakup",
            assunto="Fica bem, {primeiro_nome}",
            corpo="""{primeiro_nome}, tentei algumas vezes - tudo bem.

Se captacao corporativa virar prioridade: {link_cal}

Lucas"""),
    ],
}


# ---------------------------------------------------------------------------
# Personalizacao
# ---------------------------------------------------------------------------

def gerar_sinal_digital(lead: dict) -> str:
    """Gera a frase de abertura personalizada baseada nos sinais do lead."""
    partes = []
    google_reviews = int(lead.get("google_reviews", 0) or 0)
    google_rating = float(lead.get("google_rating", 0) or 0)
    usa_rd = lead.get("usa_rdstation", "").lower() in ("true", "1", "yes")
    usa_crm = lead.get("usa_crm", "").lower() in ("true", "1", "yes")
    instagram = lead.get("instagram", "")

    if google_reviews >= 50:
        partes.append(f"{google_reviews} avaliacoes no Google")
    elif google_rating >= 4.5:
        partes.append(f"nota {google_rating} no Google")
    elif google_reviews >= 10:
        partes.append(f"{google_reviews} avaliacoes no Google")

    if usa_rd:
        partes.append("usa RD Station")
    elif usa_crm:
        partes.append("tem CRM estruturado")
    elif instagram:
        partes.append(f"presenca ativa no Instagram ({instagram})")

    if not partes:
        partes.append(f"otimo potencial em {lead.get('municipio', 'sua cidade')}")

    return " - ".join(partes)


def extrair_primeiro_nome(lead: dict) -> str:
    socios = lead.get("socios", "")
    if socios:
        return socios.split(",")[0].strip().split(" ")[0]
    return "Responsavel"


def extrair_tech_name(lead: dict) -> str:
    tech = lead.get("tech_stack", "")
    if tech:
        return tech.split(",")[0].strip()
    return "tecnologia moderna"


def renderizar_mensagem(template: str, lead: dict, link_cal: str) -> str:
    return template.format(
        primeiro_nome=extrair_primeiro_nome(lead),
        empresa=lead.get("nome_fantasia") or lead.get("razao_social", "sua empresa"),
        cidade=lead.get("municipio", "sua cidade"),
        sinal_digital=gerar_sinal_digital(lead),
        link_cal=link_cal,
        tech_name=extrair_tech_name(lead),
        especialidade=lead.get("especialidade") or "sua especialidade",
    )


# ---------------------------------------------------------------------------
# Engine da cadencia
# ---------------------------------------------------------------------------

def obter_proximo_passo(lead: dict, nicho: str) -> Optional[PassoCadencia]:
    cadencia = CADENCIAS.get(nicho)
    if not cadencia:
        return None
    toque = lead.get("toque_atual", 0)
    if isinstance(toque, str):
        toque = int(toque) if toque.isdigit() else 0
    if toque >= len(cadencia):
        return None
    return cadencia[toque]


def passos_pendentes_hoje(lead: dict, nicho: str) -> list[PassoCadencia]:
    data_str = lead.get("data_captura", "")
    try:
        data_captura = datetime.fromisoformat(data_str)
    except (ValueError, TypeError):
        data_captura = datetime.now()

    dias = (datetime.now() - data_captura).days
    cadencia = CADENCIAS.get(nicho, [])
    toque = lead.get("toque_atual", 0)
    if isinstance(toque, str):
        toque = int(toque) if toque.isdigit() else 0

    pendentes = []
    for i, passo in enumerate(cadencia):
        if i < toque:
            continue
        if passo.dia <= dias:
            pendentes.append(passo)
    return pendentes


def resumo_cadencia(nicho: str) -> str:
    cadencia = CADENCIAS.get(nicho)
    if not cadencia:
        return f"Nicho '{nicho}' nao encontrado. Opcoes: {list(CADENCIAS.keys())}"
    emoji = {"email": "[EMAIL]", "whatsapp": "[WHATSAPP]"}
    linhas = [f"Cadencia {nicho} - 5 passos em 10 dias:", ""]
    for p in cadencia:
        linhas.append(f"  Dia {p.dia}: {emoji.get(p.canal, '')} {p.canal.upper()} - {p.tipo}")
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# CLI Demo
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    nicho = sys.argv[1] if len(sys.argv) > 1 else "agencias_marketing"
    print(resumo_cadencia(nicho))
    print()

    lead_demo = {
        "nome_fantasia": "Agencia Criativa Digital",
        "municipio": "Sao Paulo",
        "socios": "Joao Silva, Maria Souza",
        "google_reviews": "85",
        "google_rating": "4.7",
        "usa_rdstation": "True",
        "tech_stack": "RD Station, WordPress, Cloudflare",
        "toque_atual": 0,
        "data_captura": datetime.now().isoformat(),
    }
    link = "https://cal.com/loboh/30min"
    passo = obter_proximo_passo(lead_demo, nicho)
    if passo:
        print("=== PROXIMO PASSO (DEMO) ===")
        print(f"Dia {passo.dia} | Canal: {passo.canal}")
        if passo.assunto:
            print(f"Assunto: {passo.assunto}")
        print()
        print(renderizar_mensagem(passo.corpo, lead_demo, link))
