"""Test SDC parser."""
from synthaid_quartus_mcp.analysis.sdc_parser import parse_sdc


def test_parse_sdc(sample_sdc_path):
    constraints = parse_sdc(sample_sdc_path)
    assert len(constraints) == 3
    assert constraints[0].command == "create_clock"
    assert constraints[1].command == "set_input_delay"
    assert constraints[2].command == "set_output_delay"
