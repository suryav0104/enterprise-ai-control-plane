# Enterprise AI Control Plane — Architecture

## One-Liner Overview
A Claude Code plugin that provides enterprise-grade AI governance: agent orchestration, guardrails, evaluation, and observability — all embedded in the developer's IDE workflow.

---

## Technology Stack

| Technology / Package | Role |
|---|---|
| **Claude Code Plugin** | Host runtime — auto-discovers agents, commands, skills from filesystem |
| `plugin.json` | Plugin metadata (display name, version, description) — no registration logic |
| `agents/*.md` | Auto-discovered agent definitions (system prompt + config per agent) |
| `commands/*.md` | Auto-discovered slash commands (e.g. `/rca`) — support `$ARGUMENTS` substitution |
| `skills/*/SKILL.md` | Auto-discovered skill definitions used by agents |
| `output/runs/{run_id}/` | File-based message bus — each pipeline run gets its own timestamped directory; agents read/write JSON files within it |
| `samples/` | Realistic sample log files for testing and demonstration |
| **Claude API (claude-sonnet-4-6)** | LLM backbone powering each agent in the pipeline |

---

## Platform Phases

### Phase 1 — Agent Orchestration (current)
**Goal:** `/rca` slash command accepts raw log/audit files and runs a 5-agent Root Cause Analysis pipeline that produces evidence-backed reports citing actual log lines.

#### Command Signature

```
/rca <file_path(s)> [--format "description"] [--note "optional human context"]
```

Examples:
```
/rca samples/payment-service.log samples/nginx-access.log
/rca /var/log/app/*.log --note "started around 14:30 UTC"
/rca samples/db-audit.log samples/payment-service.log samples/nginx-access.log
/rca iis-logs/u_ex260410.log --format "w3c-iis"
/rca app.log --format "pipe-delimited: timestamp|level|service|message" --note "auth outage"
/rca app.log --format "regex:(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (?P<level>\w+) (?P<msg>.*)"
```

#### `/rca` Pipeline — 5-Agent Sequence

```
User invokes /rca <log files> [--format "..."] [--note "..."]
       │
       ▼  generates run_id = RCA-YYYYMMDD-HHMMSS
       │  run_dir = output/runs/{run_id}/
       ▼
┌──────────────────┐    {run_dir}/rca_raw.json
│  1. Ingester     │ ────────────────────────►
│  Agent           │  Reads log files in chunks,
└──────────────────┘  detects formats, extracts
                      errors/warns, normalises JSON
                              │
                              ▼
               ┌─────────────────────────┐   {run_dir}/rca_context.json
               │  2. Collector Agent     │ ─────────────────────────►
               │  Extracts structured    │  Structured incident facts
               │  facts from raw log     │  with evidence pointers
               │  entries                │  back to log lines
               └─────────────────────────┘
                              │
                              ▼
               ┌─────────────────────────┐   {run_dir}/rca_patterns.json
               │  3. Analyzer Agent      │ ─────────────────────────►
               │  Matches evidence to    │  Failure patterns with
               │  known failure patterns │  confidence scores
               └─────────────────────────┘
                              │
                              ▼
               ┌─────────────────────────┐   {run_dir}/rca_causes.json
               │  4. Reasoner Agent      │ ─────────────────────────►
               │  Causal inference over  │  Ranked root causes with
               │  pattern evidence       │  causal chains
               └─────────────────────────┘
                              │
                              ▼
               ┌─────────────────────────┐
               │  5. Responder Agent     │ ──► {run_dir}/rca_report.md
               │  Synthesises findings   │    {run_dir}/manifest.json
               │  into actionable report │    Report returned to user
               └─────────────────────────┘
```

---

#### Supported Log Formats (Ingester)

| Format | Detection Method | Example |
|---|---|---|
| **JSON structured** | Line starts with `{` | `{"ts":"14:32:01","level":"ERROR","msg":"pool exhausted"}` |
| **Syslog / plaintext** | `MMM DD HH:MM:SS` prefix | `Apr 09 14:32:01 host app[123]: ERROR: pool exhausted` |
| **Nginx / Apache access** | IP address + HTTP method pattern | `10.0.0.1 - - [09/Apr/2026:14:32:01] "POST /pay" 503 1234` |
| **k8s events** | JSON with `kind: EventList` | kubectl events JSON export |
| **CSV audit trail** | First line is header row with timestamp column | `timestamp,user,action,result` |
| **W3C IIS** | Any line starts with `#Software:`, `#Version:`, or `#Fields:` | `#Fields: date time s-ip cs-method sc-status` |
| **Custom** | Explicit `--format "description"` flag provided by user | Any app log — pipe-delimited, regex, natural language column description |

