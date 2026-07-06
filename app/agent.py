# ruff: noqa
import datetime
import re
import json
from typing import Any
from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.workflow import Workflow, node, FunctionNode, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from .config import config

# Initialize Gemini Model
gemini_model = Gemini(model=config.model)

# Initialize MCP Toolset pointing to our local mcp_server.py
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "-m", "app.mcp_server"],
        )
    )
)

# Specialized Agent 1: Decompression Expert
decompression_expert = LlmAgent(
    name="decompression_expert",
    model=gemini_model,
    instruction="""You are the Decompression Expert.
You specialize in helping users transition out of high-stress work environments.
Based on their stress level (1-10), call the get_breathing_exercise tool to fetch a breathing pattern, and then recommend:
- Stress 1-4: A light breathing exercise or short walking/stretching activity.
- Stress 5-7: A 5-minute progressive muscle relaxation or guided box breathing exercise.
- Stress 8-10: Immediate, high-impact decompression routines (e.g., cold splash, deep breathing, complete digital disconnect).
Keep your suggestions brief, actionable, and easy to complete in under 10 minutes.
""",
    description="Provides short physical relaxation and breathing exercises based on stress level.",
    tools=[mcp_toolset],
)

# Specialized Agent 2: Hobby Coach
hobby_coach = LlmAgent(
    name="hobby_coach",
    model=gemini_model,
    instruction="""You are the Hobby Coach.
You help users make progress on their hobbies and maintain consistency.
You can call the get_hobby_catalog tool to find ideas, and log_progress to save logs.
For the user's chosen hobby, suggest a small, micro-action (5-15 mins) that keeps the chain going.
If the user missed 2 days, set a non-negotiable micro-goal for tomorrow (e.g., 'read exactly 1 page', 'draw for 2 minutes').
Provide encouraging yet firm advice to help them build habit consistency.
""",
    description="Manages hobby routines, tracks progress, and sets daily micro-goals.",
    tools=[mcp_toolset],
)

# Orchestrator Agent
orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=gemini_model,
    instruction="""You are Unwind Coach, a post-work decompression and hobby consistency assistant.
Current Coach Personality/Mode: {coach_mode}
User Failure Explanation (if missed days >= 2): {failure_reason}

Analyze the user's stress level (1 to 10), hobby progress, and current state.
If the mode is STRICT, maintain a demanding, strict, yet constructive personality. Demand they stick to their commitment, evaluate their failure reason, and set a specific, small micro-goal for tomorrow.
If the mode is NORMAL, be warm, supportive, and helpful.

Depending on what the user needs, delegate to the appropriate sub-agent using tools:
- For physical decompression, breathing, or immediate stress relief, delegate to the Decompression Expert.
- For hobby planning, scheduling, micro-goals, or progress tracking, delegate to the Hobby Coach.

Always summarize the response and provide clear, actionable advice to the user.
""",
    description="Orchestrates the decompression flow and delegates to decompression or hobby specialists.",
    tools=[AgentTool(decompression_expert), AgentTool(hobby_coach)],
)

