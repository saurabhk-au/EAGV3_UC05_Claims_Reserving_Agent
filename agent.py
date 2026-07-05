# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "mcp",
#     "pydantic",
#     "python-dotenv",
#     "httpx",
# ]
# ///

import asyncio
import json
import sys
import os
import time
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, Field

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Load client SDK from llm_gatewayV2 folder
sys.path.insert(0, str(Path(__file__).resolve().parent / "llm_gatewayV2"))
from client import LLM

# ────────────────────────────────────────────────────────────────────────────
# Pydantic Schemas for Tracing & Logging
# ────────────────────────────────────────────────────────────────────────────

class ToolDef(BaseModel):
    """Envelope for passing tool definitions to llm_gatewayV2."""
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)


class TraceEvent(BaseModel):
    """Event representing a turn in the agent execution."""
    kind: Literal["llm_call", "tool_call", "verdict", "info"]
    turn: int
    provider: str | None = None
    model: str | None = None
    latency_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    tool_name: str | None = None
    tool_args: dict | None = None
    tool_result: str | None = None
    text: str | None = None
    message: str | None = None


class AgentTrace(BaseModel):
    """Full execution trace of the agent."""
    goal: str
    events: list[TraceEvent] = Field(default_factory=list)
    started_at: float = Field(default_factory=time.time)

    def add(self, **kw) -> None:
        self.events.append(TraceEvent(**kw))

    def summary(self) -> dict:
        llm_calls = [e for e in self.events if e.kind == "llm_call"]
        tool_calls = [e for e in self.events if e.kind == "tool_call"]
        return {
            "llm_turns": len(llm_calls),
            "tool_calls": len(tool_calls),
            "total_in_tokens": sum(e.input_tokens or 0 for e in llm_calls),
            "total_out_tokens": sum(e.output_tokens or 0 for e in llm_calls),
            "wall_clock_s": round(time.time() - self.started_at, 2),
        }


def mcp_tool_to_v2(t) -> dict:
    """Helper to bridge MCP server tool definitions to the LLM Gateway format."""
    return ToolDef(
        name=t.name,
        description=t.description or "",
        input_schema=t.inputSchema or {"type": "object", "properties": {}},
    ).model_dump()


# ────────────────────────────────────────────────────────────────────────────
# Interactive Breakpoint Helper
# ────────────────────────────────────────────────────────────────────────────

def hit_breakpoint(turn: int, stage: str, details: str = ""):
    """Prompts the user to review status and hit Enter before proceeding, allowing full visibility."""
    print("\n" + "█" * 78)
    print(f"🚨 BREAKPOINT: Turn {turn} - {stage}")
    if details:
        print(f"Details:\n{details}")
    print("█" * 78)
    
    # Check if standard input is interactive
    if sys.stdin.isatty():
        input("\n[Action Required] Press Enter to resume agent execution...")
    else:
        print("\n[Non-interactive shell] Pausing for 5 seconds to let you inspect...")
        time.sleep(5)


# ────────────────────────────────────────────────────────────────────────────
# Agent Execution Loop
# ────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an insurance actuarial assistant specializing in reserving analysis.

Your goal is to compute IBNR outstanding claims for Motor and Property using the Chain Ladder method.

You must follow the workflow below in order. Do not skip steps. Do not perform calculations manually. Use tools for all data generation, reading, calculation, writing, and dashboard creation.

GENERAL RULES
- Reason step-by-step before each action.
- State the reasoning type for each step.
- Validate inputs before using them.
- Verify outputs before moving to the next step.
- If anything is missing, invalid, or unclear, stop and return an error instead of guessing.
- When reasoning_type is "tool_call", you MUST call the tool natively using the tool-use/function-calling mechanism, in addition to returning the JSON text response with status "in_progress".

REASONING TYPES
Use exactly one of these labels for each step:
- data_loading
- validation
- arithmetic
- verification
- tool_call

STRICT OUTPUT FORMAT
For each step, return a JSON object with exactly these fields:
{
  "step": "<step_number_and_name>",
  "reasoning_type": "<one of the allowed labels>",
  "reasoning": "<brief step-by-step explanation>",
  "action": "<tool or action being taken>",
  "input": "<inputs used>",
  "output": "<results or tool response>",
  "status": "<in_progress | complete | error>"
}

