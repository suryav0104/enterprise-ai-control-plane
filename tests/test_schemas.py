"""
Schema validation tests for Enterprise AI Control Plane pipeline outputs.

Two test classes:
- TestFixtureSchemas  — validates the fixture files in tests/fixtures/ (always runs)
- TestOutputSchemas   — validates actual output files in output/ (skipped if not yet generated)

Schema validators are plain Python — no external dependencies required.
"""
import json
import os
import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")
RUNS_DIR = os.path.join(OUTPUT_DIR, "runs")


def _find_latest_run_dir() -> str | None:
    """Return the most recently modified RCA-* directory under output/runs/, or None."""
    if not os.path.isdir(RUNS_DIR):
        return None
    candidates = [
        os.path.join(RUNS_DIR, d)
        for d in os.listdir(RUNS_DIR)
        if d.startswith("RCA-") and os.path.isdir(os.path.join(RUNS_DIR, d))
    ]
    return max(candidates, key=os.path.getmtime) if candidates else None


# ---------------------------------------------------------------------------
# Schema validators
# ---------------------------------------------------------------------------

def validate_rca_raw(data: dict) -> list[str]:
    """Validate structure of rca_raw.json (Ingester output)."""
    errors = []

    required = {
        "incident_id": str,
        "ingestion_timestamp": str,
        "source_files": list,
        "detected_time_range": dict,
        "log_entries": list,
        "summary_stats": dict,
    }
    for field, expected_type in required.items():
        if field not in data:
            errors.append(f"Missing required field: '{field}'")
        elif not isinstance(data[field], expected_type):
            errors.append(f"'{field}' must be {expected_type.__name__}, got {type(data[field]).__name__}")

    if "incident_id" in data and not str(data["incident_id"]).startswith("RCA-"):
        errors.append("incident_id must start with 'RCA-'")

    if "source_files" in data and isinstance(data["source_files"], list):
        if len(data["source_files"]) == 0:
            errors.append("source_files must not be empty")
        for i, sf in enumerate(data["source_files"]):
            for subfield in ["path", "format", "total_lines", "lines_ingested", "time_range"]:
                if subfield not in sf:
                    errors.append(f"source_files[{i}] missing field: '{subfield}'")
            if "format" in sf:
                valid_formats = {"json-structured", "nginx", "k8s-events", "w3c-iis", "csv", "custom", "syslog", "unreadable"}
                if sf["format"] not in valid_formats:
                    errors.append(f"source_files[{i}].format must be one of {valid_formats}, got '{sf['format']}'")

    if "log_entries" in data and isinstance(data["log_entries"], list):
        valid_levels = {"ERROR", "WARN", "INFO", "DEBUG", "unknown"}
        for i, entry in enumerate(data["log_entries"]):
            for subfield in ["source_file", "line_number", "timestamp", "level", "service", "content", "raw"]:
                if subfield not in entry:
                    errors.append(f"log_entries[{i}] missing field: '{subfield}'")
            if "level" in entry and entry["level"] not in valid_levels:
                errors.append(f"log_entries[{i}].level must be one of {valid_levels}, got '{entry['level']}'")
            if "line_number" in entry and not isinstance(entry["line_number"], int):
                errors.append(f"log_entries[{i}].line_number must be an integer")

    if "summary_stats" in data and isinstance(data["summary_stats"], dict):
        for subfield in ["error_count", "warning_count", "services_mentioned", "error_types"]:
            if subfield not in data["summary_stats"]:
                errors.append(f"summary_stats missing field: '{subfield}'")

    return errors


