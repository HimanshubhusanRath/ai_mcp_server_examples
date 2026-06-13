# MCP Server – Architecture & Flow

## Overview

This project demonstrates how to build an **AI Agent** that uses the **Model Context Protocol (MCP)** to discover and invoke tools, with an **LLM** (OpenAI) acting as the reasoning engine.

> **MCP (Model Context Protocol)** is an open standard that lets AI agents discover and call external tools over a well-defined protocol — similar to how REST APIs expose endpoints, but designed for LLM tool-use.

---

## Project Structure

| File | Role |
|---|---|
| `main.py` | Entry point — bootstraps and runs the agent |
| `agent_runtime.py` | Orchestrator — drives the LLM ↔ MCP tool loop |
| `openai_adapter.py` | LLM adapter — wraps OpenAI API calls |
| `base_llm_adapter.py` | Abstract base — defines the adapter contract |
| `mcp_client.py` | MCP client — connects to MCP server, discovers & calls tools |
| `mcp_server.py` | MCP server — exposes tools (`get_weather`, `get_current_datetime`) |
| `llm_dtos.py` | Data classes — `ToolCall`, `LLMResponse` |
| `config.py` | Config — loads env vars (`OPENAI_API_KEY`, `MODEL_NAME`, etc.) |

---

## High-Level Architecture

```mermaid
graph TD
    A[main.py] --> B[AgentRuntime]
    B --> C[OpenAIAdapter]
    B --> D[MCPClient]
    C -->|Chat Completions API| E[OpenAI GPT-4o-mini]
    D -->|SSE over HTTP| F[MCP Server - FastMCP]
    F --> G[get_weather]
    F --> H[get_current_datetime]
    F --> I[health_check]
    G -->|HTTP| J[Open-Meteo API]
```

---

## Component Details

### 1. `main.py` — Entry Point
Bootstraps the agent, fires a query, and shuts down cleanly.

```
1. Create AgentRuntime
2. await runtime.initialize()
3. await runtime.process_query("What's the weather in Mumbai?")
4. await runtime.shutdown()
```

---

### 2. `AgentRuntime` — Orchestrator

The core loop that coordinates the LLM and MCP tools. It is **provider-agnostic** — it talks to any LLM through the `BaseLLMAdapter` interface.

**Responsibilities:**
- Connect to MCP server and fetch available tools
- Send user query to LLM
- If LLM requests a tool → call it via MCP → feed result back to LLM
- Repeat until LLM produces a final text response

---

### 3. `BaseLLMAdapter` — Adapter Contract

Abstract base class that enforces a standard interface for all LLM providers:

```python
def convert_tools(self, mcp_tools)   # Convert MCP tools → LLM-specific format
def invoke(self, messages, tools)    # Call the LLM, return LLMResponse
```

Any provider (OpenAI, Gemini, Anthropic) implements this interface, keeping `AgentRuntime` decoupled from provider-specific details.

---

### 4. `OpenAIAdapter` — LLM Adapter

Implements `BaseLLMAdapter` for OpenAI:
- Converts MCP tool schemas → OpenAI function-calling format (`type: "function"`)
- Calls `chat.completions.create()` with messages + tools
- Parses OpenAI response into a provider-agnostic `LLMResponse`

---

### 5. `MCPClient` — MCP Client

Connects to the MCP Server over **SSE (Server-Sent Events)** — a persistent HTTP stream:
- `connect()` → opens SSE connection to `http://localhost:8000/sse`
- `list_tools()` → discovers available tools and their schemas
- `call_tool(name, args)` → invokes a tool and returns the result

---

### 6. `MCP Server` (`mcp_server.py`) — Tool Host

Built with **FastMCP**. Exposes tools that the agent can call:

| Tool | Description | External Call |
|---|---|---|
| `get_current_datetime` | Returns current date, time, timezone | None |
| `get_weather(city)` | Fetches live weather for a city | Open-Meteo API (geocoding + forecast) |
| `health_check` | Returns server status | None |

