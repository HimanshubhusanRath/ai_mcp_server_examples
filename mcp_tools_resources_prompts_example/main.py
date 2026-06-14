import asyncio
import sys
from pathlib import Path

# Support running `python main.py` from inside mcp_tools_resources_prompts_example/.
if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from mcp_tools_resources_prompts_example.agent_runtime import AgentRuntime


async def main():
    runtime = AgentRuntime()

    try:
        await runtime.initialize()

        query = "Give me a compliance summary for patient P-1001 and include latest device data."
        print(f"\nQuery: {query}")

        response = await runtime.process_query(query)
        print(f"\nResponse: {response}")

    finally:
        await runtime.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
