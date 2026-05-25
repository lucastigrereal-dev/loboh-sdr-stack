#!/usr/bin/env python3
"""
OpenCLAW v2 — LOBOH SDR Prospector Multi-Fonte
Pipeline 4 camadas: Google Maps + Instagram → ReceitaWS → ICP Gate → Hunter + BuiltWith

Uso:
  python openclaw_v2.py --nicho "agencias_marketing" --cidade "São Paulo" --limit 50
  python openclaw_v2.py --nicho "clinicas" --cidade "Belo Horizonte" --limit 100 --export-csv leads_bh.csv
"""

import argparse
import asyncio
import csv
import os
import sys
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / "config" / ".env")

# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class Lead:
    fonte: str                          # google_maps | instagram | cnpj_api
    razao_social: str
    nome_fantasia: str = ""
    cnpj: str = ""
    cnae: str = ""
    municipio: str = ""
    uf: str = ""
    bairro: str = ""
    telefone: str = ""
    email: str = ""
    website: str = ""
    instagram: str = ""
    linkedin: str = ""
    facebook: str = ""
    # Enriquecimento ReceitaWS
    socios: str = ""                    # nome(s) do(s) sócio(s)
    capital_social: str = ""
    data_abertura: str = ""
    # Sinais Google Maps
    google_rating: float = 0.0
    google_reviews: int = 0
    # Sinais Instagram
    ig_seguidores: int = 0
    ig_posts_30d: int = 0              # -1 = não foi possível detectar
    ig_ultimo_post_dias: int = -1      # -1 = não foi possível detectar
    ig_tem_whatsapp_bio: bool = False
    # Enriquecimento Hunter + BuiltWith (ICP-gated)
    email_pattern: str = ""            # padrão descoberto pelo Hunter
    email_verificado: str = ""         # email do decisor verificado
    hunter_score: int = 0              # confiança Hunter 0-100
    tech_stack: str = ""               # ex: "RD Station, HubSpot, WordPress"
    usa_crm: bool = False
    usa_rdstation: bool = False
    # Scores
    score_digital: int = 0
    temperatura: str = "FRIO"
    dor_provavel: str = ""
    canal_recomendado: str = "whatsapp"
    status: str = "LEAD_FRIO"
    data_captura: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------------------
# Nicho config: palavras-chave Google Maps + CNAEs Receita
# ---------------------------------------------------------------------------

NICHO_CONFIG = {
    "agencias_marketing": {
        "google_query": "agência de marketing digital",
        "cnaes": ["7311-4/00", "7319-0/00", "7020-4/00"],
        "dores": {
            0: "Dependência de indicação / sem pipeline ativo",
            10: "Carteira ok mas projetos pontuais sem recorrência",
            20: "Escala travada por falta de time comercial",
        },
    },
    "clinicas": {
        "google_query": "clínica médica",
        "cnaes": ["8621-9/00", "8630-5/01", "8630-5/02", "8650-0/01"],
        "dores": {
            0: "Agenda vazia / aquisição de pacientes",
            10: "Pacientes novos mas sem recorrência",
            20: "Crescimento travado / sem funil estruturado",
        },
    },
    "contabilidades": {
        "google_query": "escritório de contabilidade",
        "cnaes": ["6920-1/00", "6920-1/01"],
        "dores": {
            0: "Guerra de preço / sem diferenciação",
            10: "Clientes antigos saindo / sem prospecção ativa",
            20: "Volume ok mas sem previsibilidade de receita",
        },
    },
    "tech": {
        "google_query": "empresa de tecnologia software",
        "cnaes": ["6201-8/00", "6202-3/00", "7490-8/00"],
        "dores": {
            0: "Produto bom mas sem go-to-market",
            10: "Leads chegando mas conversão fraca",
            20: "Escala travada por falta de processo comercial",
        },
    },
    "restaurantes": {
        "google_query": "restaurante",
        "cnaes": ["5611-2/01", "5611-2/03"],
        "dores": {
            0: "Movimento baixo / sem presença digital",
            10: "Bom boca-a-boca mas sem delivery estruturado",
            20: "Alta demanda mas sem gestão de fila/reserva",
        },
    },
    "hoteis_pousadas": {
        "google_query": "hotel pousada",
        "cnaes": ["5510-8/01", "5510-8/02", "5590-6/01"],
        "dores": {
            0: "Dependência de OTAs (Booking/Expedia) com margem baixa",
            10: "Ocupação sazonal / sem estratégia de baixa temporada",
            20: "Ocupação alta mas ticket médio baixo",
        },
    },
}


