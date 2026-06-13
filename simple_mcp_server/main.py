import asyncio
import sys
from pathlib import Path

# Support running `python main.py` from inside simple_mcp_server/.
if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from simple_mcp_server.agent_runtime import AgentRuntime


async def main():
    runtime = AgentRuntime()

    try:
        await runtime.initialize()

        query = "What's the weather in Mumbai?"
        print(f"\nQuery: {query}")

        response = await runtime.process_query(query)
        print(f"\nResponse: {response}")

    finally:
        await runtime.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
