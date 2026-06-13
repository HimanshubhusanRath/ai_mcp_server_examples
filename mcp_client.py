import asyncio
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.sse import sse_client

MCP_SERVER_URL = "http://localhost:8000/sse"

class MCPClient:
     
    def __init__(self):
        self.session = None
        self._exit_stack = AsyncExitStack()

    async def connect(self):
        read_stream, write_stream = await self._exit_stack.enter_async_context(
            sse_client(MCP_SERVER_URL)
        )
        self.session = await self._exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await self.session.initialize()
        print("Connected to MCP server")

    async def list_tools(self):
        if self.session is None:
            raise RuntimeError("Client is not connected. Call connect() first.")

        tools_result = await self.session.list_tools()
        print("\nAvailable tools:")
        for t in tools_result.tools:
            print(f"- {t.name}: {t.description}")
        return tools_result.tools
    
    async def call_tool(self, tool_name:str, tool_args:dict = None):
        if self.session is None:
            raise RuntimeError("Client is not connected. Call connect() first.")

        if tool_args is None:
            tool_args = {}

        print(f"\nCalling tool '{tool_name}' with args: {tool_args}")
        result = await self.session.call_tool(tool_name, tool_args)
        print(f"Result: {result}")
        return result
    

    async def close(self):
        await self._exit_stack.aclose()
        self.session = None
        print("Connection closed")

# Example usage
async def main():
    client = MCPClient()
    await client.connect()

    #1. Discover Tools
    await client.list_tools()

    #2. Call Tools
    time_result = await client.call_tool("get_current_datetime")
    print(f"Current Date & Time: {time_result}")

    weather_result = await client.call_tool("get_weather", {"city": "Mumbai"})
    print(f"Weather in New York: {weather_result}")

    await client.close()

# if __name__ == "__main__":
#     asyncio.run(main())