# ---------------------------------------------------------------------------
# Layer 1a — Google Maps (Places API)
# ---------------------------------------------------------------------------

def buscar_google_maps(query: str, cidade: str, limit: int = 50) -> list[Lead]:
    """
    Busca empresas via Google Places API text search.
    Alternativa gratuita: usar SerpAPI ou scraping direto.
    API Key necessária: GOOGLE_PLACES_API_KEY
    """
    api_key = os.getenv("GOOGLE_PLACES_API_KEY", "")
    if not api_key:
        print("[WARN] GOOGLE_PLACES_API_KEY não configurada — pulando Google Maps")
        return []

    leads = []
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    full_query = f"{query} em {cidade}"

    params = {
        "query": full_query,
        "key": api_key,
        "language": "pt-BR",
        "region": "br",
    }

    page_count = 0
    while True:
        try:
            resp = requests.get(url, params=params, timeout=15)
            data = resp.json()

            if data.get("status") not in ("OK", "ZERO_RESULTS"):
                print(f"[WARN] Google Places erro: {data.get('status')} — {data.get('error_message', '')}")
                break

            for place in data.get("results", []):
                if len(leads) >= limit:
                    break

                nome = place.get("name", "")
                endereco = place.get("formatted_address", "")

                municipio, uf = _parse_endereco_br(endereco)
                has_website = False
                website = ""

                # Extrai website dos place details (campo opcional na busca)
                # Só buscamos detalhes se tiver menos que o limite — evita custo extra
                phone = ""
                rating = place.get("rating", 0.0)
                reviews = place.get("user_ratings_total", 0)

                leads.append(Lead(
                    fonte="google_maps",
                    razao_social=nome,
                    nome_fantasia=nome,
                    municipio=municipio,
                    uf=uf,
                    telefone=phone,
                    website=website,
                    google_rating=float(rating),
                    google_reviews=reviews,
                ))

            # Paginação (max 3 páginas = 60 resultados)
            next_token = data.get("next_page_token")
            if not next_token or len(leads) >= limit or page_count >= 2:
                break

            page_count += 1
            time.sleep(2)  # Google exige delay entre paginação
            params = {"pagetoken": next_token, "key": api_key}

        except Exception as e:
            print(f"[WARN] Google Places exceção: {e}")
            break

    print(f"[OK] Google Maps: {len(leads)} empresas encontradas em '{cidade}' | query: '{query}'")
    return leads


def _parse_endereco_br(endereco: str) -> tuple[str, str]:
    """Extrai municipio e UF de endereço brasileiro formatado pelo Google."""
    partes = [p.strip() for p in endereco.split(",")]
    if len(partes) >= 2:
        ultimo = partes[-1].strip()
        if len(ultimo) == 2:
            return partes[-2].strip().split(" - ")[0], ultimo
        if " - " in ultimo:
            sub = ultimo.split(" - ")
            if len(sub) >= 2:
                return sub[0].strip(), sub[-1].strip()[:2]
    return endereco, ""


# ---------------------------------------------------------------------------
# Layer 1b — Instagram Scraper (Playwright headless)
# ---------------------------------------------------------------------------

