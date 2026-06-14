import json
from openai import OpenAI

from mcp_tools_resources_prompts_example.base_llm_adapter import BaseLLMAdapter
from mcp_tools_resources_prompts_example.config import OPENAI_API_KEY, MODEL_NAME
from mcp_tools_resources_prompts_example.llm_dtos import LLMResponse, ToolCall


class OpenAIAdapter(BaseLLMAdapter):

    def __init__(self):
        self.client = OpenAI(api_key=OPENAI_API_KEY)

    def convert_tools(self, mcp_tools):
        tools = []
        for tool in mcp_tools:
            tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.inputSchema if hasattr(tool, "inputSchema") else {"type": "object", "properties": {}}
                }
            })
        return tools

    def invoke(self, messages, tools):
        kwargs = {"model": MODEL_NAME, "messages": messages}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = self.client.chat.completions.create(**kwargs)
        message = response.choices[0].message

        tool_calls = []
        if message.tool_calls:
            for tc in message.tool_calls:
                tool_calls.append(ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=json.loads(tc.function.arguments)
                ))

        return LLMResponse(
            text=message.content or "",
            tool_calls=tool_calls
        )