#### Large File Strategy
- Read the first 100 lines to detect format and structure
- Read the remainder in sequential 300-line chunks using the Read tool's `offset` + `limit` parameters — every line is covered, nothing is skipped
- From each chunk, extract all `ERROR`/`FATAL` lines, all `WARN` lines, and a ±3-line context window around each
- Deduplicate consecutive identical errors within a chunk (e.g. `"repeated 4,832 times"`)
- There is no hard cap on total lines ingested — a file with 50,000 distinct errors produces 50,000 entries
- Record `total_lines` and `lines_ingested` in output for transparency

---

#### Inter-Agent JSON Schemas

All intermediate files are written to `output/runs/{run_id}/`. The `run_id` (format: `RCA-YYYYMMDD-HHMMSS`) is generated at invocation time and is used as the `incident_id` in every schema.

**`{run_dir}/rca_raw.json`** — Ingester output, Collector input
```json
{
  "incident_id": "RCA-YYYYMMDD-HHMMSS",
  "ingestion_timestamp": "ISO 8601",
  "source_files": [
    {
      "path": "string",
      "format": "json-structured | syslog | nginx | k8s-events | w3c-iis | csv | custom | unreadable",
      "total_lines": 0,
      "lines_ingested": 0,
      "time_range": { "start": "ISO 8601", "end": "ISO 8601" }
    }
  ],
  "detected_time_range": { "start": "ISO 8601", "end": "ISO 8601" },
  "log_entries": [
    {
      "source_file": "string",
      "line_number": 0,
      "timestamp": "ISO 8601",
      "level": "ERROR | WARN | INFO | DEBUG | unknown",
      "service": "string",
      "content": "normalised message",
      "raw": "original log line verbatim"
    }
  ],
  "summary_stats": {
    "error_count": 0,
    "warning_count": 0,
    "services_mentioned": ["string"],
    "error_types": ["string"]
  }
}
```

**`{run_dir}/rca_context.json`** — Collector output, Analyzer input
```json
{
  "incident_id": "string",
  "summary": "string",
  "timestamp": "ISO 8601",
  "affected_systems": ["string"],
  "symptoms": ["string"],
  "environment": "production | staging | development | unknown",
  "severity": "critical | high | medium | low | unknown",
  "reporter": "string",
  "time_range": { "start": "ISO 8601", "end": "ISO 8601" },
  "key_evidence": [
    {
      "symptom": "which symptom this supports",
      "log_entry": { "source_file": "string", "line_number": 0, "content": "string" }
    }
  ],
  "raw_input": "string"
}
```

**`{run_dir}/rca_patterns.json`** — Analyzer output, Reasoner input
```json
{
  "incident_id": "string",
  "anomalies": [
    { "description": "string", "severity": "high | medium | low", "affected_systems": ["string"] }
  ],
  "failure_patterns": [
    {
      "pattern_name": "string",
      "description": "string",
      "confidence": 0.0,
      "supporting_symptoms": ["string"],
      "supporting_log_entries": [{ "source_file": "string", "line_number": 0, "content": "string" }]
    }
  ],
  "correlations": ["string"],
  "timeline_reconstructed": "string"
}
```

**`{run_dir}/rca_causes.json`** — Reasoner output, Responder input
```json
{
  "incident_id": "string",
  "root_causes": [
    {
      "rank": 1,
      "cause": "string",
      "confidence": 0.0,
      "evidence": ["string"],
      "causal_chain": ["trigger", "...", "outcome"],
      "blast_radius": "string"
    }
  ],
  "contributing_factors": ["string"],
  "excluded_hypotheses": [
    { "hypothesis": "string", "reason_excluded": "string" }
  ],
  "confidence_summary": "string"
}
```

**`{run_dir}/manifest.json`** — Responder output, run metadata
```json
{
  "run_id": "RCA-YYYYMMDD-HHMMSS",
  "incident_id": "RCA-YYYYMMDD-HHMMSS",
  "timestamp": "ISO 8601",
  "inputs": {
    "files": ["path/to/file.log"],
    "format_hint": "string or null",
    "note": "string or null"
  }
}
```

---

### Phase 2 — Guardrails Layer (planned)
**Goal:** Input/output validation and policy enforcement for all AI interactions.

**Components:**
- `guardrails/input_validator.md` — Pre-flight check on prompts (PII, injection, policy)
- `guardrails/output_validator.md` — Post-generation check (hallucination flags, policy compliance)
- `guardrails/policy_engine.md` — Configurable ruleset (JSON/YAML) evaluated at both ends

**Data Flow:** Wraps Phase 1 pipeline — every agent invocation passes through guardrails before and after execution.

---

### Phase 3 — Evaluation Framework (planned)
**Goal:** Measure, benchmark, and red-team AI agent outputs.

**Components:**
- `evaluation/metrics_agent.md` — Tracks accuracy, latency, token cost per pipeline run
- `evaluation/benchmark_runner.md` — Runs agents against golden datasets
- `evaluation/red_team_agent.md` — Adversarial probe generation to find policy bypasses