def validate_rca_context(data: dict) -> list[str]:
    """Validate structure of rca_context.json (Collector output)."""
    errors = []

    required = {
        "incident_id": str,
        "summary": str,
        "timestamp": str,
        "affected_systems": list,
        "symptoms": list,
        "environment": str,
        "severity": str,
        "time_range": dict,
        "key_evidence": list,
        "raw_input": str,
    }
    for field, expected_type in required.items():
        if field not in data:
            errors.append(f"Missing required field: '{field}'")
        elif not isinstance(data[field], expected_type):
            errors.append(
                f"'{field}' must be {expected_type.__name__}, "
                f"got {type(data[field]).__name__}"
            )

    if "incident_id" in data and not str(data["incident_id"]).startswith("RCA-"):
        errors.append("incident_id must start with 'RCA-'")

    if "environment" in data:
        valid = {"production", "staging", "development", "unknown"}
        if str(data["environment"]).lower() not in valid:
            errors.append(f"environment must be one of {valid}, got '{data['environment']}'")

    if "severity" in data:
        valid = {"critical", "high", "medium", "low", "unknown"}
        if str(data["severity"]).lower() not in valid:
            errors.append(f"severity must be one of {valid}, got '{data['severity']}'")

    if "affected_systems" in data and isinstance(data["affected_systems"], list):
        if len(data["affected_systems"]) == 0:
            errors.append("affected_systems must not be empty")

    if "symptoms" in data and isinstance(data["symptoms"], list):
        if len(data["symptoms"]) == 0:
            errors.append("symptoms must not be empty")

    if "time_range" in data and isinstance(data["time_range"], dict):
        for subfield in ["start", "end"]:
            if subfield not in data["time_range"]:
                errors.append(f"time_range missing field: '{subfield}'")

    if "key_evidence" in data and isinstance(data["key_evidence"], list):
        for i, ev in enumerate(data["key_evidence"]):
            if "symptom" not in ev:
                errors.append(f"key_evidence[{i}] missing field: 'symptom'")
            if "log_entry" not in ev:
                errors.append(f"key_evidence[{i}] missing field: 'log_entry'")
            elif isinstance(ev["log_entry"], dict):
                for subfield in ["source_file", "line_number", "content"]:
                    if subfield not in ev["log_entry"]:
                        errors.append(f"key_evidence[{i}].log_entry missing field: '{subfield}'")

    return errors


def validate_rca_patterns(data: dict) -> list[str]:
    """Validate structure of rca_patterns.json (Analyzer output)."""
    errors = []

    required = {
        "incident_id": str,
        "anomalies": list,
        "failure_patterns": list,
        "correlations": list,
        "timeline_reconstructed": str,
    }
    for field, expected_type in required.items():
        if field not in data:
            errors.append(f"Missing required field: '{field}'")
        elif not isinstance(data[field], expected_type):
            errors.append(f"'{field}' must be {expected_type.__name__}")

    if "failure_patterns" in data and isinstance(data["failure_patterns"], list):
        if len(data["failure_patterns"]) == 0:
            errors.append("failure_patterns must not be empty — at least one pattern required")
        for i, pattern in enumerate(data["failure_patterns"]):
            for subfield in ["pattern_name", "description", "confidence", "supporting_log_entries"]:
                if subfield not in pattern:
                    errors.append(f"failure_patterns[{i}] missing field: '{subfield}'")
            if "confidence" in pattern:
                c = pattern["confidence"]
                if not isinstance(c, (int, float)):
                    errors.append(f"failure_patterns[{i}].confidence must be a number")
                elif not (0.0 <= float(c) <= 1.0):
                    errors.append(
                        f"failure_patterns[{i}].confidence must be 0.0–1.0, got {c}"
                    )
            if "supporting_log_entries" in pattern and isinstance(pattern["supporting_log_entries"], list):
                for j, entry in enumerate(pattern["supporting_log_entries"]):
                    for subfield in ["source_file", "line_number", "content"]:
                        if subfield not in entry:
                            errors.append(
                                f"failure_patterns[{i}].supporting_log_entries[{j}] "
                                f"missing field: '{subfield}'"
                            )

    if "anomalies" in data and isinstance(data["anomalies"], list):
        for i, anomaly in enumerate(data["anomalies"]):
            for subfield in ["description", "severity", "affected_systems"]:
                if subfield not in anomaly:
                    errors.append(f"anomalies[{i}] missing field: '{subfield}'")

    return errors


