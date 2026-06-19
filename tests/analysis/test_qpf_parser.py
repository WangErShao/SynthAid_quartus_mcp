"""Test QPF parser."""
from synthaid_quartus_mcp.analysis.qpf_parser import parse_qpf


def test_parse_qpf(sample_qpf_path):
    proj = parse_qpf(sample_qpf_path)
    assert proj.project_name == "test_proj"
    assert proj.project_version == "21.1"
