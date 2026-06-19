"""Test tcl_utils module."""
from synthaid_quartus_mcp.quartus.tcl_utils import (
    generate_sentinel,
    make_sentinel_pattern,
    tcl_quote,
    validate_identifier,
    wrap_command,
    clean_output,
)


class TestSentinel:
    def test_generate_unique(self):
        a = generate_sentinel()
        b = generate_sentinel()
        assert a != b
        assert a.startswith("QMCP_")

    def test_wrap_and_match(self):
        sentinel = "QMCP_abc123"
        wrapped = wrap_command("puts hello", sentinel)
        assert "binary format H*" in wrapped
        assert sentinel in wrapped
        assert "uplevel #0" in wrapped

    def test_sentinel_pattern(self):
        pattern = make_sentinel_pattern("QMCP_test")
        m = pattern.search("<<<QMCP_test_RC=0>>>")
        assert m
        assert m.group(1) == "0"
        m = pattern.search("<<<QMCP_test_RC=1>>>")
        assert m
        assert m.group(1) == "1"


class TestSafeQuoting:
    def test_tcl_quote_simple(self):
        result = tcl_quote("hello")
        assert result == '"hello"'

    def test_tcl_quote_dollar(self):
        result = tcl_quote("$var")
        assert result == '"\\$var"'

    def test_tcl_quote_brackets(self):
        result = tcl_quote("[expr 1]")
        assert result == '"\\[expr 1\\]"'

    def test_tcl_quote_backslash(self):
        result = tcl_quote("C:\\path")
        assert "\\\\" in result

    def test_tcl_quote_braces(self):
        result = tcl_quote("{list}")
        assert "\\{" in result
        assert "\\}" in result

    def test_validate_identifier(self):
        assert validate_identifier("synth_1", "run") == "synth_1"
        assert validate_identifier("top.v", "file") == "top.v"


class TestOutputCleaning:
    def test_clean_output(self):
        result = clean_output("hello\n\n\nworld")
        assert result == "hello\n\nworld"

    def test_clean_prompt(self):
        result = clean_output("tcl> puts hello\nhello")
        assert "hello" in result
