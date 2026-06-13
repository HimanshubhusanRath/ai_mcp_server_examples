import asyncio
import json

from simple_mcp_server.openai_adapter import OpenAIAdapter
from simple_mcp_server.mcp_client import MCPClient


class AgentRuntime:

    def __init__(self):

        self.mcp_client = MCPClient()

        self.llm_adapter = OpenAIAdapter()

    async def initialize(self):

        print("Initializing runtime...")
        await self.mcp_client.connect()
        self.mcp_tools = await self.mcp_client.list_tools()
        self.llm_tools = self.llm_adapter.convert_tools(self.mcp_tools)

    async def process_query(self, query):

        messages = [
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