Runs as an **HTTP SSE server** on port `8000`.

---

## End-to-End Request Flow

```mermaid
sequenceDiagram
    participant User
    participant main.py
    participant AgentRuntime
    participant OpenAIAdapter
    participant OpenAI
    participant MCPClient
    participant MCPServer

    User->>main.py: Run script
    main.py->>AgentRuntime: initialize()
    AgentRuntime->>MCPClient: connect()
    MCPClient->>MCPServer: SSE Handshake (HTTP)
    MCPServer-->>MCPClient: Connection established

    AgentRuntime->>MCPClient: list_tools()
    MCPClient->>MCPServer: MCP list_tools request
    MCPServer-->>MCPClient: [get_weather, get_current_datetime, health_check]
    AgentRuntime->>OpenAIAdapter: convert_tools(mcp_tools)

    main.py->>AgentRuntime: process_query("What's the weather in Mumbai?")
    AgentRuntime->>OpenAIAdapter: invoke(messages, tools)
    OpenAIAdapter->>OpenAI: chat.completions.create(messages, tools)
    OpenAI-->>OpenAIAdapter: tool_call: get_weather(city="Mumbai")
    OpenAIAdapter-->>AgentRuntime: LLMResponse(tool_calls=[...])

    AgentRuntime->>MCPClient: call_tool("get_weather", {city:"Mumbai"})
    MCPClient->>MCPServer: MCP call_tool request
    MCPServer->>MCPServer: HTTP GET Open-Meteo geocoding API
    MCPServer->>MCPServer: HTTP GET Open-Meteo forecast API
    MCPServer-->>MCPClient: {temperature: 32°C, windspeed: ...}
    MCPClient-->>AgentRuntime: tool result

    AgentRuntime->>OpenAIAdapter: invoke(messages + tool result, tools)
    OpenAIAdapter->>OpenAI: chat.completions.create(full history)
    OpenAI-->>OpenAIAdapter: "The weather in Mumbai is 32°C..."
    OpenAIAdapter-->>AgentRuntime: LLMResponse(text="...")
    AgentRuntime-->>main.py: "The weather in Mumbai is 32°C..."
    main.py-->>User: Print response
```

---

## Tool Loop (Agent ReAct Pattern)

The agent follows a **Reason → Act → Observe** loop:

```mermaid
flowchart TD
    A[User Query] --> B[LLM Invoke]
    B --> C{Tool calls?}
    C -- No --> D[Return final text response]
    C -- Yes --> E[Append assistant tool-call message]
    E --> F[Call each tool via MCPClient]
    F --> G[Append tool results to message history]
    G --> B
```

> The full message history is sent to OpenAI on every iteration — OpenAI is stateless, so the conversation context must be maintained client-side.

---

## Message History Structure

OpenAI requires a specific message format to track the tool-use conversation:

```
messages[0]  role: "user"       → original query
messages[1]  role: "assistant"  → tool_calls: [get_weather(Mumbai)]   ← OpenAI's decision
messages[2]  role: "tool"       → tool_call_id: xyz, result: {temp:32°C}
messages[3]  role: "assistant"  → "The weather in Mumbai is 32°C..."  ← final answer
```

---

## Transport: SSE (Server-Sent Events)

MCP uses **SSE** as its transport layer in this setup:
- A **persistent HTTP connection** from client → server
- Server can **push messages** back without the client polling
- Enables real-time, bidirectional-style communication over plain HTTP

```
MCPClient  ──── HTTP SSE connection ────►  MCPServer
           ◄─── tool schemas / results ───
```

---

## Running the Project

```bash
# 1. Install dependencies
pip install openai mcp httpx python-dotenv fastmcp

# 2. Set environment variables in .env
OPENAI_API_KEY=sk-...
MODEL_NAME=gpt-4o-mini
MCP_SERVER_URL=http://127.0.0.1:8000

# 3. Start MCP Server (Terminal 1)
python mcp_server.py

# 4. Run the Agent (Terminal 2)
python main.py
```