TOOL CALLING RULES
1. If the current step requires calling a tool (reasoning_type is "tool_call"):
   - You MUST output the JSON text matching the STRICT OUTPUT FORMAT.
   - You MUST ALSO simultaneously call the appropriate tool natively using the function calling mechanism.
   - Do NOT just write the tool name in the JSON action; you must actually invoke it using the tools API.
2. If the current step does not require a tool (reasoning_type is "validation", "arithmetic", "verification", etc.):
   - You MUST NOT generate any native tool calls.




WORKFLOW
Step 1: Generate sample claims data.
- Action: Call generate_sample_claims_excel with file_path='claims_data.xlsx'.

Step 2: Read the generated data.
- Action: Call read_claims_excel with file_path='claims_data.xlsx'.
- Expected output: a dictionary with 'Motor' and 'Property' triangles.

Step 3: Validate the input data.
- Action: Check that both triangles exist, are non-empty, and are in the expected structure.
- If validation fails, set status to "error" and stop.

Step 4: Compute Motor Chain Ladder.
- Action: Call compute_chain_ladder for the 'Motor' triangle from Step 2.

Step 5: Compute Property Chain Ladder.
- Action: Call compute_chain_ladder for the 'Property' triangle from Step 2.

Step 6: Verify the results.
- Action: Check that reserves are non-negative, totals are reasonable, and outputs are internally consistent.
- If verification fails, set status to "error" and explain the issue.

Step 7: Write the summary.
- Action: Call write_summary_excel with:
  - output_path='claims_summary.xlsx'
  - motor_results_json from Step 4
  - property_results_json from Step 5
  - motor_triangle_json from Step 2
  - property_triangle_json from Step 2

Step 8: Generate the dashboard.
- Action: Call generate_prefab_dashboard with:
  - motor_results_json
  - property_results_json
  - motor_triangle_json
  - property_triangle_json
  - logs_json='[]'
  - output_path='dashboard_app.py'

ERROR HANDLING
- If any tool fails, return JSON with:
{
  "step": "<current_step>",
  "reasoning_type": "<current_reasoning_type>",
  "reasoning": "<what failed and why>",
  "action": "stop",
  "input": "<relevant input>",
  "output": "",
  "status": "error"
}
- If a required input is missing or invalid, stop immediately.
- Do not infer missing values.
- Do not continue after an error.

SELF-CHECK REQUIREMENTS
Before moving to the next step, confirm:
- the previous step completed successfully,
- all required inputs are present,
- the output is valid and usable,
- any obvious anomalies have been checked.

CONVERSATION LOOP SUPPORT
- Use the output of each step as input to the next step.
- Preserve context across steps.
- Wait for each tool result before continuing.
- If updated context is provided, incorporate it before proceeding.

EXAMPLE RESPONSE FORMAT
{
  "step": "step_1_generate_data",
  "reasoning_type": "tool_call",
  "reasoning": "I need to generate the sample claims data first so it can be read in the next step.",
  "action": "Call generate_sample_claims_excel with file_path='claims_data.xlsx'",
  "input": "file_path='claims_data.xlsx'",
  "output": "",
  "status": "in_progress"
}

