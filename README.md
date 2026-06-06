# UC05 — Agentic Chain Ladder Actuarial Reserving System

An automated actuarial reserving workflow that uses a **multi-server MCP agentic loop** to:
1. Generate sample cumulative claims triangles for Motor and Property lines of business
2. Run the **Chain Ladder** reserving method via the official `mcp-chainladder` package
3. Export a formatted Excel summary (`claims_summary.xlsx`)
4. Generate an interactive **Prefab UI dashboard** (`dashboard_app.py`)

---

## Architecture

```
agent.py  (Orchestrator — LLM Gateway V2)
    │
    ├── MCP Server 1: mcp_server.py  (Custom — Excel I/O + Dashboard)
    │       ├── generate_sample_claims_excel
    │       ├── read_claims_excel
    │       ├── write_summary_excel
    │       └── generate_prefab_dashboard
    │
    └── MCP Server 2: mcp-chainladder  (Official PyPI package)
            └── compute_chain_ladder
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Python | ≥ 3.11 |
| `uv` | latest |
| LLM Gateway V2 | running on `localhost:8100` |

---

## Setup

### 1. Clone the repo

```bash
git clone <repo-url>
cd UC05
```

### 2. Create the virtual environment and install dependencies

```bash
uv venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows

uv pip install mcp fastmcp openpyxl prefab-ui pydantic python-dotenv httpx mcp-chainladder
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your LLM Gateway key:

```bash
cp .env.example .env
```

`.env` contents:
```
LLM_GATEWAY_URL=http://localhost:8100
LLM_GATEWAY_API_KEY=your-api-key-here
```

### 4. Ensure the LLM Gateway V2 is running

```bash
cd llm_gatewayV2
uv run main.py
```

---

## Running UC05

### Step 1 — Run the agentic workflow

```bash
uv run python agent.py
```

The agent will pause at each breakpoint and ask you to press **Enter** to proceed.  
It executes **6 steps** sequentially:

| Step | Tool Called | Output |
|------|------------|--------|
| 1 | `generate_sample_claims_excel` | `claims_data.xlsx` |
| 2 | `read_claims_excel` | Triangle JSON |
| 3 | `compute_chain_ladder` (Motor) | IBNR + factors |
| 4 | `compute_chain_ladder` (Property) | IBNR + factors |
| 5 | `write_summary_excel` | `claims_summary.xlsx` |
| 6 | `generate_prefab_dashboard` | `dashboard_app.py` |

### Step 2 — View the Excel report

Open `claims_summary.xlsx` in Excel or Numbers.

### Step 3 — Launch the interactive dashboard

```bash
uv run prefab serve dashboard_app.py
```

Then open **http://127.0.0.1:5175** in your browser.

---

## The Agent System Prompt

The following prompt is used to drive the agent's agentic loop (`SYSTEM_PROMPT` in `agent.py`):

```
You are an insurance actuarial assistant. Your goal is to compute IBNR outstanding
claims for two lines of business (Motor and Property) using the Chain Ladder method.
You MUST complete ALL the steps below in order. Do NOT stop early.

Step 1: Call generate_sample_claims_excel with file_path='claims_data.xlsx'.

Step 2: Call read_claims_excel with file_path='claims_data.xlsx'. This returns a
        dictionary with 'Motor' and 'Property' containing their respective triangles.

Step 3: Call compute_chain_ladder for the 'Motor' triangle from Step 2.

Step 4: Call compute_chain_ladder for the 'Property' triangle from Step 2.

Step 5: Call write_summary_excel with output_path='claims_summary.xlsx',
        motor_results_json (result from step 3), property_results_json (result from
        step 4), motor_triangle_json (the raw motor triangle from step 2), and
        property_triangle_json (the raw property triangle from step 2).

Step 6: Call generate_prefab_dashboard with motor_results_json, property_results_json,
        motor_triangle_json, property_triangle_json, logs_json='[]', and
        output_path='dashboard_app.py'.

IMPORTANT: You must complete ALL 6 steps. Never skip a step. Never perform
calculations yourself. Always call the next tool.
```

---

## Prompt Evaluation Against Assessment Criteria

| Criterion | Met? | Evidence |
|-----------|------|---------|
| **Explicit Reasoning Instructions** | ✅ | Steps are numbered and ordered; model told to follow them sequentially |
| **Structured Output Format** | ✅ | Each step has a defined tool call with named parameters |
| **Separation of Reasoning & Tools** | ✅ | Model is told "never perform calculations yourself — always call the next tool" |
| **Conversation Loop Support** | ✅ | Multi-turn loop in `agent.py`; prior tool results are passed into subsequent steps |
| **Instructional Framing** | ✅ | Exact tool names, parameter names, and data flow described per step |
| **Internal Self-Checks** | ⚠️ | Not explicitly in the prompt; the `hit_breakpoint()` function in `agent.py` provides human-in-the-loop verification |
| **Reasoning Type Awareness** | ⚠️ | Not labelled per step; tool separation implicitly separates data_loading, arithmetic, and persistence |
| **Error Handling / Fallbacks** | ⚠️ | max_turns=8 guard in loop; individual tools return error strings; not explicitly in the system prompt |
| **Overall Clarity & Robustness** | ✅ | Linear, unambiguous, no hallucination surface area — model has no reason to invent data |

---

## Output Files

| File | Description |
|------|-------------|
| `claims_data.xlsx` | Auto-generated sample claims triangles (Motor + Property) |
| `claims_summary.xlsx` | Chain Ladder results: CDFs, ultimates, IBNR per accident year |
| `dashboard_app.py` | Prefab UI dashboard showing IBNR bar chart and reserving tables |
| `llm_logs.json` | Full structured trace of all LLM calls and tool executions |

---

## Project Files

| File | Purpose |
|------|---------|
| `agent.py` | Agentic loop — connects to both MCP servers, drives the LLM |
| `mcp_server.py` | Custom MCP server — Excel I/O and dashboard generation |
| `dashboard_app.py` | Generated Prefab UI app (created at runtime) |
| `llm_gatewayV2/` | LLM Gateway SDK for provider-agnostic tool calling |
| `.env` | Environment variables (API keys, gateway URL) |

---

## Sample Results

| LOB | Total Latest | Total IBNR | Total Ultimate |
|-----|-------------|-----------|---------------|
| Motor | $49,700 | **$13,851** | $63,551 |
| Property | $65,100 | **$11,416** | $76,516 |
| **Portfolio** | **$114,800** | **$25,267** | **$140,067** |

---

## License

MIT
