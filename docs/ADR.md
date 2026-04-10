# Architecture Decision Records — Enterprise AI Control Plane

---

## ADR-0001: Deliver as a Claude Code Plugin
**Date:** 2026-04-10
**Status:** Accepted

### Context
The platform needs to be accessible to developers within their existing workflow. Options considered included a standalone CLI tool, a web service, and a Claude Code plugin.

### Decision
Deliver as a Claude Code plugin. Commands such as `/rca` are invoked directly in the IDE. Agents, commands, and skills are auto-discovered from the filesystem with zero configuration — dropping a file into the right directory is sufficient to add a feature.

### Consequences
- Developers run RCA without leaving their editor
- The plugin runtime handles agent dispatch, tool permissions, and context management
- Commands, agents, and skills must follow Claude Code plugin filesystem conventions
- Distribution currently requires a local marketplace workaround — the Claude Code plugin marketplace is not yet publicly available

---

## ADR-0002: File-based JSON Message Bus Between Agents
**Date:** 2026-04-10
**Status:** Accepted

### Context
The 5-agent pipeline needs a mechanism to pass state from one agent to the next. Options included in-memory state (a single monolithic agent), direct agent-to-agent calls, or file-based intermediate outputs.

### Decision
Each agent reads from and writes to JSON files in `output/runs/{run_id}/`. Files are named by pipeline stage: `rca_raw.json`, `rca_context.json`, `rca_patterns.json`, `rca_causes.json`, and `rca_report.md`.

### Consequences
- The pipeline is fully auditable — every intermediate state is inspectable on disk
- The pipeline is restartable — a failed agent can be re-run from its last input without restarting from the beginning
- No in-memory coupling exists between agents
- File I/O adds minor latency between pipeline stages

---

## ADR-0003: Five-Agent Sequential Pipeline
**Date:** 2026-04-10
**Status:** Accepted

### Context
RCA analysis could be implemented as a single large agent, a parallel DAG of specialised agents, or a sequential chain. Each approach trades off simplicity, debuggability, and correctness.

### Decision
Five agents in a strict sequential chain: Ingester → Collector → Analyzer → Reasoner → Responder. Each agent has a single, narrow responsibility and cannot proceed until the previous agent confirms completion.

### Consequences
- Each agent's prompt is small and focused, reducing hallucination risk
- Failures are localised — a bad Analyzer output does not require re-running the Ingester
- The sequential ordering enforces the causal reasoning chain: patterns cannot be analysed before facts are extracted, and causes cannot be inferred before patterns are identified
- Parallel execution within a single run is not supported — acceptable because RCA reasoning is inherently ordered

---

## ADR-0004: Ingester as a Separate Agent from Collector
**Date:** 2026-04-10
**Status:** Accepted

### Context
Log file reading and fact extraction could be combined into a single agent. Separating them adds an agent to the pipeline but cleanly divides I/O from analysis.

### Decision
The Ingester (Agent 1) handles all file I/O, format detection, and log normalisation. The Collector (Agent 2) receives only normalised JSON — it never reads raw log files directly.

### Consequences
- All format-specific parsing logic is contained entirely within the Ingester
- Phase 2 guardrails can inspect normalised data before it enters the analysis pipeline, without touching raw files
- Adding support for a new log format requires updating only the Ingester
- One additional agent invocation per run

---

## ADR-0005: Log Line References Carried Through All Schemas
**Date:** 2026-04-10
**Status:** Accepted

### Context
The final RCA report should cite specific log lines as evidence. This is only possible if each log entry's original line number and source file are preserved as data flows through the entire pipeline.

### Decision
Every JSON schema from Ingester output to Responder input carries `source_file` and `line_number` alongside the normalised content. The Responder is required to cite evidence using the format `` `source_file:line_number` — "log content" ``.

### Consequences
- Reports are auditable — readers can verify every cited claim against the original log file
- All four intermediate JSON files are larger due to repeated evidence fields on every entry
- Agents downstream of the Ingester must never discard or overwrite `source_file` or `line_number` values

---

## ADR-0006: Agent Permission Model — Commands and Agents Use Different Frontmatter Keys
**Date:** 2026-04-10
**Status:** Accepted

### Context
Claude Code's permission model requires explicit tool grants. When the `/rca` command dispatches sub-agents, tool permissions defined on the command do not automatically propagate to those agents.

### Decision
Commands declare permitted tools using `allowed-tools` in YAML frontmatter. Agents declare permitted tools using `tools` in YAML frontmatter. Both declarations are required independently — omitting `tools` from an agent causes every `Read` and `Write` call within that agent to prompt the user for approval at runtime, even if the parent command has `allowed-tools` set.

