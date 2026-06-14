import asyncio
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp_tools_resources_prompts_example.config import MCP_SERVER_URL

def _build_sse_url(base_url: str | None) -> str:
    if not base_url:
        return "http://localhost:8000/sse"
    cleaned = base_url.strip().strip('"').strip("'")
    if cleaned.endswith("/sse"):
        return cleaned
    return f"{cleaned.rstrip('/')}/sse"

class MCPClient:
     
    def __init__(self):
        self.session = None
        self._exit_stack = AsyncExitStack()
        self.server_url = _build_sse_url(MCP_SERVER_URL)

    async def connect(self):
        read_stream, write_stream = await self._exit_stack.enter_async_context(
            sse_client(self.server_url)
        )
        self.session = await self._exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )
        await self.session.initialize()
        print(f"Connected to MCP server at {self.server_url}")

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

    async def list_resources(self):
        if self.session is None:
            raise RuntimeError("Client is not connected. Call connect() first.")

        if not hasattr(self.session, "list_resources"):
            print("\nResource listing is not supported by this MCP client version.")
            return []

        resources_result = await self.session.list_resources()
        resources = getattr(resources_result, "resources", [])

        print("\nAvailable resources:")
        for resource in resources:
            uri = getattr(resource, "uri", "unknown://resource")
            name = getattr(resource, "name", "")
            print(f"- {uri} {f'({name})' if name else ''}".strip())
        return resources

    async def read_resource(self, uri: str):
        if self.session is None:
            raise RuntimeError("Client is not connected. Call connect() first.")

        if not hasattr(self.session, "read_resource"):
            raise RuntimeError("read_resource is not supported by this MCP client version.")

        print(f"\nReading resource '{uri}'")
        result = await self.session.read_resource(uri)
        print(f"Resource read result: {result}")
        return result

    async def list_prompts(self):
        if self.session is None:
            raise RuntimeError("Client is not connected. Call connect() first.")

        if not hasattr(self.session, "list_prompts"):
            print("\nPrompt listing is not supported by this MCP client version.")
            return []

        prompts_result = await self.session.list_prompts()
        prompts = getattr(prompts_result, "prompts", [])

        print("\nAvailable prompts:")
        for prompt in prompts:
            print(f"- {getattr(prompt, 'name', 'unnamed_prompt')}: {getattr(prompt, 'description', '')}")
        return prompts

    async def get_prompt(self, prompt_name: str, arguments: dict | None = None):
        if self.session is None:
            raise RuntimeError("Client is not connected. Call connect() first.")

        if arguments is None:
            arguments = {}

        if not hasattr(self.session, "get_prompt"):
            raise RuntimeError("get_prompt is not supported by this MCP client version.")

        print(f"\nRendering prompt '{prompt_name}' with args: {arguments}")
        result = await self.session.get_prompt(prompt_name, arguments)
        print(f"Prompt result: {result}")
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

    #2. Discover Resources and Prompts
    await client.list_resources()
    await client.list_prompts()

    #3. Call Tools
    summary_result = await client.call_tool("get_patient_summary", {"patient_id": "P-1001"})
    print(f"Patient summary: {summary_result}")

    device_result = await client.call_tool("get_device_data", {"patient_id": "P-1001", "hours": 24})
    print(f"Device data: {device_result}")

    await client.close()

# if __name__ == "__main__":
#     asyncio.run(main())