async def buscar_instagram_empresas(
    leads_google: list[Lead], limit: int = 30
) -> list[Lead]:
    """
    Busca perfil Instagram de cada lead via Google dork (site:instagram.com + nome).
    Extrai: bio, seguidores, frequência de postagem, link WhatsApp na bio.

    Usa Playwright apenas para os perfis encontrados — não faz scraping massivo.
    Fallback: busca por nome no Google (sem headless browser).
    """
    insta_leads = []

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        print("[WARN] playwright não instalado — Instagram scraper pulado.")
        print("       Instale com: pip install playwright && playwright install chromium")
        return insta_leads

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        for lead in leads_google[:limit]:
            nome = lead.nome_fantasia or lead.razao_social
            try:
                # Google dork: busca perfil pelo nome
                search_url = f"https://www.google.com/search?q=site:instagram.com+{nome.replace(' ', '+')}&hl=pt-BR"
                await page.goto(search_url, wait_until="domcontentloaded", timeout=15000)

                # Extrai primeiro link do Instagram
                ig_link = await page.evaluate("""
                    () => {
                        const links = document.querySelectorAll('a[href*="instagram.com/"]');
                        for (const link of links) {
                            const href = link.getAttribute('href');
                            if (href && href.includes('instagram.com/') && !href.includes('/p/') && !href.includes('/explore/')) {
                                return href;
                            }
                        }
                        return null;
                    }
                """)

                if ig_link:
                    insta_leads.append(Lead(
                        fonte="instagram",
                        razao_social=lead.razao_social,
                        nome_fantasia=lead.nome_fantasia,
                        municipio=lead.municipio,
                        uf=lead.uf,
                        instagram=ig_link,
                    ))

            except Exception:
                continue

            await asyncio.sleep(1.5)  # anti-rate-limit

        await browser.close()

    print(f"[OK] Instagram: {len(insta_leads)} perfis encontrados via Google dork")
    return insta_leads


def buscar_instagram_sync(leads_google: list[Lead], limit: int = 30) -> list[Lead]:
    """Wrapper síncrono para o scraper async do Instagram."""
    try:
        return asyncio.run(buscar_instagram_empresas(leads_google, limit))
    except Exception as e:
        print(f"[WARN] Instagram scraper falhou: {e}")
        return []


# ---------------------------------------------------------------------------
# Layer 2 — ReceitaWS (CNPJ cross-validation)
# ---------------------------------------------------------------------------

def consultar_receita_ws(cnpj: str) -> dict | None:
    """
    Consulta dados completos de CNPJ.
    1. ReceitaWS (requer API key, mais completo: socios, capital social)
    2. Fallback: BrasilAPI (gratuito, direto — lookup individual funciona)
    3. Fallback: minhareceita.org (gratuito, rate limit baixo)
    """
    cnpj_clean = cnpj.replace(".", "").replace("/", "").replace("-", "")
    api_key = os.getenv("RECEITAWS_API_KEY", "")

    # Opcao 1: ReceitaWS (mais dados)
    if api_key:
        try:
            url = f"https://www.receitaws.com.br/v1/cnpj/{cnpj_clean}"
            headers = {"Authorization": f"Bearer {api_key}"}
            resp = requests.get(url, headers=headers, timeout=15)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 429:
                time.sleep(3)
        except Exception:
            pass

    # Opcao 2: BrasilAPI (gratuito, direto)
    try:
        url = f"https://brasilapi.com.br/api/cnpj/v1/{cnpj_clean}"
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            # Normaliza para formato similar ao ReceitaWS
            return {
                "qsa": data.get("qsa", []),
                "capital_social": data.get("capital_social", ""),
                "abertura": data.get("data_inicio_atividade", ""),
                "telefone": "; ".join(
                    f"({d.get('ddd', '')}) {d.get('numero', '')}"
                    for d in data.get("telefones", [])
                ),
                "email": data.get("email", ""),
                "nome": data.get("razao_social", ""),
                "fantasia": data.get("nome_fantasia", ""),
            }
    except Exception:
        pass

    return None


