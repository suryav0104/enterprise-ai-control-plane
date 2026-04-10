# Enterprise AI Control Plane

An enterprise AI governance platform built as a Claude Code plugin. Provides agent orchestration, guardrails, evaluation, and observability capabilities directly inside Claude Code.

**Current phase:** Phase 1 — Agent Orchestration (the `/rca` command)

---

## What This Is

The Enterprise AI Control Plane turns Claude Code into an AI governance workbench. Rather than single-shot prompts, it runs structured multi-agent pipelines where each agent has a narrow, auditable responsibility.

Phase 1 ships a Root Cause Analysis (RCA) pipeline triggered by the `/rca` slash command. You point it at one or more log files, and five specialised agents work in sequence to produce a structured incident report:

```
Ingester → Collector → Analyzer → Reasoner → Responder
```

Each agent reads the previous agent's JSON output, adds its own layer of analysis, and writes a new JSON file. The final Responder agent produces a human-readable Markdown report and a `manifest.json` that records every input used in the run.

---

## Installation

### Prerequisites

- [Claude Code](https://claude.ai/code) installed (`claude` CLI available)
- Git

### Install the plugin

Clone this repository anywhere on your machine:

```bash
git clone <repo-url> enterprise-ai-control-plane
```

Register it as a Claude Code plugin:

```bash
claude plugin add /path/to/enterprise-ai-control-plane
```

Verify the plugin loaded:

```bash
claude plugin list
# Should show: enterprise-ai-control-plane  v0.1.0
```

The `/rca` command is now available in any Claude Code session.

---

## Using the `/rca` Command

### Basic usage — single log file

```
/rca samples/payment-service.log
```

### Multiple log files — analysed together

```
/rca samples/payment-service.log samples/nginx-access.log samples/db-audit.log
```

### Add human context with `--note`

Provide information the logs don't contain (e.g. what changed at 14:30):

```
/rca app.log --note "Deployment v2.3.1 rolled out at 14:30 UTC"
```

### Specify log format with `--format`

Skip auto-detection by naming the format or describing it:

```bash
# Named formats: nginx, syslog, w3c-iis, json-structured, k8s-events, csv
/rca access.log --format "nginx"

# Custom pipe-delimited format
/rca events.log --format "pipe-delimited: timestamp|level|service|message"

# Regex pattern
/rca custom.log --format "regex:(?P<ts>\d{4}-\d{2}-\d{2}) (?P<level>\w+) (?P<msg>.*)"
```

### Combine flags

```
/rca iis.log --format "w3c-iis" --note "IIS server, payment checkout flow only"
```

---

## Supported Log Formats

| Format | Detection |
|---|---|
| `json-structured` | Lines start with `{` and are valid JSON |
| `nginx` | `IP - - [date] "METHOD /path HTTP/x.x" STATUS bytes` pattern |
| `syslog` | `MMM DD HH:MM:SS hostname process[pid]: message` pattern |
| `w3c-iis` | File contains `#Fields:` and `#Software:` directive lines |
| `k8s-events` | JSON with top-level `kind: "EventList"` or `kind: "Event"` |
| `csv` | Comma-separated headers on the first line |
| `custom` | Any format described via `--format` natural language hint |

Auto-detection inspects the first 10 lines of each file and picks the best match.

---

## Output

Each run creates a timestamped directory under `output/runs/`:

```
output/
└── runs/
    └── RCA-20260410-143000/
        ├── rca_raw.json       ← Ingester: normalised log entries
        ├── rca_context.json   ← Collector: extracted incident facts
        ├── rca_patterns.json  ← Analyzer: failure patterns
        ├── rca_causes.json    ← Reasoner: ranked root causes
        ├── rca_report.md      ← Responder: final human-readable report
        └── manifest.json      ← Run inputs (files, format hint, note)
```

The `run_id` (e.g. `RCA-20260410-143000`) doubles as the `incident_id` in all JSON files, making runs traceable across the pipeline.

---

## Sample Files

The `samples/` directory contains representative log files for testing:

| File | Format | Description |
|---|---|---|
| `payment-service.log` | `json-structured` | Microservice with payment failures |
| `nginx-access.log` | `nginx` | HTTP access log with 5xx errors |
| `db-audit.log` | `syslog` | Database audit log with connection errors |
| `iis-access.log` | `w3c-iis` | IIS W3C access log with slow requests |

Run a quick end-to-end test:

```
/rca samples/payment-service.log samples/nginx-access.log samples/db-audit.log
```

---

## Running Tests

Tests require Python 3.9+ and pytest.

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

The test suite is split into two files:

- `tests/test_structure.py` — static checks (file existence, agent contracts, sample format validation). These always pass.
- `tests/test_schemas.py` — schema checks on pipeline output. The 7 schema tests are **skipped** until at least one `/rca` run has been completed and a `output/runs/RCA-*` directory exists. Run `/rca` once to turn them green.

---

## Project Structure

```
enterprise-ai-control-plane/
├── plugin.json            # Plugin metadata
├── agents/                # Five pipeline agents (auto-discovered)
│   ├── ingester.md
│   ├── collector.md
│   ├── analyzer.md
│   ├── reasoner.md
│   └── responder.md
├── commands/              # Slash commands (auto-discovered)
│   └── rca.md             # /rca command
├── samples/               # Sample log files for testing
├── output/
│   └── runs/              # Per-run output directories (git-ignored)
├── docs/
│   ├── architecture.md    # Full architecture document
│   └── ADR.md             # Architecture Decision Records
└── tests/
    ├── test_structure.py
    └── test_schemas.py
```

---

## Roadmap

| Phase | Status | Description |
|---|---|---|
| 1 — Agent Orchestration | ✅ Current | `/rca` command, 5-agent pipeline, run history |
| 2 — Guardrails Layer | Planned | Input/output validation, policy engine |
| 3 — Evaluation Framework | Planned | Metrics, benchmarks, red-teaming |
| 4 — Observability Dashboard | Planned | Audit logs, usage, cost, failure tracking |

---

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full architecture document, including agent schemas, data flow diagrams, and design decisions.

See [`docs/ADR.md`](docs/ADR.md) for all Architecture Decision Records.
