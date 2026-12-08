"""MCP server that looks up Brazilian companies (CNPJ) through BrasilAPI."""
from __future__ import annotations

import re

import httpx
from mcp.server.mcpserver import MCPServer

API = "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"
mcp = MCPServer("cnpj")


def normalize_cnpj(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) != 14:
        raise ValueError("CNPJ must have 14 digits")
    return digits


def is_valid_cnpj(raw: str) -> bool:
    """Check both CNPJ verification digits."""
    try:
        d = [int(c) for c in normalize_cnpj(raw)]
    except ValueError:
        return False
    if len(set(d)) == 1:
        return False

    def digit(nums: list[int], weights: list[int]) -> int:
        r = sum(n * w for n, w in zip(nums, weights)) % 11
        return 0 if r < 2 else 11 - r

    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6] + w1
    return d[12] == digit(d[:12], w1) and d[13] == digit(d[:13], w2)


def summarize(company: dict) -> dict:
    """Keep only the fields an analyst needs for a first look."""
    return {
        "cnpj": company.get("cnpj"),
        "name": company.get("razao_social"),
        "trade_name": company.get("nome_fantasia") or None,
        "status": company.get("descricao_situacao_cadastral"),
        "opened_on": company.get("data_inicio_atividade"),
        "main_activity": company.get("cnae_fiscal_descricao"),
        "city": company.get("municipio"),
        "state": company.get("uf"),
        "share_capital": company.get("capital_social"),
        "partners": [p.get("nome_socio") for p in company.get("qsa", [])][:10],
    }


@mcp.tool()
def validate_cnpj(cnpj: str) -> dict:
    """Validate a CNPJ's check digits locally (no network)."""
    return {"cnpj": re.sub(r"\D", "", cnpj), "valid": is_valid_cnpj(cnpj)}


@mcp.tool()
async def lookup_company(cnpj: str) -> dict:
    """Public registry data for a CNPJ: name, status, activity, city, partners."""
    if not is_valid_cnpj(cnpj):
        return {"error": "invalid CNPJ"}
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(API.format(cnpj=normalize_cnpj(cnpj)))
    if resp.status_code == 404:
        return {"error": "CNPJ not found"}
    resp.raise_for_status()
    return summarize(resp.json())


if __name__ == "__main__":
    mcp.run()
