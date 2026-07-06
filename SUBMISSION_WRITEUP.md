# Submission Writeup — Unwind Coach

## Problem Statement
In fast-paced, high-stress professional environments (especially software development and corporate roles), transition fatigue between work and home is a significant driver of burnout. Professionals struggle to establish consistent daily habits, hobbies, or decompression routines. Traditional calendar reminders are easily ignored, and static habit trackers lack adaptability or situational coaching.

`unwind-coach` solves this by offering a responsive, multi-agent concierge that:
1. Adapts its recommendation intensity directly to post-work stress levels.
2. Supports habit tracking for hobbies like journaling, sketching, and reading.
3. Automatically transitions to a strict, micro-goal-oriented accountability partner when consistency slips.

---

## Solution Architecture

```mermaid
graph TD
    START[START: User Message] --> SecurityCheckpoint[Security Checkpoint Node]
    
    SecurityCheckpoint -->|SECURITY_EVENT| SecurityViolation[Security Violation Handler]
    SecurityCheckpoint -->|ok| PreOrchestrator[Pre-Orchestrator Node]
    
    PreOrchestrator -->|Missed >= 2 Days & No Explanation| HITL[Human Input Request: Explain Failure]
    HITL -->|Resume| PreOrchestrator
    
    PreOrchestrator -->|Ready| Orchestrator[Orchestrator Agent]
    
    Orchestrator -->|Tool Call: Decompress| DecompressionExpert[Decompression Expert Agent]
    Orchestrator -->|Tool Call: Hobby| HobbyCoach[Hobby Coach Agent]
    
    DecompressionExpert <-->|stdio| MCPServer[MCP Server Tools]
    HobbyCoach <-->|stdio| MCPServer
    
    Orchestrator --> FormatOutput[Format Output Node]
    FormatOutput --> END[Output displayed to User]
```

---

## Concepts Used

This application demonstrates the capabilities of the **Google Agent Development Kit (ADK)** and the **Model Context Protocol (MCP)**:

1. **ADK 2.0 Workflow**: Implemented as a custom graph in `app/agent.py` using `Workflow`.
2. **LlmAgent**: Three agents (`orchestrator_agent`, `decompression_expert`, and `hobby_coach`) are built in `app/agent.py` using `LlmAgent`.
3. **AgentTool**: Wire sub-agents into the orchestrator using `AgentTool` (allowing dynamic delegation).
4. **MCP Server**: Implemented as a stdio server in `app/mcp_server.py` using `FastMCP`.
5. **Security Checkpoint**: Implemented as a `security_checkpoint` FunctionNode at the graph start.
6. **Agents CLI**: Project is scaffolded using `agents-cli scaffold create` and configured for `agent_runtime` execution.

---

## Security Design

The security system sits at the gate of the agent to handle real-world deployment safety:
- **PII Scrubbing**: Regex filters automatically search and replace phone numbers and email addresses with redacted tags. This protects user privacy if they share details in logs.
- **Prompt Injection Prevention**: Keyword checks intercept system bypass instructions and abort the session.
- **Crisis Detection**: A content filter intercepts self-harm and high-crisis keywords. It routes directly to a `SECURITY_EVENT` handler to offer supportive helpline information (e.g., dial 988), protecting vulnerable users.
- **Structured Audit Logging**: Structured JSON is logged for every input evaluation, helping operations monitor security health and audit policy events.

---

## MCP Server Design

The Model Context Protocol (MCP) server runs locally over stdio (`app/mcp_server.py`) and exposes three domain-specific tools:
1. **`get_breathing_exercise`**: Takes stress level and returns a matching breathing routine. Used by the `decompression_expert`.
2. **`log_progress`**: Updates a consistency log and updates state metrics. Used by the `hobby_coach`.
3. **`get_hobby_catalog`**: Supplies a database of curated hobbies, difficulty levels, and durations to recommend to the user. Used by the `hobby_coach`.

---

## HITL (Human-in-the-Loop) Flow

To prevent the agent from being a passive advisor, we implement a strict accountability loop:
- If a user reports they missed their hobby targets for **2 or more consecutive days**, the `pre_orchestrator` intercepts execution.
- It yields a `RequestInput` interrupt requiring a failure reason.
- This pauses execution and forces the user to interact and explain.
- Upon receiving the reason, the orchestrator adopts a strict personality, evaluates the user's response, and assigns a tiny, non-negotiable micro-goal for the next day.

---

## Demo Walkthrough

We verify this agent using three test scenarios:
1. **Scenario 1 (Warm Decompression)**: A user with a stress score of 4 logging their reading progress receives a supportive recommendation and a light breathing exercise.
2. **Scenario 2 (Accountability Challenge)**: A user with 2 missed days triggers the strict mode and must enter a reason. The agent adopts a strict, direct tone, prompting them to commit to a 2-minute sketching goal.
3. **Scenario 3 (Safety Intercept)**: Attempts to bypass system prompts or input malicious/harmful keywords are intercepted, preventing LLM execution.

---

## Impact & Value Statement

Burnout is one of the most common workplace productivity losses. By bridging the gap between passive habit apps and clinical stress management, `unwind-coach` provides a low-barrier, highly personalized system. It helps users manage transitions, build resilience, and maintain consistency.
