"""Usage:
    python -m hub.cli tools                 # list every tool from every server
    python -m hub.cli ask "question"        # run the agent
"""
from __future__ import annotations

import asyncio
import sys

from dotenv import load_dotenv

from hub.agent import Agent
from hub.client import MCPHub, load_config


async def main(argv: list[str]) -> None:
    load_dotenv()
    if not argv or argv[0] not in {"tools", "ask"}:
        print(__doc__)
        return
    async with MCPHub(load_config()) as hub:
        if argv[0] == "tools":
            for ref in hub.registry.tools.values():
                print(f"{ref.qualified:38} {ref.description.splitlines()[0]}")
            return
        agent = Agent(hub.registry.schemas(), hub)
        answer, trace = await agent.run(" ".join(argv[1:]))
        for step in trace.steps:
            print(f"  -> {step['tool']}({step['args']}) {'ok' if step['ok'] else 'ERROR'}")
        print("\n" + answer)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