### Consequences
- All five agent files must include `tools: Read, Write` in their frontmatter
- Any new agent added to the pipeline must include a `tools` declaration or permission prompts will appear at runtime
- This is a Claude Code platform constraint — it must be re-verified if the platform's permission model changes in future versions

---

## ADR-0007: Custom Log Formats via --format Flag
**Date:** 2026-04-10
**Status:** Accepted

### Context
Enterprise environments use a wide variety of proprietary log formats that cannot all be anticipated at design time. The pipeline needs a mechanism to handle formats it has not been explicitly programmed for.

### Decision
The `/rca` command accepts an optional `--format "description"` flag. The description is passed to the Ingester, which interprets it as a natural language parsing hint. Supported hint forms include: a named built-in format (`w3c-iis`), a delimiter description (`pipe-delimited: timestamp|level|message`), a column list (`space-separated: date time level service message`), and a regex pattern with named groups (`regex:(?P<ts>...) (?P<level>...) (?P<msg>...)`).

### Consequences
- Any log format can be ingested without modifying agent code
- The `--format` hint applies uniformly to all files in a single run — mixing formats in one run requires separate invocations
- Interpretation quality depends on the clarity of the user-provided description
- No schema validation is applied to the hint — an incorrect description produces degraded output rather than an error

---

## ADR-0008: Chunk-Based Complete File Coverage for Large Files
**Date:** 2026-04-10
**Status:** Accepted

### Context
Log files can range from tens of lines to hundreds of thousands. Sampling strategies — such as reading only the first and last N lines or focusing on a "peak error density" window — risk missing isolated but critical errors that appear without surrounding density spikes. A single config parse failure, a one-time `FATAL`, or a security event can be the root cause of an incident while producing no measurable density spike.

### Decision
The Ingester reads large files in fixed-size chunks using the Read tool's `offset` and `limit` parameters. Every chunk is read — no lines are skipped. From each chunk, only `ERROR`, `FATAL`, and `WARN` lines are extracted, plus a ±3-line context window around each. `INFO` lines are included only when the extracted set is sparse. Repeated identical consecutive errors within a chunk are deduplicated with a count (e.g. `"repeated 4,832 times"`). There is no hard cap on total lines ingested.

Position-based sampling and density-window heuristics are explicitly rejected as unreliable.

### Consequences
- Every line in every file is inspected — isolated errors are never missed regardless of their position
- Read tool call count scales linearly with file size, which is an acceptable trade-off for completeness
- Files with a high volume of distinct errors produce large intermediate JSON; this is correct behaviour and itself signals a widespread failure
- Deduplication of runaway repeated errors keeps output manageable without hiding information

---

## ADR-0009: Run History as Timestamped Directories
**Date:** 2026-04-10
**Status:** Accepted

### Context
Each `/rca` invocation produces multiple intermediate JSON files and a final report. Without a history mechanism, each new run overwrites the previous outputs, making it impossible to compare analyses, audit past investigations, or resume from a partially completed run.

### Decision
Each pipeline run is stored in its own directory: `output/runs/{run_id}/`, where `run_id` is generated from the timestamp at invocation time in the format `RCA-YYYYMMDD-HHMMSS`. The `run_id` also serves as the `incident_id` in all JSON schemas, creating a consistent cross-reference key across every file in a run. The Responder writes a `manifest.json` into the run directory recording input files, format hint, note, and timestamp.

### Consequences
- Full history is preserved — every run is independently reviewable
- Run directories are self-contained — inputs (via manifest) and all outputs are co-located in one place
- The `incident_id` field in all JSON schemas is now meaningful as a stable, human-readable run identifier
- The `output/` directory grows indefinitely — no automated retention or cleanup policy exists yet

---

## ADR-0010: Silent File Writes — No Mid-Run User Prompts
**Date:** 2026-04-10
**Status:** Accepted

### Context
Claude Code can be configured to prompt the user for approval before any file write. The 5-agent pipeline produces six output files per run (`rca_raw.json`, `rca_context.json`, `rca_patterns.json`, `rca_causes.json`, `rca_report.md`, `manifest.json`). Prompting for each write would interrupt the pipeline mid-run, break sequential agent flow, and degrade the user experience from a single command into a six-step approval dialog.

### Decision
All five agents are granted `Write` permission in their YAML frontmatter (`tools: Read, Write`), and the `/rca` command grants it via `allowed-tools: Read, Write, Agent`. Output files are written silently into the scoped `output/runs/{run_id}/` directory without any mid-run user prompts. The user's single interaction point is the final report returned after all agents complete.

### Consequences
- The pipeline runs without interruption from start to finish
- Users who wish to inspect intermediate outputs can do so post-run in `output/runs/{run_id}/`
- All writes are scoped to a predictable, sandboxed directory — no files are written outside `output/runs/`
- Individual file writes are not user-approved at runtime; this is acceptable because the scope and destination are fixed and known in advance
