"""MCP server with Brazilian macro data from the Central Bank (BCB SGS open API)."""
from __future__ import annotations

from datetime import date

import httpx
from mcp.server.mcpserver import MCPServer

SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados/ultimos/{n}?formato=json"

# SGS series codes
SERIES = {
    "selic": 432,      # Selic target rate, % per year
    "ipca": 433,       # IPCA monthly variation, %
    "usd_brl": 1,      # USD/BRL selling rate
    "cdi": 4389,       # CDI annualized, % per year
}

mcp = MCPServer("finance-br")


def parse_sgs(payload: list[dict]) -> list[dict]:
    """Turn SGS rows ({'data': 'dd/mm/yyyy', 'valor': '10,50'}) into typed points."""
    points = []
    for row in payload:
        d, m, y = (int(x) for x in row["data"].split("/"))
        points.append({"date": date(y, m, d).isoformat(), "value": float(str(row["valor"]).replace(",", "."))})
    return points


def accumulate_monthly(rates_pct: list[float]) -> float:
    """Compound a list of monthly % variations into one % figure."""
    acc = 1.0
    for r in rates_pct:
        acc *= 1 + r / 100
    return round((acc - 1) * 100, 4)


async def fetch_series(name: str, n: int) -> list[dict]:
    if name not in SERIES:
        raise ValueError(f"unknown series '{name}', options: {sorted(SERIES)}")
    url = SGS_URL.format(code=SERIES[name], n=max(1, min(n, 120)))
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return parse_sgs(resp.json())


@mcp.tool()
async def latest_indicator(name: str, last_n: int = 1) -> list[dict]:
    """Latest values of a Brazilian indicator. name: selic | ipca | usd_brl | cdi."""
    return await fetch_series(name, last_n)


@mcp.tool()
async def ipca_accumulated(months: int = 12) -> dict:
    """IPCA inflation compounded over the last N months (default 12)."""
    points = await fetch_series("ipca", months)
    return {
        "months": len(points),
        "from": points[0]["date"],
        "to": points[-1]["date"],
        "accumulated_pct": accumulate_monthly([p["value"] for p in points]),
    }


@mcp.tool()
async def real_interest_rate() -> dict:
    """Ex-post real interest rate: Selic deflated by 12-month IPCA (Fisher equation)."""
    selic = (await fetch_series("selic", 1))[-1]["value"]
    ipca = (await ipca_accumulated(12))["accumulated_pct"]
    real = ((1 + selic / 100) / (1 + ipca / 100) - 1) * 100
    return {"selic_pct": selic, "ipca_12m_pct": ipca, "real_rate_pct": round(real, 2)}


if __name__ == "__main__":
    mcp.run()
