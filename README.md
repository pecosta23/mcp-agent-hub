# MCP Agent Hub

![ci](https://github.com/pecosta23/mcp-agent-hub/actions/workflows/ci.yml/badge.svg)

One conversational agent, many tools. The hub starts several **Model Context Protocol (MCP)** servers, merges their tools into a single namespaced catalog and lets **Claude** plan and call them in a loop.

It is the open-source, public-data version of the pattern I use at work: an enterprise assistant wired to 20+ MCP servers.

```
                ┌──────────────── hub ────────────────┐
 user ──► CLI ──► Agent (Claude tool-use loop)         │
                │        │  finance__real_interest_rate│
                │        ▼                             │
                │   Registry  ◄── list_tools ──┐       │
                │   (server__tool namespace)   │       │
                └──────┬────────────┬──────────┼───────┘
                  stdio│       stdio│     stdio│
             ┌─────────▼──┐ ┌───────▼────┐ ┌───▼────────┐
             │ finance-br │ │    cnpj    │ │   notes    │
             │ BCB SGS API│ │ BrasilAPI  │ │SQLite FTS5 │
             └────────────┘ └────────────┘ └────────────┘
```

## Servers

| Server | Tools | Source |
|---|---|---|
| `finance` | `latest_indicator` (selic, ipca, usd_brl, cdi), `ipca_accumulated`, `real_interest_rate` | Banco Central (SGS open data) |
| `cnpj` | `validate_cnpj` (check digits, offline), `lookup_company` | BrasilAPI (Receita Federal registry) |
| `notes` | `add_note`, `search_notes`, `recent_notes` | local SQLite with FTS5 full-text search |

Adding a server is one line in `servers.json`: any MCP server works, including ones written in other languages.

## Design choices

- **Namespacing:** tools are exposed as `server__tool`, so two servers can ship a `search` tool without colliding. An allow-list (`Registry.allowed`) limits which tools a given agent can see.
- **Failures go to the model, not to the user:** a tool that raises becomes a `tool_result` with `is_error=true`, so Claude can retry or explain instead of crashing the run.
- **Bounded loop:** `max_turns` caps the number of tool turns, and every call is recorded in a `Trace` for auditing.
- **Clean shutdown:** an `AsyncExitStack` owns every server process, and nothing is left running if one server fails to start.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # ANTHROPIC_API_KEY

python -m hub.cli tools
python -m hub.cli ask "Qual a taxa de juros real hoje? E quem são os sócios do CNPJ 00.000.000/0001-91?"
```

## Tests

```bash
pytest -q
```

- unit tests for parsing, CNPJ check digits and FTS search
- the agent loop driven by a scripted fake model (no API key, no tokens spent)
- an **integration test** that starts a real MCP server over stdio and talks the protocol to it

## Stack

Python 3.12 · MCP Python SDK 2.x · Anthropic SDK · httpx · SQLite FTS5 · pytest · GitHub Actions
