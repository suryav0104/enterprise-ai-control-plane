---
description: Run a 5-agent Root Cause Analysis pipeline on one or more log files. Usage: /rca <file1> [file2] [--note "context"] [--format "description"]
allowed-tools: Read, Write, Agent
---

You are orchestrating a 5-agent Root Cause Analysis (RCA) pipeline.

**Arguments provided:** $ARGUMENTS

**Parse the arguments as follows:**
- Everything before any `--` flag is treated as a space-separated list of log file paths
- If `--note "..."` is present, extract the quoted string as the human context note; otherwise set it to null
- If `--format "..."` is present, extract the quoted string as the format hint; otherwise set it to null
- Examples:
  - `samples/payment-service.log samples/nginx-access.log` → files only, auto-detect formats
  - `app.log --format "pipe-delimited: timestamp|level|service|message"` → custom format hint
  - `iis.log --format "w3c-iis" --note "started 14:30 UTC"` → named format + note
  - `app.log payment.log --format "regex:(?P<ts>\d{4}-\d{2}-\d{2}) (?P<level>\w+) (?P<msg>.*)"` → regex hint, multiple files

**Before dispatching agents:**
1. Generate a `run_id` using the current date and time in the format `RCA-YYYYMMDD-HHMMSS` (e.g., `RCA-20260410-143000`)
2. Set `run_dir` = `output/runs/{run_id}` (e.g., `output/runs/RCA-20260410-143000`)
3. All agents will write their output to files inside this `run_dir`

Run each agent below **in strict sequence**. Each agent reads from the previous agent's output file. Do not proceed to the next agent until the current one has confirmed completion.

---

## Step 1 — Ingester Agent

Use the Agent tool to dispatch the `ingester` agent with this prompt:

> Read the following log files and produce a normalised JSON output. Files: {files}. Format hint: {format hint or "none — auto-detect"}. Optional note: {note or "none"}. Run directory: {run_dir}. Run ID (use as incident_id): {run_id}.

The Ingester will write its output to `{run_dir}/rca_raw.json`. Wait for confirmation before proceeding.

---

## Step 2 — Collector Agent

Use the Agent tool to dispatch the `collector` agent with this prompt:

> Read `{run_dir}/rca_raw.json` and extract structured incident facts. Run directory: {run_dir}.

The Collector will write its output to `{run_dir}/rca_context.json`. Wait for confirmation before proceeding.

---

## Step 3 — Analyzer Agent

Use the Agent tool to dispatch the `analyzer` agent with this prompt:

> Read `{run_dir}/rca_context.json` and perform pattern analysis on the incident facts. Run directory: {run_dir}.

The Analyzer will write its output to `{run_dir}/rca_patterns.json`. Wait for confirmation before proceeding.

---

## Step 4 — Reasoner Agent

Use the Agent tool to dispatch the `reasoner` agent with this prompt:

> Read `{run_dir}/rca_patterns.json` and perform causal inference to identify root causes. Run directory: {run_dir}.

The Reasoner will write its output to `{run_dir}/rca_causes.json`. Wait for confirmation before proceeding.

---

## Step 5 — Responder Agent

Use the Agent tool to dispatch the `responder` agent with this prompt:

> Read `{run_dir}/rca_causes.json` and `{run_dir}/rca_context.json` and produce the final RCA report, citing actual log lines. Run directory: {run_dir}. Run ID: {run_id}. Input files: {files}. Format hint: {format hint or null}. Note: {note or null}.

The Responder will write `{run_dir}/rca_report.md` and `{run_dir}/manifest.json`, then return the final markdown RCA report directly to the user.

---

After all agents complete, present the Responder's output as your final response. Do not add any commentary beyond the report itself.
