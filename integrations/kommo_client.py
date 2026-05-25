#!/usr/bin/env python3
"""
Kommo CRM Client — WhatsApp Business API via Kommo
Suporta 2 modos de auth:
  1. Long-lived token (recomendado): cria integracao no Kommo → copia token
  2. OAuth 2.0 completo: client_id + client_secret + refresh_token

Uso:
  from integrations import KommoClient

  kommo = KommoClient()
  kommo.enviar_whatsapp("5511999999999", "Ola, tudo bem?")
  kommo.status()  # verifica conexao

Configurar .env:
  KOMMO_SUBDOMAIN=seu-subdominio       # ex: "loboh" se for loboh.kommo.com
  KOMMO_LONG_LIVED_TOKEN=seu-token     # token de longa duracao (recomendado)
  # OU para OAuth completo:
  KOMMO_CLIENT_ID=seu-client-id
  KOMMO_CLIENT_SECRET=seu-client-secret
  KOMMO_REDIRECT_URI=https://sua-app.com/callback
  KOMMO_REFRESH_TOKEN=token-de-refresh
"""

import os
import time
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / "config" / ".env")


class KommoClient:
    """Cliente Kommo CRM para envio de WhatsApp via API oficial."""

    BASE_URL_TEMPLATE = "https://{subdomain}.kommo.com"
    TOKEN_PATH = "/oauth2/access_token"
    CHATS_PATH = "/api/v4/chats"
    ACCOUNT_PATH = "/api/v4/account"

    def __init__(
        self,
        subdomain: str = "",
        long_lived_token: str = "",
        client_id: str = "",
        client_secret: str = "",
        redirect_uri: str = "",
        refresh_token: str = "",
        dry_run: bool = False,
    ):
        self.subdomain = subdomain or os.getenv("KOMMO_SUBDOMAIN", "")
        self.dry_run = dry_run

        # Modo 1: Long-lived token (mais simples)
        self.long_lived_token = long_lived_token or os.getenv("KOMMO_LONG_LIVED_TOKEN", "")

        # Modo 2: OAuth completo (fallback)
        self.client_id = client_id or os.getenv("KOMMO_CLIENT_ID", "")
        self.client_secret = client_secret or os.getenv("KOMMO_CLIENT_SECRET", "")
        self.redirect_uri = redirect_uri or os.getenv("KOMMO_REDIRECT_URI", "")
        self.refresh_token = refresh_token or os.getenv("KOMMO_REFRESH_TOKEN", "")

        # Estado interno
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._account_id: Optional[str] = None

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------

    @property
    def base_url(self) -> str:
        if not self.subdomain:
            raise ValueError("KOMMO_SUBDOMAIN nao configurado no .env")
        return self.BASE_URL_TEMPLATE.format(subdomain=self.subdomain)

    @property
    def access_token(self) -> str:
        """Retorna token valido, renovando se necessario."""
        if self.long_lived_token:
            return self.long_lived_token

        if self._access_token and time.time() < self._token_expires_at - 60:
            return self._access_token

        if self.refresh_token:
            self._renovar_token()
            if self._access_token:
                return self._access_token

        raise RuntimeError(
            "Kommo nao autenticado. Configure KOMMO_LONG_LIVED_TOKEN "
            "ou KOMMO_CLIENT_ID + KOMMO_CLIENT_SECRET + KOMMO_REFRESH_TOKEN no .env"
        )

    def _renovar_token(self):
        """OAuth 2.0 — renova access_token via refresh_token."""
        try:
            resp = requests.post(
                f"{self.base_url}{self.TOKEN_PATH}",
                json={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                    "redirect_uri": self.redirect_uri,
                },
                timeout=15,
            )
            if resp.status_code == 200:
                data = resp.json()
                self._access_token = data.get("access_token")
                expires_in = data.get("expires_in", 86400)
                self._token_expires_at = time.time() + expires_in
                if "refresh_token" in data:
                    self.refresh_token = data["refresh_token"]
            else:
                raise RuntimeError(f"Falha ao renovar token Kommo: {resp.status_code} {resp.text[:200]}")
        except requests.RequestException as e:
            raise RuntimeError(f"Erro de rede ao renovar token Kommo: {e}")

    # ------------------------------------------------------------------
    # Status / Health
    # ------------------------------------------------------------------

    def status(self) -> dict:
        """Verifica conexao com Kommo e retorna info da conta."""
        if not self.subdomain:
            return {"ok": False, "erro": "KOMMO_SUBDOMAIN nao configurado"}
        if not self.long_lived_token and not self.refresh_token and not self.client_id:
            return {"ok": False, "erro": "Nenhum token/config Kommo encontrado no .env"}

        try:
            token = self.access_token
            resp = requests.get(
                f"{self.base_url}{self.ACCOUNT_PATH}",
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "ok": True,
                    "conta": data.get("name", "?"),
                    "subdomain": data.get("subdomain", self.subdomain),
                    "id": data.get("id"),
                }
            return {"ok": False, "erro": f"HTTP {resp.status_code}", "detalhe": resp.text[:200]}
        except Exception as e:
            return {"ok": False, "erro": str(e)}

    # ------------------------------------------------------------------
    # WhatsApp — envio de mensagem
    # ------------------------------------------------------------------

    def enviar_whatsapp(self, telefone: str, mensagem: str) -> bool:
        """
        Envia mensagem WhatsApp via Kommo Chats API.

        Args:
            telefone: Numero com DDD e DDI (ex: 5511999999999)
            mensagem: Texto da mensagem

        Returns:
            True se enviado com sucesso (ou dry-run), False se erro
        """
        telefone = "".join(c for c in str(telefone) if c.isdigit())
        if not telefone or len(telefone) < 10:
            print(f"  [KOMMO] Telefone invalido: {telefone}")
            return False

        if self.dry_run:
            print(f"  [KOMMO DRY-RUN] NAO enviado para {telefone}")
            print(f"  [KOMMO DRY-RUN] Msg ({len(mensagem)} chars): {mensagem[:100]}...")
            return True

        try:
            token = self.access_token
            payload = {
                "phone": telefone,
                "message": mensagem,
            }
            resp = requests.post(
                f"{self.base_url}{self.CHATS_PATH}",
                json=payload,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=30,
            )
            if resp.status_code in (200, 201, 202, 204):
                return True
            else:
                print(f"  [KOMMO ERRO] HTTP {resp.status_code}: {resp.text[:200]}")
                return False
        except Exception as e:
            print(f"  [KOMMO ERRO] {e}")
            return False

    def enviar_whatsapp_template(self, telefone: str, template_name: str, params: list[str]) -> bool:
        """
        Envia template WhatsApp (aprovado previamente no Meta).
        Usado para primeira mensagem — Meta exige template na primeira interacao.

        Args:
            telefone: Numero completo
            template_name: Nome do template aprovado no Meta
            params: Parametros do template (variaveis)
        """
        telefone = "".join(c for c in str(telefone) if c.isdigit())
        if not telefone:
            return False

        if self.dry_run:
            print(f"  [KOMMO DRY-RUN] Template '{template_name}' NAO enviado para {telefone}")
            return True

        try:
            token = self.access_token
            payload = {
                "phone": telefone,
                "template": template_name,
                "parameters": params,
            }
            resp = requests.post(
                f"{self.base_url}{self.CHATS_PATH}",
                json=payload,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                timeout=30,
            )
            return resp.status_code in (200, 201, 202, 204)
        except Exception as e:
            print(f"  [KOMMO ERRO] Template: {e}")
            return False


# ------------------------------------------------------------------
# Helpers modulo-level (conveniencia)
# ------------------------------------------------------------------

_kommo_instance: Optional[KommoClient] = None


def _get_kommo(dry_run: bool = False) -> Optional[KommoClient]:
    global _kommo_instance
    if _kommo_instance is None:
        _kommo_instance = KommoClient(dry_run=dry_run)
    else:
        _kommo_instance.dry_run = dry_run
    return _kommo_instance


def kommo_enviar_whatsapp(telefone: str, mensagem: str, dry_run: bool = False) -> bool:
    """Conviencia: envia WhatsApp via Kommo."""
    try:
        kommo = _get_kommo(dry_run)
        return kommo.enviar_whatsapp(telefone, mensagem)
    except RuntimeError as e:
        print(f"  [KOMMO] Nao configurado: {e}")
        return False


def kommo_status() -> dict:
    """Conveniencia: verifica status Kommo."""
    try:
        kommo = _get_kommo()
        return kommo.status()
    except Exception as e:
        return {"ok": False, "erro": str(e)}