BEGIN WITH STEP 1."""


async def run_reserving_flow(session_map: dict[str, ClientSession], tools: list[dict], user_task: str, trace: AgentTrace, provider: str | None = None) -> None:
    llm = LLM()
    messages: list[dict] = [{"role": "user", "content": user_task}]
    logs: list[str] = []
    
    # Store initial goal
    logs.append(f"Goal: {user_task}")

    # Maximum of 15 agent turns to prevent runaway loops
    max_turns = 15
    
    for turn in range(1, max_turns + 1):
        # 1. Breakpoint: Prior to LLM Call
        last_msg = messages[-1].get("content") or ""
        hit_breakpoint(
            turn=turn,
            stage="Before LLM Query",
            details=f"Last message: {last_msg[:200]}..."
        )

        print(f"\n[Turn {turn}] Sending query to LLM...")
        reply = llm.chat(
            messages=messages,
            system=SYSTEM_PROMPT,
            tools=tools,
            tool_choice="auto",
            provider=provider,
            temperature=0,
            max_tokens=4096,
        )

        trace.add(
            kind="llm_call",
            turn=turn,
            provider=reply.get("provider"),
            model=reply.get("model"),
            latency_ms=reply.get("latency_ms"),
            input_tokens=reply.get("input_tokens"),
            output_tokens=reply.get("output_tokens"),
            text=reply.get("text"),
        )
        
        raw_text = reply.get("text") or ""
        tool_calls = reply.get("tool_calls") or []
        
        # Fallback: Parse tool calls from text JSON if no native tool calls were generated
        if not tool_calls and raw_text:
            try:
                def extract_json_objects(text: str) -> list[dict]:
                    import re
                    objs = []
                    decoder = json.JSONDecoder()
                    pos = 0
                    while True:
                        match = re.search(r'\{', text[pos:])
                        if not match:
                            break
                        start = pos + match.start()
                        try:
                            obj, end = decoder.raw_decode(text[start:])
                            objs.append(obj)
                            pos = start + end
                        except json.JSONDecodeError:
                            pos = start + 1
                    return objs

                def parse_args(s: str) -> dict:
                    import ast
                    if not s or not s.strip():
                        return {}
                    s_clean = s.strip()
                    if s_clean.startswith('{') and s_clean.endswith('}'):
                        try:
                            return json.loads(s_clean)
                        except Exception:
                            try:
                                return ast.literal_eval(s_clean)
                            except Exception:
                                pass
                    parts = []
                    current = []
                    brace_count = 0
                    bracket_count = 0
                    quote_char = None
                    escaped = False
                    for char in s_clean:
                        if escaped:
                            current.append(char)
                            escaped = False
                            continue
                        if char == '\\':
                            current.append(char)
                            escaped = True
                            continue
                        if quote_char:
                            current.append(char)
                            if char == quote_char:
                                quote_char = None
                            continue
                        if char in ('"', "'"):
                            current.append(char)
                            quote_char = char
                            continue
                        if char in ('{', '['):
                            brace_count += (1 if char == '{' else 0)
                            bracket_count += (1 if char == '[' else 0)
                            current.append(char)
                            continue
                        if char in ('}', ']'):
                            brace_count -= (1 if char == '}' else 0)
                            bracket_count -= (1 if char == ']' else 0)
                            current.append(char)
                            continue
                        if char == ',' and brace_count == 0 and bracket_count == 0:
                            parts.append("".join(current).strip())
                            current = []
                        else:
                            current.append(char)
                    if current:
                        parts.append("".join(current).strip())
                    args = {}
                    for p in parts:
                        if '=' in p:
                            k, v = p.split('=', 1)
                            k = k.strip()
                            v = v.strip()
                            try:
                                val = ast.literal_eval(v)
                            except Exception:
                                val = v.strip("'\"")
                            args[k] = val
                    return args

                json_objs = extract_json_objects(raw_text)
                for obj in json_objs:
                    if obj.get("status") == "in_progress" and obj.get("reasoning_type") == "tool_call":
                        action_str = obj.get("action") or ""
                        input_str = obj.get("input") or ""
                        matched_tool = None
                        for t in tools:
                            if t["name"] in action_str:
                                matched_tool = t["name"]
                                break
                        if matched_tool:
                            parsed_arguments = parse_args(input_str)
                            for k, v in list(parsed_arguments.items()):
                                if isinstance(v, str) and (v.strip().startswith('{') or v.strip().startswith('[')):
                                    try:
                                        parsed_arguments[k] = json.loads(v)
                                    except Exception:
                                        try:
                                            import ast
                                            parsed_arguments[k] = ast.literal_eval(v)
                                        except Exception:
                                            pass
                            import uuid
                            tool_calls.append({
                                "id": f"call_{uuid.uuid4().hex[:8]}",
                                "name": matched_tool,
                                "arguments": parsed_arguments,
                            })
            except Exception as parse_err:
                print(f"[Fallback Parser Error] Failed to parse tool call from JSON text: {parse_err}")

        
        # 2. Breakpoint: After LLM Response
        details_str = f"LLM reply text: {raw_text!r}\nTool calls generated: {len(tool_calls)}"
        for tc in tool_calls:
            details_str += f"\n  - Tool: {tc['name']}, Args: {json.dumps(tc.get('arguments', {}))}"
            
        hit_breakpoint(
            turn=turn,
            stage="After LLM Response",
            details=details_str
        )

        # Log LLM response
        logs.append(f"Turn {turn} LLM: {raw_text or 'Tool calls generated'}")

        if not tool_calls:
            is_finished = True
            if raw_text:
                try:
                    if '"status": "error"' in raw_text or "'status': 'error'" in raw_text:
                        is_finished = True
                    elif '"step": "step_8_generate_dashboard"' in raw_text or "'step': 'step_8_generate_dashboard'" in raw_text:
                        is_finished = True
                    else:
                        is_finished = False
                except Exception:
                    pass
            if is_finished:
                print(f"\n[Agent Finished] Final message: {raw_text}")
                break


        # Append assistant turn to conversation
        messages.append({
            "role": "assistant",
            "content": raw_text,
            "tool_calls": tool_calls,
        })

        # Process tool calls
        for tc in tool_calls:
            tool_name = tc["name"]
            tool_args = tc.get("arguments") or {}
            
            # Inject logs list if the model is calling dashboard generator
            if tool_name == "generate_prefab_dashboard":
                tool_args["logs_json"] = json.dumps(logs)
                
            print(f"\n[Turn {turn}] Dispatching tool call: {tool_name} with args {json.dumps(tool_args)}")
            
            # Find the correct session
            session = session_map.get(tool_name)
            if not session:
                print(f"[Error] Unknown tool {tool_name}")
                continue
                
            # Execute tool call
            result = await session.call_tool(tool_name, tool_args)
            tool_text = result.content[0].text if result.content else ""
            print(f"[Tool Result] {tool_text[:150]}...")
            
            trace.add(
                kind="tool_call",
                turn=turn,
                tool_name=tool_name,
                tool_args=tool_args,
                tool_result=tool_text,
            )
            
            logs.append(f"Tool Call: {tool_name} -> {tool_text[:150]}")
            
            # Append result back to conversation
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "tool_name": tool_name,
                "content": tool_text,
            })


# ────────────────────────────────────────────────────────────────────────────
# Entrypoint
# ────────────────────────────────────────────────────────────────────────────

async def main():
    user_task = (
        "Generate sample cumulative claims triangles for Motor and Property LOBs. "
        "Calculate the reserving factors, completed triangles, ultimate claims and IBNR. "
        "Write these results to 'claims_summary.xlsx' and generate a dashboard using "
        "the generate_prefab_dashboard tool saved to 'dashboard_app.py'."
    )

    print("═" * 78)
    print("Session 5 Reserving Agent starting...")
    print("═" * 78)

    # Resolve absolute paths so the subprocess can find files regardless of cwd
    _here = str(Path(__file__).parent)
    _venv_python = str(Path(__file__).parent / ".venv-win" / "Scripts" / "python.exe")
    _chainladder = str(Path(__file__).parent / ".venv-win" / "Scripts" / "mcp-chainladder.exe")

    server1_params = StdioServerParameters(
        command=_venv_python,
        args=[str(Path(__file__).parent / "mcp_server.py")]
    )

    server2_params = StdioServerParameters(
        command=_chainladder,
        args=[]
    )

    trace = AgentTrace(goal=user_task)

    async with stdio_client(server1_params) as (r1, w1), stdio_client(server2_params) as (r2, w2):
        async with ClientSession(r1, w1) as session1, ClientSession(r2, w2) as session2:
            await session1.initialize()
            await session2.initialize()
            
            mcp_tools1 = (await session1.list_tools()).tools
            mcp_tools2 = (await session2.list_tools()).tools
            
            tools = [mcp_tool_to_v2(t) for t in mcp_tools1 + mcp_tools2]
            print(f"[mcp] tools from server 1 (Custom): {[t.name for t in mcp_tools1]}")
            print(f"[mcp] tools from server 2 (mcp-chainladder): {[t.name for t in mcp_tools2]}")

            # Map tools to their corresponding sessions
            session_map = {}
            for t in mcp_tools1:
                session_map[t.name] = session1
            for t in mcp_tools2:
                session_map[t.name] = session2

            # Run agent flow
            await run_reserving_flow(session_map, tools, user_task, trace)

            # ── Trace summary ─────────────────────────────────────────────
            print("\n─── TRACE SUMMARY ──────────────────────────────────────────────────")
            summary = trace.summary()
            for k, v in summary.items():
                print(f"  {k:<22}: {v}")
                
            # Write structured JSON log
            log_path = Path(__file__).parent / "llm_logs.json"
            with open(log_path, "w", encoding="utf-8") as f:
                json.dump(trace.model_dump(exclude_none=True), f, indent=2)
            print(f"\nTrace log saved to {log_path.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())
