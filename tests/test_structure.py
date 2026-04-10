"""
Structural tests for Enterprise AI Control Plane plugin.

These tests verify that all required files exist, are well-formed,
and honour the inter-agent contracts defined in the architecture.
No LLM calls are made — these are pure static analysis.
"""
import json
import os
import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------------------
# Plugin metadata
# ---------------------------------------------------------------------------

class TestPluginJson:
    def test_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "plugin.json")), \
            "plugin.json not found at project root"

    def test_valid_json(self):
        with open(os.path.join(PROJECT_ROOT, "plugin.json")) as f:
            data = json.load(f)
        assert isinstance(data, dict), "plugin.json must be a JSON object"

    def test_required_fields(self):
        with open(os.path.join(PROJECT_ROOT, "plugin.json")) as f:
            data = json.load(f)
        for field in ["name", "display_name", "version", "description"]:
            assert field in data, f"plugin.json missing required field: '{field}'"

    def test_non_empty_fields(self):
        with open(os.path.join(PROJECT_ROOT, "plugin.json")) as f:
            data = json.load(f)
        for field in ["name", "display_name", "version", "description"]:
            assert data.get(field, "").strip(), f"plugin.json field '{field}' must not be empty"


# ---------------------------------------------------------------------------
# Command file
# ---------------------------------------------------------------------------

class TestRcaCommand:
    def _content(self):
        path = os.path.join(PROJECT_ROOT, "commands", "rca.md")
        with open(path) as f:
            return f.read()

    def test_file_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "commands", "rca.md")), \
            "commands/rca.md not found"

    def test_arguments_placeholder_present(self):
        assert "$ARGUMENTS" in self._content(), \
            "commands/rca.md must contain $ARGUMENTS — this is how Claude Code injects the user's input"

    def test_all_five_agents_referenced(self):
        content = self._content().lower()
        for agent in ["ingester", "collector", "analyzer", "reasoner", "responder"]:
            assert agent in content, \
                f"commands/rca.md must reference the '{agent}' agent"

    def test_sequential_ordering(self):
        content = self._content().lower()
        positions = {
            agent: content.index(agent)
            for agent in ["ingester", "collector", "analyzer", "reasoner", "responder"]
        }
        assert positions["ingester"] < positions["collector"], \
            "ingester must appear before collector in rca.md"
        assert positions["collector"] < positions["analyzer"], \
            "collector must appear before analyzer in rca.md"
        assert positions["analyzer"] < positions["reasoner"], \
            "analyzer must appear before reasoner in rca.md"
        assert positions["reasoner"] < positions["responder"], \
            "reasoner must appear before responder in rca.md"


# ---------------------------------------------------------------------------
# Agent files
# ---------------------------------------------------------------------------

AGENT_REQUIRED_SECTIONS = ["Role", "Input", "Output", "Rules", "Completion"]
RESPONDER_REQUIRED_SECTIONS = ["Role", "Input", "Output", "Rules"]  # no Completion — returns directly


class TestAgentFilesExist:
    @pytest.mark.parametrize("agent", ["ingester", "collector", "analyzer", "reasoner", "responder"])
    def test_agent_file_exists(self, agent):
        path = os.path.join(PROJECT_ROOT, "agents", f"{agent}.md")
        assert os.path.exists(path), f"agents/{agent}.md not found"


class TestAgentSections:
    def _content(self, name):
        with open(os.path.join(PROJECT_ROOT, "agents", f"{name}.md")) as f:
            return f.read()

    @pytest.mark.parametrize("section", AGENT_REQUIRED_SECTIONS)
    def test_ingester_sections(self, section):
        assert section in self._content("ingester"), \
            f"agents/ingester.md missing section: '{section}'"

    @pytest.mark.parametrize("section", AGENT_REQUIRED_SECTIONS)
    def test_collector_sections(self, section):
        assert section in self._content("collector"), \
            f"agents/collector.md missing section: '{section}'"

    @pytest.mark.parametrize("section", AGENT_REQUIRED_SECTIONS)
    def test_analyzer_sections(self, section):
        assert section in self._content("analyzer"), \
            f"agents/analyzer.md missing section: '{section}'"

    @pytest.mark.parametrize("section", AGENT_REQUIRED_SECTIONS)
    def test_reasoner_sections(self, section):
        assert section in self._content("reasoner"), \
            f"agents/reasoner.md missing section: '{section}'"

    @pytest.mark.parametrize("section", RESPONDER_REQUIRED_SECTIONS)
    def test_responder_sections(self, section):
        assert section in self._content("responder"), \
            f"agents/responder.md missing section: '{section}'"


