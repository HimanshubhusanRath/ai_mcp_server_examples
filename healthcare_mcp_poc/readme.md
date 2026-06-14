# MCP Healthcare Platform POC

This module reuses the existing sample runtime/client/adapter pattern and adapts it for a healthcare context.

## Architecture

```text
                 Gemini/OpenAI

                        |
                 Agent Runtime

                        |
                   MCP Client

       --------------------------------

       Patient MCP Server

       Tools:
         get_patient_summary()
         get_device_data()

       Resources:
         patient://profile
         patient://therapy

       Prompts:
         compliance_summary()

                        |

                 PostgreSQL
```

## Resources vs Tools: Mental Model

**One-line rule:**
- **Resource**: Tells the model what exists (read-only baseline context).
- **Tool**: Lets the model do something now (callable, parameterized action).

### Mental Model Analogy

Think of a hospital visit:
- **Resource** = patient file already on the desk (available from the start).
- **Tool** = order a fresh lab test (execute on demand).

### In Your Healthcare Flow

1. **Resource** (`patient://profile`, `patient://therapy`):
   - Read once at startup.
   - Provides stable baseline: demographics, therapy plan, latest telemetry.
   - Injected into LLM context automatically.
   - No LLM decision needed; it's always available.

2. **Tool** (`get_patient_summary`, `get_device_data`):
   - Called only when LLM requests it.
   - Parameterized: takes `patient_id`, `hours`, etc.
   - Used for targeted, fresh, or computed data.
   - Requires LLM to decide it's needed.

### When to Use Which

| Need | Type | Example |
|------|------|---------|
| Stable baseline context | Resource | Patient demographics, therapy plan |
| Parameterized retrieval | Tool | Device data for last 24 hours |
| Computed result | Tool | Adherence ratio calculation |
| Always needed up front | Resource | Patient identity, conditions |
| **Baseline + on-demand drill-down** | **Resource + Tool** | **Compliance summary: start with profile/therapy resources, then call get_device_data tool for fresh metrics** |

---

## Real-Time Query Flow

User query: `"Give me a compliance summary for patient P-1001."`

### Step-by-step execution:

1. **Resource Discovery & Read** (startup + each query):
   - Runtime calls `list_resources()` → discovers `patient://profile`, `patient://therapy`.
   - Runtime calls `read_resource("patient://profile")` → gets full patient JSON.
   - Runtime calls `read_resource("patient://therapy")` → gets therapy + latest device data JSON.

2. **Context Injection**:
   - Runtime builds system messages with both resource payloads.
   - Ensures LLM sees complete patient context before reasoning.

3. **LLM Reasoning**:
   - LLM receives: system context (resources) + user query.
   - LLM analyzes: "I have baseline profile and therapy, but I should fetch fresh adherence metrics."
   - LLM emits: `tool_call("get_device_data", {"patient_id": "P-1001", "hours": 24})`.

4. **Tool Execution** (tool loop):
   - Runtime intercepts tool call.
   - Runtime calls `call_tool("get_device_data", {"patient_id": "P-1001", "hours": 24})`.
   - MCP Server executes function, returns JSON result.
   - Runtime appends result to message history as tool response.

5. **LLM Finalization**:
   - LLM receives fresh tool result + all prior context.
   - LLM synthesizes final compliance summary.
   - No more tool calls needed; returns text response.

6. **Response to User**:
   - Runtime returns final text to main.

### Why Both Exist

- **Resource alone** → Good context, but no on-demand computation. LLM can't drill deeper.
- **Tool alone** → LLM must ask for everything repeatedly, even stable facts.
- **Both together** → Resources for grounding, tools for precision. Fewer tool calls, better answers.

---

## Project Files

| File | Purpose |
|---|---|
| main.py | Entry point for the healthcare agent run |
| agent_runtime.py | Tool-calling loop between LLM and MCP; reads resources and injects context |
| mcp_client.py | MCP SSE client (tools/resources/prompts support) |
| mcp_server.py | Patient server with tools, resources, prompts |
| openai_adapter.py | OpenAI function-calling adapter |
| config.py | Shared environment variables |

## Implemented MCP Capabilities

### Tools
- get_patient_summary(patient_id): Demographic + therapy profile summary.
- get_device_data(patient_id, hours): Latest telemetry and adherence ratio.
- health_check(): Service and integration status.

### Resources
- patient://profile: Default patient profile content.
- patient://therapy: Therapy plan + latest telemetry snapshot.

### Prompts
- compliance_summary(patient_id): Reusable prompt template for adherence and risk narrative.

## PostgreSQL Integration

The server supports optional PostgreSQL lookups using POSTGRES_DSN.
- If POSTGRES_DSN and psycopg are available, the server attempts DB reads.
- Otherwise, it falls back to demo in-memory datasets.

Expected tables for live mode:
- patient_profiles
- patient_device_latest

## Run

1. Install dependencies from workspace root:

```bash
pip install -r requirements.txt
```

2. Configure .env at workspace root:

```env
OPENAI_API_KEY=your_key
MODEL_NAME=gpt-4o-mini
MCP_SERVER_URL=http://127.0.0.1:8000
DEFAULT_PATIENT_ID=P-1001
# Optional for live DB mode:
# POSTGRES_DSN=postgresql://user:password@host:5432/dbname
```

3. Start the healthcare MCP server:

```bash
python -m healthcare_mcp_poc.mcp_server
```

4. Run the agent runtime:

```bash
python -m healthcare_mcp_poc.main
```