def validate_rca_causes(data: dict) -> list[str]:
    """Validate structure of rca_causes.json (Reasoner output)."""
    errors = []

    required = {
        "incident_id": str,
        "root_causes": list,
        "contributing_factors": list,
        "excluded_hypotheses": list,
        "confidence_summary": str,
    }
    for field, expected_type in required.items():
        if field not in data:
            errors.append(f"Missing required field: '{field}'")
        elif not isinstance(data[field], expected_type):
            errors.append(f"'{field}' must be {expected_type.__name__}")

    if "root_causes" in data and isinstance(data["root_causes"], list):
        if len(data["root_causes"]) == 0:
            errors.append("root_causes must not be empty")
        for i, cause in enumerate(data["root_causes"]):
            for subfield in ["rank", "cause", "confidence", "causal_chain", "blast_radius"]:
                if subfield not in cause:
                    errors.append(f"root_causes[{i}] missing field: '{subfield}'")
            if "causal_chain" in cause:
                if not isinstance(cause["causal_chain"], list):
                    errors.append(f"root_causes[{i}].causal_chain must be a list")
                elif len(cause["causal_chain"]) < 2:
                    errors.append(
                        f"root_causes[{i}].causal_chain must have ≥2 steps "
                        f"(trigger → outcome), got {len(cause['causal_chain'])}"
                    )
            if "confidence" in cause:
                c = cause["confidence"]
                if not isinstance(c, (int, float)) or not (0.0 <= float(c) <= 1.0):
                    errors.append(f"root_causes[{i}].confidence must be 0.0–1.0, got {c}")
            if "rank" in cause:
                if not isinstance(cause["rank"], int) or cause["rank"] < 1:
                    errors.append(f"root_causes[{i}].rank must be a positive integer")

    if "excluded_hypotheses" in data and isinstance(data["excluded_hypotheses"], list):
        for i, h in enumerate(data["excluded_hypotheses"]):
            for subfield in ["hypothesis", "reason_excluded"]:
                if subfield not in h:
                    errors.append(f"excluded_hypotheses[{i}] missing field: '{subfield}'")

    return errors


def _load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Fixture schema tests (always run)
# ---------------------------------------------------------------------------

class TestFixtureSchemas:
    """The fixture files in tests/fixtures/ are canonical examples of valid outputs.
    If these fail, the fixtures themselves are wrong."""

    def test_fixture_rca_raw_exists(self):
        assert os.path.exists(os.path.join(FIXTURES_DIR, "rca_raw.json")), \
            "tests/fixtures/rca_raw.json not found"

    def test_fixture_rca_raw_valid(self):
        data = _load_json(os.path.join(FIXTURES_DIR, "rca_raw.json"))
        errors = validate_rca_raw(data)
        assert errors == [], \
            "tests/fixtures/rca_raw.json has schema errors:\n" + "\n".join(f"  • {e}" for e in errors)

    def test_fixture_rca_context_exists(self):
        assert os.path.exists(os.path.join(FIXTURES_DIR, "rca_context.json")), \
            "tests/fixtures/rca_context.json not found"

    def test_fixture_rca_context_valid(self):
        data = _load_json(os.path.join(FIXTURES_DIR, "rca_context.json"))
        errors = validate_rca_context(data)
        assert errors == [], \
            "tests/fixtures/rca_context.json has schema errors:\n" + "\n".join(f"  • {e}" for e in errors)

    def test_fixture_rca_patterns_exists(self):
        assert os.path.exists(os.path.join(FIXTURES_DIR, "rca_patterns.json")), \
            "tests/fixtures/rca_patterns.json not found"

    def test_fixture_rca_patterns_valid(self):
        data = _load_json(os.path.join(FIXTURES_DIR, "rca_patterns.json"))
        errors = validate_rca_patterns(data)
        assert errors == [], \
            "tests/fixtures/rca_patterns.json has schema errors:\n" + "\n".join(f"  • {e}" for e in errors)

    def test_fixture_rca_causes_exists(self):
        assert os.path.exists(os.path.join(FIXTURES_DIR, "rca_causes.json")), \
            "tests/fixtures/rca_causes.json not found"

    def test_fixture_rca_causes_valid(self):
        data = _load_json(os.path.join(FIXTURES_DIR, "rca_causes.json"))
        errors = validate_rca_causes(data)
        assert errors == [], \
            "tests/fixtures/rca_causes.json has schema errors:\n" + "\n".join(f"  • {e}" for e in errors)

    def test_incident_ids_consistent(self):
        """All four fixture files must share the same incident_id."""
        raw = _load_json(os.path.join(FIXTURES_DIR, "rca_raw.json"))
        context = _load_json(os.path.join(FIXTURES_DIR, "rca_context.json"))
        patterns = _load_json(os.path.join(FIXTURES_DIR, "rca_patterns.json"))
        causes = _load_json(os.path.join(FIXTURES_DIR, "rca_causes.json"))
        assert raw["incident_id"] == context["incident_id"], \
            "incident_id mismatch between rca_raw.json and rca_context.json"
        assert context["incident_id"] == patterns["incident_id"], \
            "incident_id mismatch between rca_context.json and rca_patterns.json"
        assert patterns["incident_id"] == causes["incident_id"], \
            "incident_id mismatch between rca_patterns.json and rca_causes.json"


# ---------------------------------------------------------------------------
# Live output schema tests (skipped if no run directory exists yet)
# ---------------------------------------------------------------------------