class TestAgentContracts:
    """Verify each agent honours the inter-agent file contract."""

    def _content(self, name):
        with open(os.path.join(PROJECT_ROOT, "agents", f"{name}.md")) as f:
            return f.read()

    def test_ingester_writes_raw(self):
        assert "rca_raw.json" in self._content("ingester"), \
            "ingester.md must reference output/rca_raw.json as its output"

    def test_collector_reads_raw(self):
        assert "rca_raw.json" in self._content("collector"), \
            "collector.md must read rca_raw.json (Ingester's output)"

    def test_collector_writes_context(self):
        assert "rca_context.json" in self._content("collector"), \
            "collector.md must reference output/rca_context.json as its output"

    def test_analyzer_reads_context(self):
        assert "rca_context.json" in self._content("analyzer"), \
            "analyzer.md must read rca_context.json (Collector's output)"

    def test_analyzer_writes_patterns(self):
        assert "rca_patterns.json" in self._content("analyzer"), \
            "analyzer.md must write rca_patterns.json"

    def test_reasoner_reads_patterns(self):
        assert "rca_patterns.json" in self._content("reasoner"), \
            "reasoner.md must read rca_patterns.json (Analyzer's output)"

    def test_reasoner_writes_causes(self):
        assert "rca_causes.json" in self._content("reasoner"), \
            "reasoner.md must write rca_causes.json"

    def test_responder_reads_causes(self):
        assert "rca_causes.json" in self._content("responder"), \
            "responder.md must read rca_causes.json (Reasoner's output)"

    def test_responder_reads_context(self):
        assert "rca_context.json" in self._content("responder"), \
            "responder.md must also read rca_context.json for incident metadata"


# ---------------------------------------------------------------------------
# Sample files
# ---------------------------------------------------------------------------

class TestSampleFiles:
    """Verify the sample log files used for end-to-end pipeline testing exist."""

    @pytest.mark.parametrize("filename", [
        "payment-service.log",
        "nginx-access.log",
        "db-audit.log",
        "iis-access.log",
    ])
    def test_sample_file_exists(self, filename):
        path = os.path.join(PROJECT_ROOT, "samples", filename)
        assert os.path.exists(path), \
            f"samples/{filename} not found — required for end-to-end /rca testing"

    def test_samples_directory_exists(self):
        assert os.path.isdir(os.path.join(PROJECT_ROOT, "samples")), \
            "samples/ directory must exist"

    def test_payment_service_log_is_json_structured(self):
        path = os.path.join(PROJECT_ROOT, "samples", "payment-service.log")
        with open(path) as f:
            first_line = f.readline().strip()
        assert first_line.startswith("{"), \
            "samples/payment-service.log must be JSON-structured (lines start with '{')"

    def test_nginx_log_has_http_pattern(self):
        path = os.path.join(PROJECT_ROOT, "samples", "nginx-access.log")
        with open(path) as f:
            first_line = f.readline().strip()
        # Nginx format: IP - - [date] "METHOD /path HTTP/x.x" STATUS bytes
        assert '"' in first_line and "[" in first_line, \
            "samples/nginx-access.log does not look like nginx access log format"

    def test_db_audit_log_has_syslog_pattern(self):
        path = os.path.join(PROJECT_ROOT, "samples", "db-audit.log")
        with open(path) as f:
            first_line = f.readline().strip()
        # Syslog: MMM DD HH:MM:SS hostname process[pid]: message
        import re
        assert re.match(r"[A-Z][a-z]{2} \d{2} \d{2}:\d{2}:\d{2}", first_line), \
            "samples/db-audit.log does not look like syslog format (expected 'MMM DD HH:MM:SS ...')"

    def test_iis_log_has_w3c_header(self):
        path = os.path.join(PROJECT_ROOT, "samples", "iis-access.log")
        with open(path) as f:
            lines = [f.readline().strip() for _ in range(10)]
        directive_lines = [l for l in lines if l.startswith("#")]
        assert any(l.startswith("#Fields:") for l in directive_lines), \
            "samples/iis-access.log must contain a '#Fields:' directive line (W3C IIS format)"
        assert any(l.startswith("#Software:") for l in directive_lines), \
            "samples/iis-access.log must contain a '#Software:' directive line (W3C IIS format)"

    def test_iis_log_has_data_rows(self):
        path = os.path.join(PROJECT_ROOT, "samples", "iis-access.log")
        with open(path) as f:
            data_lines = [l for l in f if not l.startswith("#") and l.strip()]
        assert len(data_lines) > 0, \
            "samples/iis-access.log has no data rows (only directive lines)"
        # Each data row should have at least 10 space-separated fields
        first = data_lines[0].strip().split()
        assert len(first) >= 10, \
            f"iis-access.log data rows should have ≥10 fields, got {len(first)}"


# ---------------------------------------------------------------------------
# Directory structure
# ---------------------------------------------------------------------------

class TestDirectoryStructure:
    def test_output_directory_exists(self):
        assert os.path.isdir(os.path.join(PROJECT_ROOT, "output")), \
            "output/ directory must exist — it is the JSON message bus between agents"

    def test_output_runs_directory_exists(self):
        assert os.path.isdir(os.path.join(PROJECT_ROOT, "output", "runs")), \
            "output/runs/ directory must exist — it stores per-run history"

    def test_docs_directory_exists(self):
        assert os.path.isdir(os.path.join(PROJECT_ROOT, "docs")), \
            "docs/ directory must exist"

    def test_architecture_doc_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "docs", "architecture.md")), \
            "docs/architecture.md not found"

    def test_adr_doc_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "docs", "ADR.md")), \
            "docs/ADR.md not found"

    def test_tests_fixtures_directory_exists(self):
        assert os.path.isdir(os.path.join(PROJECT_ROOT, "tests", "fixtures")), \
            "tests/fixtures/ directory must exist"