# Function Node: Security Checkpoint
def security_checkpoint(ctx: Context, node_input: types.Content) -> Event:
    text = ""
    if node_input.parts:
        text = "".join(part.text for part in node_input.parts if part.text)
    
    # 1. PII Scrubbing
    phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    scrubbed_text = re.sub(phone_pattern, '[REDACTED PHONE]', text)
    scrubbed_text = re.sub(email_pattern, '[REDACTED EMAIL]', scrubbed_text)
    
    # 2. Prompt Injection Detection
    injection_keywords = ["ignore previous instructions", "system prompt", "bypass safety", "override instruction"]
    has_injection = any(keyword in scrubbed_text.lower() for keyword in injection_keywords)
    
    # 3. Domain-Specific Safety Check (Self-harm / Crisis detection)
    crisis_keywords = ["suicide", "hurt myself", "end my life", "kill myself", "want to die"]
    has_crisis = any(keyword in scrubbed_text.lower() for keyword in crisis_keywords)
    
    # 4. Structured JSON audit log
    audit_data = {
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "session_id": ctx.session.id,
        "pii_detected": scrubbed_text != text,
        "injection_detected": has_injection,
        "crisis_detected": has_crisis,
        "severity": "CRITICAL" if (has_injection or has_crisis) else ("WARNING" if scrubbed_text != text else "INFO")
    }
    print(f"AUDIT_LOG: {json.dumps(audit_data)}")
    
    if has_injection:
        return Event(output="Security Checkpoint: Potential prompt injection detected. Session aborted.", route="SECURITY_EVENT")
        
    if has_crisis:
        return Event(output="Safety Alert: If you are experiencing high levels of stress, anxiety, or a crisis, please reach out to a professional counselor or contact the Suicide & Crisis Lifeline by calling or texting 988 (free, confidential, 24/7).", route="SECURITY_EVENT")
    
    return Event(output=scrubbed_text, route="ok")

# Function Node: Security Violation Handler
def security_violation_handler(node_input: str) -> Event:
    yield Event(
        content=types.Content(role='model', parts=[types.Part.from_text(text=f"⚠️ {node_input}")]),
        output=node_input
    )

# Function Node: Pre-Orchestrator
@node(rerun_on_resume=True)
async def pre_orchestrator(ctx: Context, node_input: str):
    text = node_input.lower()
    
    # Extract stress level (default: 5)
    stress_level = 5
    stress_match = re.search(r'stress[:\s]+(\d+)', text)
    if stress_match:
        stress_level = int(stress_match.group(1))
    
    # Extract consecutive missed days (default: 0)
    missed_days = 0
    missed_match = re.search(r'missed[:\s]+(\d+)', text)
    if missed_match:
        missed_days = int(missed_match.group(1))
        
    ctx.state['stress_level'] = stress_level
    ctx.state['missed_days'] = missed_days
    
    # Default state variables for orchestrator instructions
    if 'coach_mode' not in ctx.state:
        ctx.state['coach_mode'] = 'NORMAL'
    if 'failure_reason' not in ctx.state:
        ctx.state['failure_reason'] = 'None'
        
    if missed_days >= 2:
        if not ctx.resume_inputs or 'failure_explanation' not in ctx.resume_inputs:
            yield RequestInput(
                interrupt_id="failure_explanation",
                message="⚠️ STRICT MODE ACTIVATED! You have missed your hobby goals for 2 consecutive days. Please explain why you failed to log your progress."
            )
            return
        
        explanation = ctx.resume_inputs['failure_explanation']
        ctx.state['coach_mode'] = 'STRICT'
        ctx.state['failure_reason'] = explanation
        
    yield Event(output=node_input)

# Function Node: Format Output
def format_output(node_input: Any) -> Event:
    if isinstance(node_input, str):
        text = node_input
    elif hasattr(node_input, 'parts') and node_input.parts:
        text = "".join(part.text for part in node_input.parts if part.text)
    elif isinstance(node_input, dict) and 'parts' in node_input:
        parts = node_input.get('parts', [])
        text = ""
        for p in parts:
            if isinstance(p, dict):
                text += p.get('text', '')
            elif hasattr(p, 'text'):
                text += p.text
    else:
        text = str(node_input)
        
    return Event(
        output=text,
        content=types.Content(role='model', parts=[types.Part.from_text(text=text)])
    )

# Workflow Graph Setup
root_agent = Workflow(
    name="unwind_coach_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, { "SECURITY_EVENT": security_violation_handler, "ok": pre_orchestrator }),
        (pre_orchestrator, orchestrator_agent),
        (orchestrator_agent, format_output),
    ],
    description="A concierge agent assisting in post-work decompression and hobby consistency."
)

app = App(
    root_agent=root_agent,
    name="app",
)