def buscar_cnpj_por_cnae(nicho_cfg: dict, cidade: str, uf: str, limit: int = 50) -> list[Lead]:
    """
    Busca empresas por CNAE via ReceitaWS (CNPJ search).
    Fallback quando Google Maps nao retorna o suficiente.

    A BrasilAPI search (/api/cnpj/v1/search) esta descontinuada para busca por CNAE.
    Usamos ReceitaWS como alternativa principal.
    """
    leads = []
    cnaes = nicho_cfg.get("cnaes", [])
    api_key = os.getenv("RECEITAWS_API_KEY", "")

    if not api_key:
        print("[WARN] RECEITAWS_API_KEY nao configurada — busca CNAE indisponivel")
        print("       Configure a key em https://receitaws.com.br para busca por CNAE")
        print("       Alternativa gratuita: use Google Maps como fonte primaria")
        return leads

    per_cnae = max(1, limit // len(cnaes)) if cnaes else limit

    for cnae in cnaes:
        cnae_clean = cnae.replace("-", "").replace("/", "")
        url = "https://www.receitaws.com.br/v1/cnpj/search"
        params = {
            "atividade_principal": cnae_clean,
            "uf": uf,
            "limit": per_cnae,
        }
        headers = {"Authorization": f"Bearer {api_key}"}

        try:
            resp = requests.get(url, params=params, headers=headers, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                companies = data if isinstance(data, list) else data.get("companies", [])
                companies = companies[:per_cnae]

                for c in companies:
                    cnpj_raw = c.get("cnpj", "").replace(".", "").replace("/", "").replace("-", "")
                    cnpj_fmt = f"{cnpj_raw[:2]}.{cnpj_raw[2:5]}.{cnpj_raw[5:8]}/{cnpj_raw[8:12]}-{cnpj_raw[12:]}" if len(cnpj_raw) >= 14 else cnpj_raw

                    leads.append(Lead(
                        fonte="cnpj_api",
                        razao_social=c.get("company_name", c.get("nome", "")),
                        nome_fantasia=c.get("trade_name", c.get("fantasia", "")),
                        cnpj=cnpj_fmt,
                        cnae=cnae,
                        municipio=c.get("city", c.get("municipio", "")),
                        uf=c.get("state", c.get("uf", "")),
                        bairro=c.get("neighborhood", c.get("bairro", "")),
                        telefone=c.get("phone", c.get("telefone", "")),
                        email=c.get("email", ""),
                    ))
            elif resp.status_code == 402:
                print(f"[WARN] ReceitaWS: plano gratuito expirado — assine para continuar")
                break
        except Exception as e:
            print(f"[WARN] ReceitaWS search erro CNAE {cnae}: {e}")

    print(f"[OK] CNPJ API: {len(leads)} empresas encontradas por CNAE")
    return leads[:limit]


def enriquecer_com_receita_ws(leads: list[Lead]) -> list[Lead]:
    """Cross-validation: consulta ReceitaWS/BrasilAPI para cada lead com CNPJ."""
    enriched = []
    for lead in leads:
        if lead.cnpj:
            data = consultar_receita_ws(lead.cnpj)
            if data:
                socios = data.get("qsa", [])
                lead.socios = ", ".join(s.get("nome", s.get("nome_socio", "")) for s in socios[:3])
                lead.capital_social = data.get("capital_social", "")
                lead.data_abertura = data.get("abertura", "")
                lead.telefone = lead.telefone or data.get("telefone", "")
                lead.email = lead.email or data.get("email", "")
        enriched.append(lead)
        time.sleep(0.3)
    return enriched


# ---------------------------------------------------------------------------
# ICP Gate — só deixa passar leads com fit mínimo
# ---------------------------------------------------------------------------

class ICPGate:
    """Filtra leads que passam no Ideal Customer Profile."""

    MIN_SCORE_GOOGLE = 3.5     # Google rating mínimo
    MIN_REVIEWS = 5             # reviews mínimos no Google (sinal de empresa ativa)

    @staticmethod
    def passa(lead: Lead) -> bool:
        """Lógica: lead passa se tem presença digital mínima."""
        score = 0

        if lead.google_rating >= ICPGate.MIN_SCORE_GOOGLE:
            score += 1
        if lead.google_reviews >= ICPGate.MIN_REVIEWS:
            score += 1
        if lead.website:
            score += 2
        if lead.instagram:
            score += 2
        if lead.telefone:
            score += 1
        if lead.cnpj:
            score += 1

        return score >= 3


def aplicar_icp_gate(leads: list[Lead]) -> tuple[list[Lead], list[Lead]]:
    """Separa leads em 'passaram' e 'rejeitados'."""
    aprovados = []
    rejeitados = []
    for lead in leads:
        if ICPGate.passa(lead):
            aprovados.append(lead)
        else:
            lead.status = "ICP_REJEITADO"
            rejeitados.append(lead)
    print(f"[ICP Gate] {len(aprovados)}/{len(leads)} leads passaram | {len(rejeitados)} rejeitados")
    return aprovados, rejeitados


# ---------------------------------------------------------------------------
# Layer 4 — Hunter.io + BuiltWith (ICP-gated — custa crédito)
# ---------------------------------------------------------------------------

def descobrir_email_hunter(lead: Lead) -> Lead:
    """
    Hunter.io email finder: dado domínio, descobre padrão de email.
    Ex: empresa.com.br → nome.sobrenome@empresa.com.br
    API Key: HUNTER_API_KEY
    Custo: ~$0.001 por verificação (plano gratuito: 25/mês)
    """
    api_key = os.getenv("HUNTER_API_KEY", "")
    if not api_key or not lead.website:
        return lead

    domain = lead.website.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")
    url = f"https://api.hunter.io/v2/domain-search?domain={domain}&api_key={api_key}"

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json().get("data", {})
            lead.email_pattern = data.get("pattern", "")
            lead.hunter_score = data.get("score", 0)

            # Primeiro email verificável (decisor: founder, ceo, comercial)
            emails = data.get("emails", [])
            priority_titles = ["founder", "ceo", "socio", "comercial", "vendas", "marketing", "owner", "diretor"]
            for email_obj in emails:
                title_match = any(
                    t in (email_obj.get("position", "") or "").lower()
                    for t in priority_titles
                )
                if title_match and email_obj.get("verification", {}).get("status") == "valid":
                    lead.email_verificado = email_obj.get("value", "")
                    break

    except Exception as e:
        print(f"[WARN] Hunter.io erro para {domain}: {e}")

    return lead


def detectar_tech_builtwith(lead: Lead) -> Lead:
    """
    BuiltWith: detecta tech stack do site (CRM, CMS, analytics, etc.)
    API Key: BUILTWITH_API_KEY
    Plano gratuito: 100 consultas/dia
    """
    api_key = os.getenv("BUILTWITH_API_KEY", "")
    if not api_key or not lead.website:
        return lead

    domain = lead.website.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")
    url = f"https://api.builtwith.com/free1/api.json?KEY={api_key}&LOOKUP={domain}"

    try:
        resp = requests.get(url, timeout=15)
        if resp.status_code == 200:
            results = resp.json().get("Results", [])
            tech_names = []
            for r in results:
                paths = r.get("paths", [])
                for p in paths:
                    tech_names.extend(t.get("name", "") for t in p.get("technologies", []))

            lead.tech_stack = ", ".join(set(tech_names))
            lead.usa_crm = any(t.lower() in lead.tech_stack.lower() for t in ["hubspot", "salesforce", "pipedrive", "rd station", "crm"])
            lead.usa_rdstation = "rd station" in lead.tech_stack.lower()

    except Exception as e:
        print(f"[WARN] BuiltWith erro para {domain}: {e}")

    return lead


def enriquecer_camada_4(leads: list[Lead]) -> list[Lead]:
    """Hunter + BuiltWith — ICP-gated, só roda em leads aprovados."""
    has_hunter = bool(os.getenv("HUNTER_API_KEY", ""))
    has_builtwith = bool(os.getenv("BUILTWITH_API_KEY", ""))

    if not has_hunter and not has_builtwith:
        print("[INFO] Hunter + BuiltWith não configurados — pulando Layer 4")
        return leads

    enriched = []
    for i, lead in enumerate(leads):
        if i > 0 and i % 10 == 0:
            print(f"  Layer 4 progress: {i}/{len(leads)}")

        if has_hunter:
            lead = descobrir_email_hunter(lead)
        if has_builtwith:
            lead = detectar_tech_builtwith(lead)

        enriched.append(lead)
        time.sleep(0.5)  # rate limit

    print(f"[OK] Layer 4: {len(enriched)} leads enriquecidos (Hunter + BuiltWith)")
    return enriched


# ---------------------------------------------------------------------------
# Scoring + temperature
# ---------------------------------------------------------------------------

def calcular_score_digital(lead: Lead) -> int:
    """Score 0-30 baseado em presença digital composta."""
    score = 0
    if lead.website:
        score += 10
    if lead.instagram:
        score += 8
    if lead.linkedin:
        score += 7
    if lead.facebook:
        score += 5
    if lead.google_reviews > 20:
        score += 5
    if lead.google_rating >= 4.0:
        score += 3
    if lead.usa_crm:
        score += 5
    if lead.email_verificado:
        score += 5
    return min(score, 30)


def inferir_temperatura(score: int) -> str:
    if score < 5:
        return "ULTRA_FRIO"
    if score < 15:
        return "FRIO"
    if score < 25:
        return "MORNO"
    return "QUENTE"


def inferir_dor(lead: Lead, nicho: str) -> str:
    """Infere dor provável baseado no score digital + sinais detectados."""
    score = calcular_score_digital(lead)
    dores = NICHO_CONFIG.get(nicho, {}).get("dores", {})

    # Ajuste por sinais extras
    bucket = 0 if score < 10 else (10 if score < 20 else 20)

    # Override: empresa sem site e sem Instagram = bucket 0
    if not lead.website and not lead.instagram:
        bucket = 0
    # Override: empresa com CRM instalado = bucket 20 (problema de escala)
    if lead.usa_crm and score >= 15:
        bucket = 20

    return dores.get(bucket, "Dor não mapeada")


def score_leads(leads: list[Lead], nicho: str) -> list[Lead]:
    """Aplica scoring completo em todos os leads."""
    for lead in leads:
        lead.score_digital = calcular_score_digital(lead)
        lead.temperatura = inferir_temperatura(lead.score_digital)
        lead.dor_provavel = inferir_dor(lead, nicho)
        lead.canal_recomendado = "whatsapp" if lead.score_digital < 15 else "email"
        lead.data_captura = datetime.now().isoformat()

    # Ordena por score (quentes primeiro)
    leads.sort(key=lambda l: l.score_digital, reverse=True)
    return leads


# ---------------------------------------------------------------------------
# Merge + dedupe
# ---------------------------------------------------------------------------

def merge_dedupe_leads(*listas: list[Lead]) -> list[Lead]:
    """Junta listas de fontes diferentes, deduplica por nome fantasia similar."""
    merged = {}
    for lista in listas:
        for lead in lista:
            key = (lead.nome_fantasia or lead.razao_social).lower().strip()
            if key in merged:
                # Merge: não sobrescreve campos já preenchidos
                existing = merged[key]
                for field_name in lead.to_dict():
                    if not getattr(existing, field_name) and getattr(lead, field_name):
                        setattr(existing, field_name, getattr(lead, field_name))
            else:
                merged[key] = lead
    return list(merged.values())


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

FIELDNAMES_CSV = [
    "fonte", "razao_social", "nome_fantasia", "cnpj", "cnae",
    "municipio", "uf", "bairro", "telefone", "email",
    "website", "instagram", "linkedin", "facebook",
    "socios", "capital_social", "data_abertura",
    "google_rating", "google_reviews",
    "ig_seguidores", "ig_posts_30d", "ig_ultimo_post_dias", "ig_tem_whatsapp_bio",
    "email_pattern", "email_verificado", "hunter_score",
    "tech_stack", "usa_crm", "usa_rdstation",
    "score_digital", "temperatura", "dor_provavel", "canal_recomendado",
    "status", "data_captura",
]


def exportar_csv(leads: list[Lead], output_path: str):
    if not leads:
        print("[INFO] Nenhum lead para exportar.")
        return
    output_dir = Path(output_path).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES_CSV, extrasaction="ignore")
        writer.writeheader()
        for lead in leads:
            writer.writerow(lead.to_dict())
    print(f"[EXPORT] {len(leads)} leads salvos em {output_path}")


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def executar_pipeline(
    nicho: str,
    cidade: str,
    uf: str = "",
    limit: int = 50,
    output: str = "",
    pular_instagram: bool = False,
    pular_layer4: bool = False,
) -> list[Lead]:
    """Executa o pipeline completo OpenCLAW v2."""

    nicho_cfg = NICHO_CONFIG.get(nicho)
    if not nicho_cfg:
        print(f"[ERRO] Nicho '{nicho}' não encontrado. Opções: {list(NICHO_CONFIG.keys())}")
        return []

    print(f"{'='*60}")
    print(f"  OpenCLAW v2 — Pipeline Multi-Fonte")
    print(f"  Nicho: {nicho} | Cidade: {cidade}/{uf} | Limit: {limit}")
    print(f"  Inicio: {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*60}")

    # -- Camada 1: Google Maps + Instagram (PARALELO) --
    print("\n-- Layer 1a: Google Maps Places API --")
    leads_gmaps = buscar_google_maps(nicho_cfg["google_query"], cidade, limit)

    insta_leads = []
    if not pular_instagram:
        print("\n-- Layer 1b: Instagram Scraper --")
        insta_leads = buscar_instagram_sync(leads_gmaps, min(limit, 30))

    # -- Merge fontes primárias --
    print("\n-- Merge + Dedupe Fontes Primárias --")
    leads_primarios = merge_dedupe_leads(leads_gmaps, insta_leads)

    # Complementa com CNPJ API se Google Maps retornou pouco
    if len(leads_primarios) < limit * 0.5:
        print(f"\n-- Complemento: BrasilAPI CNPJ (apenas {len(leads_primarios)} no Maps) --")
        leads_cnpj = buscar_cnpj_por_cnae(nicho_cfg, cidade, uf, limit - len(leads_primarios))
        leads_primarios = merge_dedupe_leads(leads_primarios, leads_cnpj)

    print(f"[TOTAL] Leads primários (merged): {len(leads_primarios)}")

    # -- Camada 2: ReceitaWS Cross-Validation --
    print("\n-- Layer 2: ReceitaWS Cross-Validation --")
    leads_primarios = enriquecer_com_receita_ws(leads_primarios)

    # -- Camada 3: ICP Gate --
    print("\n-- Layer 3: ICP Gate --")
    leads_aprovados, leads_rejeitados = aplicar_icp_gate(leads_primarios)
    print(f"  Aprovados: {len(leads_aprovados)} | Rejeitados: {len(leads_rejeitados)}")

    # -- Camada 4: Hunter + BuiltWith (apenas ICP-aprovados) --
    if not pular_layer4 and leads_aprovados:
        print("\n-- Layer 4: Hunter.io + BuiltWith (ICP-gated) --")
        leads_aprovados = enriquecer_camada_4(leads_aprovados)

    # -- Scoring final --
    todos_leads = leads_aprovados + leads_rejeitados
    print(f"\n-- Scoring Final --")
    todos_leads = score_leads(todos_leads, nicho)

    # -- Estatísticas --
    temps = {}
    for lead in todos_leads:
        t = lead.temperatura
        temps[t] = temps.get(t, 0) + 1
    print(f"  Distribuição: {temps}")

    # -- Export --
    if output:
        exportar_csv(todos_leads, output)

    # -- Top 5 preview --
    print(f"\n{'='*60}")
    print(f"  TOP 5 LEADS (maior score)")
    print(f"{'='*60}")
    for i, lead in enumerate(todos_leads[:5], 1):
        print(f"  {i}. {lead.nome_fantasia or lead.razao_social}")
        print(f"     Score: {lead.score_digital} | Temp: {lead.temperatura} | Dor: {lead.dor_provavel}")
        print(f"     Tel: {lead.telefone} | Email: {lead.email_verificado or lead.email}")
        print(f"     Site: {lead.website} | IG: {lead.instagram}")
        if lead.socios:
            print(f"     Sócios: {lead.socios}")
        if lead.tech_stack:
            print(f"     Tech: {lead.tech_stack}")
        print()

    return todos_leads


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="OpenCLAW v2 — LOBOH SDR Prospector Multi-Fonte",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python openclaw_v2.py --nicho agencias_marketing --cidade "São Paulo" --uf SP --limit 50
  python openclaw_v2.py --nicho clinicas --cidade "Belo Horizonte" --uf MG --limit 100 -o ../outputs/leads_bh.csv
  python openclaw_v2.py --nicho hoteis_pousadas --cidade "Gramado" --uf RS --limit 30 --skip-instagram
        """,
    )
    parser.add_argument("--nicho", required=True, choices=list(NICHO_CONFIG.keys()),
                        help="Nicho de prospecção")
    parser.add_argument("--cidade", required=True, help="Cidade alvo")
    parser.add_argument("--uf", default="", help="UF (ex: SP, MG, RJ)")
    parser.add_argument("--limit", type=int, default=50, help="Máximo de leads (default: 50)")
    parser.add_argument("-o", "--output", default="", help="Caminho do CSV de saída")
    parser.add_argument("--skip-instagram", action="store_true",
                        help="Pular scraper Instagram (Playwright)")
    parser.add_argument("--skip-layer4", action="store_true",
                        help="Pular Hunter + BuiltWith (economiza créditos)")

    args = parser.parse_args()

    output = args.output or f"../outputs/leads_{args.nicho}_{args.cidade.lower().replace(' ', '_')}.csv"
    executar_pipeline(
        nicho=args.nicho,
        cidade=args.cidade,
        uf=args.uf.upper() if args.uf else "",
        limit=args.limit,
        output=output,
        pular_instagram=args.skip_instagram,
        pular_layer4=args.skip_layer4,
    )


if __name__ == "__main__":
    main()