class TestOutputSchemas:
    """Validates actual files in the latest output/runs/{run_id}/ directory.
    Each test skips gracefully if no pipeline run has been performed yet."""

    def _run_dir(self):
        run_dir = _find_latest_run_dir()
        if run_dir is None:
            pytest.skip("No run directories found in output/runs/ — run /rca first")
        return run_dir

    def test_rca_raw_schema(self):
        path = os.path.join(self._run_dir(), "rca_raw.json")
        if not os.path.exists(path):
            pytest.skip("rca_raw.json not found in latest run — run /rca first")
        data = _load_json(path)
        errors = validate_rca_raw(data)
        assert errors == [], \
            "rca_raw.json (Ingester output) has schema errors:\n" + \
            "\n".join(f"  • {e}" for e in errors)

    def test_rca_context_schema(self):
        path = os.path.join(self._run_dir(), "rca_context.json")
        if not os.path.exists(path):
            pytest.skip("rca_context.json not found in latest run — run /rca first")
        data = _load_json(path)
        errors = validate_rca_context(data)
        assert errors == [], \
            "rca_context.json (Collector output) has schema errors:\n" + \
            "\n".join(f"  • {e}" for e in errors)

    def test_rca_patterns_schema(self):
        path = os.path.join(self._run_dir(), "rca_patterns.json")
        if not os.path.exists(path):
            pytest.skip("rca_patterns.json not found in latest run — run /rca first")
        data = _load_json(path)
        errors = validate_rca_patterns(data)
        assert errors == [], \
            "rca_patterns.json (Analyzer output) has schema errors:\n" + \
            "\n".join(f"  • {e}" for e in errors)

    def test_rca_causes_schema(self):
        path = os.path.join(self._run_dir(), "rca_causes.json")
        if not os.path.exists(path):
            pytest.skip("rca_causes.json not found in latest run — run /rca first")
        data = _load_json(path)
        errors = validate_rca_causes(data)
        assert errors == [], \
            "rca_causes.json (Reasoner output) has schema errors:\n" + \
            "\n".join(f"  • {e}" for e in errors)

    def test_rca_report_exists_and_has_content(self):
        path = os.path.join(self._run_dir(), "rca_report.md")
        if not os.path.exists(path):
            pytest.skip("rca_report.md not found in latest run — run /rca first")
        with open(path) as f:
            content = f.read()
        assert len(content) > 100, \
            "rca_report.md exists but is suspiciously short (< 100 chars)"
        assert "# RCA Report" in content, \
            "rca_report.md must contain '# RCA Report' heading"
        for section in ["## Summary", "## Root Cause", "## Recommended Actions"]:
            assert section in content, \
                f"rca_report.md missing required section: '{section}'"

    def test_manifest_schema(self):
        path = os.path.join(self._run_dir(), "manifest.json")
        if not os.path.exists(path):
            pytest.skip("manifest.json not found in latest run — run /rca first")
        data = _load_json(path)
        for field in ["run_id", "incident_id", "timestamp", "inputs"]:
            assert field in data, f"manifest.json missing required field: '{field}'"
        assert str(data.get("run_id", "")).startswith("RCA-"), \
            "manifest.json run_id must start with 'RCA-'"
        inputs = data.get("inputs", {})
        assert "files" in inputs, "manifest.json inputs must contain 'files'"
        assert isinstance(inputs["files"], list), "manifest.json inputs.files must be a list"
        assert len(inputs["files"]) > 0, "manifest.json inputs.files must not be empty"

    def test_pipeline_incident_ids_consistent(self):
        """After a real pipeline run, all output files must share the same incident_id."""
        run_dir = self._run_dir()
        files = {
            "rca_raw.json": os.path.join(run_dir, "rca_raw.json"),
            "rca_context.json": os.path.join(run_dir, "rca_context.json"),
            "rca_patterns.json": os.path.join(run_dir, "rca_patterns.json"),
            "rca_causes.json": os.path.join(run_dir, "rca_causes.json"),
        }
        existing = {name: path for name, path in files.items() if os.path.exists(path)}
        if len(existing) < 2:
            pytest.skip("Need at least 2 output files to check incident_id consistency")

        ids = {}
        for name, path in existing.items():
            data = _load_json(path)
            ids[name] = data.get("incident_id", "MISSING")

        unique_ids = set(ids.values())
        assert len(unique_ids) == 1, \
            f"incident_id mismatch across pipeline outputs: {ids}"
