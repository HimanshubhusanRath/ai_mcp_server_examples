import asyncio
from agent_runtime import AgentRuntime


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
