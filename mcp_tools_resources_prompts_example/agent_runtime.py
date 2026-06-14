import asyncio
import json

from mcp_tools_resources_prompts_example.openai_adapter import OpenAIAdapter
from mcp_tools_resources_prompts_example.mcp_client import MCPClient


class AgentRuntime:

    def __init__(self):

        self.mcp_client = MCPClient()

        self.llm_adapter = OpenAIAdapter()

    async def initialize(self):

        print("Initializing runtime...")
        await self.mcp_client.connect()
        self.mcp_tools = await self.mcp_client.list_tools()

        # Discover optional MCP components so we can conditionally use them later.
        self.mcp_resources = await self.mcp_client.list_resources()
        self.mcp_prompts = await self.mcp_client.list_prompts()
        self.llm_tools = self.llm_adapter.convert_tools(self.mcp_tools)

    async def _read_resource_safely(self, uri: str):
        # Resource APIs are not always available in older MCP client SDK versions.
        try:
            return await self.mcp_client.read_resource(uri)
        except Exception as exc:
            print(f"Skipping resource '{uri}' due to read failure: {exc}")
            return None

    @staticmethod
    def _resource_to_text(resource_result) -> str:
        if resource_result is None:
            return ""

        # Keep this conversion tolerant to SDK response shape differences.
        contents = getattr(resource_result, "contents", None)
        if contents:
            parts = []
            for item in contents:
                text = getattr(item, "text", None)
                if text is not None:
                    parts.append(str(text))
                    continue

                content = getattr(item, "content", None)
                if content is not None:
                    parts.append(str(content))
                    continue

                parts.append(str(item))
            return "\n".join(parts)

        if isinstance(resource_result, str):
            return resource_result

        return str(resource_result)

    async def process_query(self, query):

        # Read known healthcare resources and prepend them as system context.
        profile_resource = await self._read_resource_safely("patient://profile")
        therapy_resource = await self._read_resource_safely("patient://therapy")

        profile_text = self._resource_to_text(profile_resource)
        therapy_text = self._resource_to_text(therapy_resource)

        messages = [
            {
                "role": "system",
                "content": (
                    "Use MCP healthcare resources when available. "
                    f"patient://profile => {profile_text or 'not available'}"
                )
            },
            {
                "role": "system",
                "content": (
                    "Use MCP therapy context when available. "
                    f"patient://therapy => {therapy_text or 'not available'}"
                )
            },
            {
                "role": "user",
                "content": query
            }
        ]

        response = self.llm_adapter.invoke(
            messages,
            self.llm_tools
        )

        #
        # Tool Loop
        #
        while response.tool_calls:

            # Append assistant message with tool call requests (required by OpenAI)
            messages.append({
                "role": "assistant",
                "content": response.text or None,
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.name,
                            "arguments": json.dumps(tc.arguments)
                        }
                    }
                    for tc in response.tool_calls
                ]
            })

            for tool_call in response.tool_calls:

                tool_result = await self.mcp_client.call_tool(
                    tool_call.name,
                    tool_call.arguments
                )

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": str(tool_result)
                })

            response = self.llm_adapter.invoke(
                messages,
                self.llm_tools
            )

        return response.text

    async def shutdown(self):

        await self.mcp_client.close()