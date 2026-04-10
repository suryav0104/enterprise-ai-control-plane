# Enterprise AI Control Plane — Project Instructions

## Project Overview
Monorepo for an enterprise AI governance platform built as a Claude Code plugin.
Display name: "Enterprise AI Control Plane"
Folder should be renamed to: `enterprise-ai-control-plane`

## Phases
- **Phase 1:** Agent Orchestration (current) — `/rca` command with 4-agent pipeline
- **Phase 2:** Guardrails Layer — input/output validation, policy engine
- **Phase 3:** Evaluation Framework — metrics, benchmarks, red-teaming
- **Phase 4:** Observability Dashboard — audit logs, usage, cost, failures

## Architecture-First Rule
**Do not write any implementation code until:**
1. `docs/architecture.md` has been created and reviewed by the user
2. Excalidraw diagram has been generated and reviewed by the user

## Memory
Save memory at the end of every session covering: what was built, decisions made, current status, next steps.

## New Components
All new platform components go in their own subfolder (guardrails/, evaluation/, observability/).
Never mix components — each subfolder is self-contained.

## Plugin Structure
This is a Claude Code plugin. Key conventions:
- `plugin.json` is metadata only — no agent/command/skill registration
- Agents: `agents/*.md` (auto-discovered)
- Commands: `commands/*.md` (auto-discovered, support $ARGUMENTS)
- Skills: `skills/*/SKILL.md` (auto-discovered)
- Data flows between agents via JSON files in `output/`
