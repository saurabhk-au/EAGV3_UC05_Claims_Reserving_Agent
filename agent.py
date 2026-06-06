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

SYSTEM_PROMPT = (
    "You are an insurance actuarial assistant. Your goal is to compute IBNR outstanding claims "
    "for two lines of business (Motor and Property) using the Chain Ladder method. "
    "You MUST complete ALL the steps below in order. Do NOT stop early.\n\n"
    "Step 1: Call generate_sample_claims_excel with file_path='claims_data.xlsx'.\n"
    "Step 2: Call read_claims_excel with file_path='claims_data.xlsx'. This returns a dictionary with 'Motor' and 'Property' containing their respective triangles.\n"
    "Step 3: Call compute_chain_ladder for the 'Motor' triangle from Step 2.\n"
    "Step 4: Call compute_chain_ladder for the 'Property' triangle from Step 2.\n"
    "Step 5: Call write_summary_excel with output_path='claims_summary.xlsx', motor_results_json (result from step 3), property_results_json (result from step 4), motor_triangle_json (the raw motor triangle from step 2), and property_triangle_json (the raw property triangle from step 2).\n"
    "Step 6: Call generate_prefab_dashboard with motor_results_json, property_results_json, motor_triangle_json, property_triangle_json, logs_json='[]', and output_path='dashboard_app.py'.\n\n"
    "IMPORTANT: You must complete ALL 6 steps. Never skip a step. Never perform calculations yourself. Always call the next tool."
)


async def run_reserving_flow(session_map: dict[str, ClientSession], tools: list[dict], user_task: str, trace: AgentTrace, provider: str | None = None) -> None:
    llm = LLM()
    messages: list[dict] = [{"role": "user", "content": user_task}]
    logs: list[str] = []
    
    # Store initial goal
    logs.append(f"Goal: {user_task}")

    # Maximum of 8 agent turns to prevent runaway loops
    max_turns = 8
    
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
            max_tokens=2048,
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

    server1_params = StdioServerParameters(
        command="uv",
        args=["run", "mcp_server.py"]
    )
    
    server2_params = StdioServerParameters(
        command=".venv/bin/mcp-chainladder",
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