---

### Phase 4 — Observability Dashboard (planned)
**Goal:** Audit trail, usage analytics, cost tracking, and failure analysis.

**Components:**
- `observability/audit_logger.md` — Append-only log of every agent invocation
- `observability/usage_tracker.md` — Token consumption, cost attribution per command
- `observability/failure_analyzer.md` — Pattern detection across failed runs

---

## Directory Structure

```
enterprise-ai-control-plane/
├── plugin.json                  # Plugin metadata only
├── CLAUDE.md                    # Project instructions
├── docs/
│   ├── architecture.md          # This file
│   └── ADR.md                   # Architecture Decision Records
├── agents/
│   ├── ingester.md              # Phase 1: Log file ingestion + normalisation
│   ├── collector.md             # Phase 1: Structured fact extraction
│   ├── analyzer.md              # Phase 1: Failure pattern matching
│   ├── reasoner.md              # Phase 1: Causal inference
│   └── responder.md             # Phase 1: Report synthesis
├── commands/
│   └── rca.md                   # /rca slash command (plugin copy)
├── .claude/
│   └── commands/
│       └── rca.md               # /rca slash command (active — project-level discovery)
├── samples/                     # Realistic sample log files for testing
│   ├── payment-service.log      # JSON structured application logs
│   ├── nginx-access.log         # Nginx access log format
│   ├── db-audit.log             # Database connection syslog format
│   └── iis-access.log           # W3C IIS access log format
├── output/                      # Run history — one subdirectory per /rca invocation
│   └── runs/
│       └── RCA-YYYYMMDD-HHMMSS/ # Per-run directory (run_id = incident_id)
│           ├── rca_raw.json     # Ingester → Collector
│           ├── rca_context.json # Collector → Analyzer
│           ├── rca_patterns.json# Analyzer → Reasoner
│           ├── rca_causes.json  # Reasoner → Responder
│           ├── rca_report.md    # Final RCA report
│           └── manifest.json    # Run metadata (inputs, timestamp)
├── tests/
│   ├── test_structure.py
│   ├── test_schemas.py
│   └── fixtures/
├── guardrails/                  # Phase 2 (planned)
├── evaluation/                  # Phase 3 (planned)
└── observability/               # Phase 4 (planned)
```

---

## Agent Execution Model

```
Claude Code Plugin Runtime
┌──────────────────────────────────────────────────────────────┐
│                                                              │
│  User: /rca payment.log nginx.log --format "..." --note "..." │
│        │                                                     │
│        ▼                                                     │
│  .claude/commands/rca.md                                     │
│    → Parses $ARGUMENTS (files, --format, --note)             │
│    → Generates run_id = RCA-YYYYMMDD-HHMMSS                  │
│    → Sets run_dir = output/runs/{run_id}/                    │
│        │                                                     │
│        ▼                                                     │
│  Sequential agent dispatch (run_dir passed to each):         │
│    agents/ingester.md   → reads log files, writes rca_raw.json    │
│    agents/collector.md  → reads rca_raw.json, writes rca_context.json  │
│    agents/analyzer.md   → reads rca_context.json, writes rca_patterns.json │
│    agents/reasoner.md   → reads rca_patterns.json, writes rca_causes.json  │
│    agents/responder.md  → reads rca_causes.json + rca_context.json  │
│        │                                                     │
│        ▼                                                     │
│  Writes rca_report.md + manifest.json to run_dir            │
│  Returns report inline to user                               │
└──────────────────────────────────────────────────────────────┘
```

---

## Key Design Decisions

| Decision | Choice | Rationale |
|---|---|---|
| **Input** | File paths + optional `--format` + optional `--note` | File paths give real evidence; `--format` handles custom app logs; `--note` adds human context |
| **Ingester as separate agent** | New agent before Collector | Keeps I/O and fact-extraction concerns separate; guardrails (Phase 2) can scan files before they enter the pipeline |
| **Agent communication** | File-based JSON in `output/runs/{run_id}/` | Auditable, restartable, full run history preserved |
| **Log line references** | Carried through all schemas | Responder can cite specific log lines in the final report |
| **Large file handling** | Chunk-based complete coverage, no line cap | Every line is inspected; isolated errors are never missed |
| **Run history** | Timestamped directory per run | `run_id` doubles as `incident_id`; manifest.json records inputs |
| **Plugin discovery** | Filesystem auto-discovery | Zero-config — drop a file, get a feature |
| **Phase isolation** | Separate subfolders per phase | Self-contained, no cross-phase coupling |
| **Orchestration** | Sequential pipeline (not DAG) | Simpler for RCA; causal inference is inherently ordered |
| **LLM** | claude-sonnet-4-6 | Latest capable model; balance of speed and reasoning |
